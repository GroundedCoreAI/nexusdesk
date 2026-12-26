import asyncio
import json
from uuid import uuid4

import pytest

from agent_platform.applications.customer_service.trace_stream import trace_events
from agent_platform.core_platform.agent_execution.adapters.codex.app_server_turn import (
    AppServerTurn,
)
from agent_platform.core_platform.agent_execution.adapters.codex.events import CodexEventMapper
from agent_platform.core_platform.agent_runtime.notify import channel


class Listener:
    def __init__(self):
        self.handlers = {}

    async def on(self, key, callback):
        self.handlers[key] = callback

    async def off(self, key, callback):
        assert self.handlers.pop(key) is callback


@pytest.mark.asyncio
async def test_trace_discovers_children_and_keeps_preview_isolated():
    listener = Listener()
    root, *children = [uuid4() for _ in range(6)]

    def snapshot(ids):
        return {
            "trace_id": root,
            "nodes": [{"id": k, "status": "running", "event_seq": 1} for k in ids],
        }

    async def refresh():
        return snapshot([root, *children])

    stream = trace_events(listener, snapshot([root]), refresh)
    try:
        assert "trace.snapshot" in await anext(stream)
        listener.handlers[channel(root)]('{"seq":2}')
        frame = await asyncio.wait_for(anext(stream), 1)
        assert len(listener.handlers) == 6 and all(str(k) in frame for k in children)
        for key in children:
            listener.handlers[channel(key)](
                json.dumps(
                    {"k": "delta", "text": str(key) + " password=hidden", "reasoning": "not public"}
                )
            )
        preview = await asyncio.wait_for(anext(stream), 1)
        assert (
            "trace.preview" in preview and "hidden" not in preview and "not public" not in preview
        )
        assert all(
            str(k) in json.loads(preview.split("data: ")[1])["text"][str(k)] for k in children
        )
    finally:
        await stream.aclose()
    assert not listener.handlers


def test_app_server_activity_projects_only_public_fields():
    turn = AppServerTurn(CodexEventMapper.for_cli(execution_id=uuid4(), engine_session_id=None))
    turn.thread = "th"
    turn.turn = "tu"
    ids = {"threadId": "th", "turnId": "tu"}
    turn.notify(
        "turn/plan/updated", {**ids, "plan": [{"step": "Run tests", "status": "inProgress"}]}
    )
    assert turn.events[-1].payload["item"]["items"] == [
        {"step": "Run tests", "status": "inProgress"}
    ]
    turn.notify(
        "item/completed",
        {
            **ids,
            "item": {
                "type": "commandExecution",
                "command": "/bin/pytest --token hidden",
                "aggregatedOutput": "hidden",
                "durationMs": 125,
                "exitCode": 0,
            },
        },
    )
    assert turn.events[-1].payload["item"]["duration_ms"] == 125
    turn.notify(
        "item/completed",
        {
            **ids,
            "item": {
                "type": "fileChange",
                "changes": [
                    {
                        "path": "/hidden/one.py",
                        "kind": {"type": "update"},
                        "diff": "@@ test @@\n+hidden\n-old",
                    }
                ],
            },
        },
    )
    assert turn.events[-1].payload["item"]["changes"][0]["added"] == 1
    assert all("hidden" not in e.model_dump_json() for e in turn.events)


@pytest.mark.asyncio
@pytest.mark.postgres
async def test_postgres_trace_receives_notices_and_releases_channels():
    import os

    from agent_platform.core_platform.agent_runtime.notify import Listener as PgListener
    from agent_platform.core_platform.agent_runtime.notify import Notifier

    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL required")
    listener = PgListener(url)
    notifier = Notifier(url)
    root, child = uuid4(), uuid4()
    initial = {
        "trace_id": root,
        "nodes": [{"id": k, "status": "running", "event_seq": 3} for k in (root, child)],
    }

    async def refresh():
        return {
            "trace_id": root,
            "nodes": [{"id": k, "status": "completed", "event_seq": 4} for k in (root, child)],
        }

    stream = trace_events(listener, initial, refresh)
    try:
        assert "trace.snapshot" in await anext(stream)
        await notifier.send(child, {"k": "durable", "seq": 3})
        await notifier.send(child, {"k": "delta", "text": "partial answer"})
        frame = await asyncio.wait_for(anext(stream), 1.5)
        assert "partial answer" in frame and str(child) in frame
        await notifier.send(child, {"k": "durable", "seq": 4})
        assert "completed" in await asyncio.wait_for(anext(stream), 1.5)
        assert await anext(stream, None) is None
        assert not listener.handlers and not listener.listened
    finally:
        await stream.aclose()
        await listener.close()
        await notifier.close()
