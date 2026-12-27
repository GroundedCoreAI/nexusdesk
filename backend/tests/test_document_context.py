from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent_platform.applications.platform_runtime.attachment_tools import (
    AttachmentTools,
    reading_progress,
)
from agent_platform.business_capabilities.attachments import ingestion
from agent_platform.core_platform.agent_runtime.engine import RuntimeEngine
from agent_platform.core_platform.platform_services.model_gateway.context_budget import fit_chat
from agent_platform.core_platform.platform_services.model_gateway.contracts import ChatRequest
from agent_platform.core_platform.platform_services.model_gateway.gateway import (
    GatewayChatModel,
    ModelGateway,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


def route(limit):
    return {
        "model": {
            "max_input_chars": limit,
            "operations": ["chat"],
            "tool_calling": True,
            "max_batch": 32,
        }
    }


def chat(*pairs):
    return ChatRequest(
        messages=[{"role": role, "content": text} for role, text in pairs]
    ).model_dump(mode="json")


def test_fallback_excerpt_does_not_mutate_history():
    request = chat(
        ("system", "rules"), ("user", "A" * 2000 + "tail"), ("assistant", "ok"), ("user", "current")
    )
    original = deepcopy(request)
    result, budget = fit_chat(request, [route(4000), route(400)])
    assert request == original
    assert budget["compressed_messages"] == 1 and budget["limit_chars"] == 400
    assert result["messages"][1]["content"].endswith("tail")
    assert result["messages"][-1]["content"] == "current"
    assert "tail" not in str(budget)
    ModelGateway.validate_request(None, route(400), result)


def test_preserve_latest_parallel_batch_and_system():
    request = chat(
        ("system", "rules"),
        ("user", "current"),
        ("assistant", ""),
        ("tool", "old" * 1500),
        ("assistant", ""),
        ("tool", "a"),
        ("tool", "b"),
    )
    request["messages"][2]["tool_calls"] = [{"id": "old"}]
    request["messages"][3]["tool_call_id"] = "old"
    request["messages"][4]["tool_calls"] = [{"id": "a"}, {"id": "b"}]
    request["messages"][5]["tool_call_id"] = "a"
    request["messages"][6]["tool_call_id"] = "b"
    result, stats = fit_chat(request, [route(100)])
    assert stats["removed_messages"] == 2
    assert result["messages"] == request["messages"][:2] + request["messages"][4:]


def test_wire_limit_and_pinned_overflow():
    request = chat(("system", "rules"), ("user", "old"), ("assistant", "answer"), ("user", "new"))
    request["messages"][2]["reasoning_content"] = "r" * 15000
    result, stats = fit_chat(request, [route(200)])
    assert stats["request_chars"] <= 10200 and len(result["messages"]) == 2
    with pytest.raises(DomainError, match="model_input_too_large"):
        fit_chat(request, [route(4)])
    assert fit_chat(request, [route(32000)])[0] == request


def test_search_and_non_contiguous_reads():
    seen = set()
    rows = [{"n": 1}, {"n": 3}]
    assert reading_progress(seen, 3, rows, False)["covered"] == 0
    assert reading_progress(seen, 3, rows, True)["first_missing"] == 2
    assert not reading_progress(seen, 3, rows, True)["complete"]
    assert reading_progress(seen, 3, [{"n": 2}], True)["complete"]
    assert not reading_progress(set(), 0, [], True)["complete"]


@pytest.mark.asyncio
async def test_full_read_across_batches_with_duplicates(monkeypatch):
    from unittest.mock import MagicMock

    chunks, _, _ = ingestion.parse("long.txt", b"x" * 50000, None)
    wrapper = AttachmentTools(None, MagicMock(), {})
    aid = uuid4()

    async def fetch(c, name, body):
        start = body.start_chunk - 1
        return {"chunks": chunks[start : start + body.count], "parts": len(chunks)}

    monkeypatch.setattr(wrapper, "invoke", fetch)
    for start, expected in [(1, 8), (1, 8), (17, 13), (9, 21)]:
        out = await wrapper.execute(
            "read_attachment", {"attachment_id": str(aid), "count": 8, "start_chunk": start}
        )
        progress = out["data"]["progress"]
        assert progress["covered"] == expected
        assert progress["complete"] == (expected == 21)


@pytest.mark.asyncio
@pytest.mark.parametrize("stream", [False, True])
async def test_gateway_budget_switch(stream):
    async def invoke(*args, **kwargs):
        assert kwargs["compact_context"]
        return {
            "call_id": uuid4(),
            "model_name": "demo",
            "usage": {},
            "payload": {"content": "ok", "tool_calls": []},
            "context_budget": {"limit_chars": 200},
        }

    model = GatewayChatModel(SimpleNamespace(invoke=invoke), "tenant", uuid4(), 1, [], uuid4())
    model.compact_context = True
    messages = [HumanMessage(content="hello")]
    reply = (
        await model.ainvoke_stream(messages, AsyncMock())
        if stream
        else await model.ainvoke(messages)
    )
    assert reply.response_metadata["context_budget"]["limit_chars"] == 200


@pytest.mark.asyncio
async def test_events_exclude_private_text():
    events = []

    async def emit(kind, data):
        events.append((kind, data))

    call = {"id": "a", "name": "read_attachment", "args": {"review_notes": "private notes"}}
    model = SimpleNamespace(
        ainvoke=AsyncMock(
            side_effect=[
                AIMessage(content="", tool_calls=[call]),
                AIMessage(
                    content="answer",
                    response_metadata={
                        "context_budget": {"input_chars": 123, "raw": "private details"}
                    },
                ),
            ]
        )
    )
    tools = SimpleNamespace(
        execute=AsyncMock(
            return_value={
                "ok": True,
                "data": {"progress": {"covered": 2, "total": 3, "raw": "private text"}},
            }
        )
    )
    await RuntimeEngine(model, tools, Settings(), trace_tool_arguments=False).run("task", [], emit)
    assert "private" not in str(events)
    assert dict(events)["tool.completed"]["progress"] == {"covered": 2, "total": 3}
    assert dict(events)["model.completed"]["context_budget"] == {"input_chars": 123}


@pytest.mark.asyncio
async def test_search_across_continuation_not_page_break(monkeypatch):
    import sqlite3
    from contextlib import closing

    from agent_platform.business_capabilities.attachments import service

    async def query(db, sql, **params):
        return [dict(row) for row in db.execute(sql, params)]

    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.create_function("strpos", 2, lambda text, term: text.find(term) + 1)
        db.execute(
            "CREATE TABLE workspace_attachment_chunks(attachment_id TEXT,n INT,content TEXT,location TEXT)"
        )
        db.executemany(
            "INSERT INTO workspace_attachment_chunks VALUES(?,?,?,?)",
            [
                ("a", 1, "abc预", '{"offset":0}'),
                ("a", 2, "算42预", '{"offset":2400}'),
                ("a", 3, "算 预算", '{"offset":0}'),
                ("b", 1, "预算", '{"offset":0}'),
            ],
        )
        monkeypatch.setattr(service, "many", query)
        first = await service.read(db, "a", count=1, query="预算")
        assert first["chunks"][0]["continuation"] == "算"
        assert first["next_chunk"] == 3
        last = await service.read(db, "a", start=3, query="预算")
        assert last["chunks"][0]["n"] == 3 and last["next_chunk"] is None
        assert not (await service.read(db, "a", query="42预算"))["chunks"]
        assert not (await service.read(db, "a", query="%"))["chunks"]


@pytest.mark.asyncio
async def test_document_loop_with_bounded_gateway_and_final_synthesis(monkeypatch):
    import json
    from unittest.mock import MagicMock

    from agent_platform.core_platform.platform_services.model_gateway.adapters import from_messages

    original = "预算" * 24999 + "结束"
    chunks, _, _ = ingestion.parse("report.txt", original.encode(), None)
    aid = str(uuid4())
    reader = AttachmentTools(None, MagicMock(), {"config": {"attachment_ids": [aid]}})

    async def fetch(c, name, body):
        start = body.start_chunk - 1
        rows = chunks[start : start + body.count]
        return {
            "chunks": [{**row, "location": json.loads(row["loc"])} for row in rows],
            "parts": len(chunks),
            "next_chunk": None,
        }

    monkeypatch.setattr(reader, "invoke", fetch)
    received = []
    events = []

    async def emit(kind, data):
        events.append((kind, data))

    async def respond(messages):
        request = ChatRequest(messages=from_messages(messages), tools=reader.schemas).model_dump(
            mode="json"
        )
        actual, budget = fit_chat(request, [route(32000), route(16000)])
        ModelGateway.validate_request(None, route(16000), actual)
        metadata = {"context_budget": budget}
        start = 1
        if actual["messages"][-1]["role"] == "tool":
            data = json.loads(actual["messages"][-1]["content"])["data"]
            received.extend(x["content"] for x in data["chunks"])
            assert data["progress"]["file_index"] == 1
            if data["progress"]["complete"]:
                return AIMessage(content="done", response_metadata=metadata)
            start = data["progress"]["first_missing"]
            assert start == data["next_chunk"]
        args = {
            "attachment_id": aid,
            "start_chunk": start,
            "count": 8,
            "review_notes": f"findings through {start - 1}",
        }
        return AIMessage(
            content="",
            tool_calls=[{"id": str(start), "name": "read_attachment", "args": args}],
            response_metadata=metadata,
        )

    model = SimpleNamespace(ainvoke=respond)
    runtime = RuntimeEngine(
        model,
        reader,
        Settings(max_model_rounds=10),
        trace_tool_arguments=False,
        on_tool_round=reader.prepare_round,
    )
    output, history, _ = await runtime.run("review", [], emit)
    assert output == "done" and "".join(received) == original
    assert "预算" not in str(events) + str(history) and "findings through" not in str(events)
    assert any(d["context_budget"]["removed_messages"] for k, d in events if k == "model.completed")
    reads = [d["progress"] for k, d in events if k == "tool.completed"]
    assert reads[0]["returned"] < 8 and reads[-1]["covered"] == 21
    assert reads[-1]["complete"] and reads[-1]["rounds_left"] >= 1


@pytest.mark.asyncio
async def test_tiny_parallel_budget_does_not_advance_cursor(monkeypatch):
    from unittest.mock import MagicMock

    reader = AttachmentTools(None, MagicMock(), {})
    calls = [{"id": str(i), "name": "read_attachment", "args": {}} for i in range(2)]
    reader.prepare_round(
        AIMessage(
            content="",
            tool_calls=calls,
            response_metadata={
                "context_budget": {"next_content_chars": 4000, "next_request_chars": 10000}
            },
        ),
        2,
    )
    monkeypatch.setattr(
        reader,
        "invoke",
        AsyncMock(return_value={"parts": 1, "chunks": [{"n": 1, "content": "x" * 2400}]}),
    )
    result = await reader.execute("read_attachment", {"attachment_id": str(uuid4())})
    assert result["error"] == "attachment_context_too_small"
    assert not reader.coverage
