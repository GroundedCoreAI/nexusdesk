import asyncio
import json
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from test_access_control import activate, invite
from test_platform_postgres import claim_next, create_agent
from test_platform_postgres import platform as _platform

from agent_platform.applications.platform_runtime import delegation, team_dispatch

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


async def prepare(platform, *, document=None):
    client, runtime, settings = platform
    user = await invite(client, "assistant-user", "operator")
    _, headers = await activate(client, "assistant-user", user["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, body = await create_agent(client, publish=False)
    body["config"]["resource_mode"] = "global"
    path = f"/api/v1/agents/{agent['id']}"
    assert (await client.put(path, json={**body, "revision": 1})).status_code == 200
    assert (await client.post(path + "/publish", json={"revision": 2})).status_code == 200
    other, _ = await create_agent(client)
    conv = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={
            "external_id": f"workspace-{uuid4()}",
            "agent_id": agent["id"],
            "channel": "workspace",
        },
    )
    assert conv.status_code == 201, conv.text
    payload = {"content": "Please get a report"}
    if document:
        uploaded = await client.post(
            "/api/v1/attachments", params={"name": "plan.txt"}, headers=headers, content=document
        )
        assert uploaded.status_code == 202, uploaded.text
        aid = uploaded.json()["id"]
        for _ in range(100):
            info = await client.get("/api/v1/attachments/" + aid, headers=headers)
            if info.json()["status"] != "parsing":
                break
            await asyncio.sleep(0.1)
        assert info.json()["status"] == "ready", info.text
        payload["attachment_ids"] = [aid]
    posted = await client.post(
        f"/api/v1/conversations/{conv.json()['id']}/messages",
        headers=headers,
        json=payload,
    )
    assert posted.status_code in {200, 202}, posted.text
    parent = await claim_next(runtime, settings)
    tools = runtime.worker.runtime.tools_for_run(parent, AsyncMock())
    assert isinstance(tools, delegation.DelegationTools)
    return parent, tools, other, headers


async def finish(runtime, row, output):
    await runtime.repository.finish(
        row["id"],
        row["owner"],
        "completed",
        output=output,
        history=[
            {"role": "user", "content": row["input"]},
            {"role": "assistant", "content": output},
        ],
        lease_epoch=row["lease_epoch"],
    )


@pytest.mark.parametrize("long_file", [False, True])
async def test_employee_and_resume(platform, long_file):
    client, runtime, settings = platform
    parent, tools, other, headers = await prepare(platform)
    assert (await tools.execute("search_employees", {}))["data"] == [
        {"id": other["id"], "name": other["name"], "description": other["description"]}
    ]
    args = {
        "employee_id": other["id"],
        "task": "Check totals",
        "materials": [
            {
                "name": "规划文档-第一部分（一至三章）" if long_file else "input.csv",
                "text": ("甲" * 10000 if long_file else "") + "total,42",
            }
        ],
    }
    assert not (await tools.execute("delegate_employee", {**args, "parent_run_id": str(uuid4())}))[
        "ok"
    ]
    assert not (
        await tools.execute(
            "delegate_employee", {**args, "employee_id": parent["config"]["agent"]["id"]}
        )
    )["ok"]
    a, b = await asyncio.gather(*(tools.execute("delegate_employee", args) for _ in range(2)))
    assert a["ok"] and b["ok"], (a, b)
    tid = a["data"]["task_id"]
    assert tid == b["data"]["task_id"]
    assert (await tools.execute("get_task_result", {"task_id": tid}))["data"]["status"] == "queued"
    assert not (await tools.execute("cancel_task", {"task_id": str(uuid4())}))["ok"]
    await finish(runtime, parent, "Scheduled")
    repo = runtime.repository

    async def get():
        return await repo.get(parent["id"], settings.tenant_id)

    assert (await get())["config"]["delegation_phase"] == "waiting"
    child = await claim_next(runtime, settings)
    assert "total,42" in child["input"]
    if long_file:
        assert "规划文档-第一部分(一至三章).txt" in child["input"]
        assert "甲" * 10000 in child["input"]
    for action in [
        {"type": "todo_list", "items": [{"text": "Verify totals", "completed": False}]},
        {"type": "command_execution", "command": "pytest --token private-option", "exit_code": 1},
        {
            "type": "file_change",
            "changes": [
                {"path": "/private/run/order.py", "kind": "update", "diff": "+private-diff\n-old"}
            ],
        },
    ]:
        await repo.append(
            child["id"],
            child["owner"],
            "codex.item.completed",
            {"item": action},
            lease_epoch=child["lease_epoch"],
        )
    active = await client.get(f"/api/v1/runs/{parent['id']}/trace", headers=headers)
    assert active.status_code == 200, active.text[:300]
    assert "no-store" in active.headers["cache-control"]
    assert active.json()["nodes"][1]["status"] == "running"
    assert "Check totals" in active.json()["nodes"][1]["input"]
    node = active.json()["nodes"][1]
    assert node["plan"] == [{"step": "Verify totals", "status": "pending"}]
    assert node["activity"][-2]["command"] == "pytest"
    assert node["activity"][-2]["phase"] == "failed"
    assert node["activity"][-1]["changes"] == [
        {"path": "order.py", "kind": "update", "added": 1, "removed": 1}
    ]
    assert all(x not in active.text for x in ("private-option", "private-diff", "/private/run"))
    assert child["config"]["lineage"]["parent_run_id"] == str(parent["id"])
    assert not delegation.enabled(child)
    await finish(runtime, child, "Total is 42")
    await asyncio.gather(*(delegation.reconcile(runtime.groups.business) for _ in range(2)))
    summary = await claim_next(runtime, settings)
    assert summary and "Total is 42" in summary["input"]
    assert summary["config"]["lineage"]["invocation"] == "assistant_summary"
    await finish(runtime, summary, "Report: 42")
    await delegation.reconcile(runtime.groups.business)
    final = await get()
    assert final["status"] == "completed" and final["output"] == "Report: 42", final["config"].get(
        "delegation_phase"
    )
    assert final["config"]["delegation_phase"] == "settled"
    history = await client.get(f"/api/v1/runs/{parent['id']}/trace", headers=headers)
    assert [node["output"] for node in history.json()["nodes"]] == [
        "Report: 42",
        "Total is 42",
        "Report: 42",
    ]
    assert "system_prompt" not in history.text
    feed = await asyncio.wait_for(
        client.get(f"/api/v1/runs/{parent['id']}/trace/events", headers=headers), 5
    )
    assert feed.status_code == 200 and feed.text.count("event: trace.snapshot") == 1
    assert "private-option" not in feed.text and "Verify totals" in feed.text
    assert not await repo.claim(runtime.worker.owner, 30, settings.tenant_id)


async def test_parent_cancel(platform):
    _, runtime, settings = platform
    parent, tools, other, _ = await prepare(platform)
    receipt = await tools.execute(
        "delegate_employee", {"employee_id": other["id"], "task": "Check totals"}
    )
    assert receipt["ok"], receipt
    await finish(runtime, parent, "Scheduled")
    repo = runtime.repository
    await repo.cancel(parent["id"], settings.tenant_id)
    await delegation.reconcile(runtime.groups.business)
    final = await repo.get(parent["id"], settings.tenant_id)
    assert final["status"] == "cancelled"
    child = UUID(final["config"]["delegations"][0]["run_id"])
    row = await repo.get(child, settings.tenant_id)
    assert row["status"] == "cancelled"
    from agent_platform.core_platform.platform_services.observability.service import (
        ObservabilityService,
    )

    detail = await ObservabilityService(repo.engine).run_detail(settings.tenant_id, row)
    assert detail["termination_reason"] == "parent"


@pytest.mark.parametrize("protocol", ["cli_exec", "app_server"])
@pytest.mark.parametrize("mode", ["single", "serial", "parallel"])
async def test_team_return(platform, monkeypatch, mode, protocol):
    client, runtime, settings = platform
    second, _ = await create_agent(client)
    parent, tools, first, headers = await prepare(
        platform, document=b"Shared evidence" if mode != "single" else None
    )
    people = [first, second]
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text(
                "UPDATE agent_versions SET config=CAST(:config AS jsonb) WHERE agent_id IN (:a,:b)"
            ),
            {
                "a": UUID(first["id"]),
                "b": UUID(second["id"]),
                "config": json.dumps(
                    {
                        "system_prompt": "test",
                        "tool_names": [],
                        "knowledge_base_ids": [],
                        "engine": {
                            "engine_id": "codex",
                            "protocol_id": protocol,
                            "adapter_version": "v1",
                        },
                        "codex": {"version": "0.177.0", "protocol": protocol},
                        "react": None,
                    }
                ),
            },
        )
    original_diagnose = team_dispatch.diagnose
    monkeypatch.setattr(team_dispatch, "diagnose", AsyncMock())
    monkeypatch.setattr(runtime.groups.business.agents, "validate_execution", lambda cfg: None)
    response = await client.post(
        "/api/v1/ai-teams",
        json={
            "name": "Report team",
            "description": "Research",
            "members": [{"agent_id": a["id"], "role": "Analyst"} for a in people],
            "owner_agent_id": first["id"],
            "default_agent_id": second["id"],
        },
    )
    assert response.status_code == 201, response.text
    team = response.json()
    found = await tools.execute("search_teams", {"query": "Report"})
    assert found["ok"], found
    assert len(found["data"][0]["members"]) == 2, found
    args = {
        "team_id": team["id"],
        "task": "Report",
        "mode": mode,
        "assignments": [{"agent_id": a["id"], "instruction": "Check details"} for a in people]
        if mode != "single"
        else [],
    }
    if mode == "serial":
        args["attachment_ids"] = parent["config"]["attachment_ids"]
    if protocol == "app_server" and mode == "single":
        # Revocation between discovery and submission must invalidate cached IDs.
        with monkeypatch.context() as revoked:
            revoked.setattr(team_dispatch, "diagnose", original_diagnose)
            revoked.setattr(
                runtime.groups.business.submission.settings, "codex_trusted_tenants", ()
            )
            assert (await tools.execute("search_teams", {"query": "Report"}))["data"] == []
            assert (await tools.execute("search_employees", {}))["data"] == []
            refused = await tools.execute("delegate_team", args)
            assert refused.get("error") == "tenant_not_allowed", refused
            direct = await tools.execute(
                "delegate_employee", {"employee_id": first["id"], "task": "Report"}
            )
            assert direct.get("error") == "tenant_not_allowed", direct
    receipt = await tools.execute("delegate_team", args)
    assert receipt["ok"], receipt
    await finish(runtime, parent, "Started")
    key = {
        "id": UUID(receipt["data"]["task_id"]),
        "team_id": UUID(team["id"]),
        "created_by": "enterprise:" + parent["authorization_owner_id"],
    }
    for index in range(1 if mode == "single" else 3):
        row = await claim_next(runtime, settings)
        assert row
        line = row["config"]["lineage"]
        assert line["parent_run_id"] == str(parent["id"]) and line["team_task_id"] == str(key["id"])
        assert line["invocation"] == ("team_summary" if index == 2 else "team_member")
        if mode != "single":
            assert row["config"]["attachment_ids"] == parent["config"]["attachment_ids"]
            assert "Shared evidence" not in row["input"]
            reader = runtime.worker.runtime.tools_for_run(row, AsyncMock())
            result = await reader.execute(
                "read_attachment", {"attachment_id": parent["config"]["attachment_ids"][0]}
            )
            assert result["data"]["chunks"][0]["content"] == "Shared evidence"
        await finish(runtime, row, f"result {index}")
        if mode == "serial" or (mode == "parallel" and index == 1):
            await team_dispatch.advance(runtime.groups.business, key)
    await delegation.reconcile(runtime.groups.business)
    summary = await claim_next(runtime, settings)
    assert summary and summary["config"]["lineage"]["invocation"] == "assistant_summary"
    await finish(runtime, summary, "All done")
    await delegation.reconcile(runtime.groups.business)
    assert (await runtime.repository.get(parent["id"], settings.tenant_id))["output"] == "All done"
    response = await client.get(f"/api/v1/runs/{parent['id']}/trace", headers=headers)
    assert response.status_code == 200, response.text[:300]
    trace = response.json()
    assert trace["teams"][0]["mode"] == mode
    assert trace["teams"][0]["output"] == ("result 0" if mode == "single" else "result 2")
    assert sum(bool(n["team"]) for n in trace["nodes"]) == (1 if mode == "single" else 3)


async def test_worker_roundtrip(platform, monkeypatch):
    from langchain_core.messages import AIMessage
    from test_runtime_engine import SequenceModel

    _, runtime, settings = platform
    parent, _, other, _ = await prepare(platform)
    model = SequenceModel(
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "delegate_employee",
                    "args": {"employee_id": other["id"], "task": "Review"},
                    "id": "one",
                }
            ],
        ),
        AIMessage(content="Handed off"),
        AIMessage(content="Finding 123"),
        AIMessage(content="Final answer 123"),
    )
    monkeypatch.setattr(runtime.worker.runtime, "bound_model", lambda *args: model)
    await runtime.worker._execute(parent)
    assert (await runtime.repository.get(parent["id"], settings.tenant_id))["config"].get(
        "delegation_phase"
    ) == "waiting"
    await runtime.worker._execute(await claim_next(runtime, settings))
    await delegation.reconcile(runtime.groups.business)
    await runtime.worker._execute(await claim_next(runtime, settings))
    await delegation.reconcile(runtime.groups.business)
    row = await runtime.repository.get(parent["id"], settings.tenant_id)
    assert row["status"] == "completed" and row["output"] == "Final answer 123", row["error_code"]


@pytest.mark.parametrize("mode", ["cancel", "timeout", "failed", "denied"])
async def test_delegation_terminal_paths(platform, mode):
    _, runtime, settings = platform
    parent, tools, other, _ = await prepare(platform)
    receipt = await tools.execute(
        "delegate_employee", {"employee_id": other["id"], "task": "Review"}
    )
    assert receipt["ok"], receipt
    if mode == "cancel":
        response = await tools.execute("cancel_task", {"task_id": receipt["data"]["task_id"]})
        assert response["data"]["status"] == "cancelled"
    await finish(runtime, parent, "Waiting")
    repo = runtime.repository
    if mode == "timeout":
        async with repo.engine.begin() as c:
            await c.execute(
                text("UPDATE runtime_runs SET lease_until=now()-interval '1 minute' WHERE id=:id"),
                {"id": parent["id"]},
            )
    if mode == "denied":
        async with repo.engine.begin() as c:
            await c.execute(
                text("UPDATE enterprise_users SET enabled=false WHERE id=:id"),
                {"id": UUID(parent["authorization_owner_id"])},
            )
    if mode == "failed":
        child = await claim_next(runtime, settings)
        await repo.finish(
            child["id"],
            child["owner"],
            "failed",
            error="execution_error",
            lease_epoch=child["lease_epoch"],
        )
    await delegation.reconcile(runtime.groups.business)
    final = await repo.get(parent["id"], settings.tenant_id)
    assert final["status"] == ("cancelled" if mode == "cancel" else "failed")
    assert (
        final["error_code"]
        == {
            "timeout": "delegation_timeout",
            "denied": "delegation_denied",
            "cancel": None,
            "failed": "delegation_failed",
        }[mode]
    )
    assert not await repo.claim(runtime.worker.owner, 30, settings.tenant_id)
    assert not (await tools.execute("search_employees", {}))["ok"]


async def test_cli_delegation_scoped_approvals():
    import tomllib
    from types import SimpleNamespace

    from agent_platform.core_platform.agent_execution.adapters.codex.workspace_bridge import (
        WorkspaceBridge,
    )

    tools = delegation.DelegationTools(SimpleNamespace(schemas=[]), None, None)
    bridge = WorkspaceBridge(tools)
    try:
        server = tomllib.loads(await bridge.start())["mcp_servers"]["nexusdesk"]
        assert set(server["tools"]) == {"delegate_employee", "delegate_team", "cancel_task"}
        response = await bridge._dispatch({"id": 1, "method": "tools/list"})
        assert {
            s["name"] for s in response["result"]["tools"] if not s["annotations"]["readOnlyHint"]
        } == set(server["tools"])
    finally:
        await bridge.close()
    unbound = WorkspaceBridge(SimpleNamespace(schemas=tools.schemas))
    try:
        assert "approval_mode" not in await unbound.start()
    finally:
        await unbound.close()


async def test_new_coordinator_resumes_and_falls_back_once(platform, monkeypatch):
    from agent_platform.applications.customer_service.main import create_app

    _, runtime, settings = platform
    parent, tools, other, _ = await prepare(platform)
    receipt = await tools.execute(
        "delegate_employee", {"employee_id": other["id"], "task": "Review"}
    )
    assert receipt["ok"]
    await finish(runtime, parent, "Scheduled")
    child = await claim_next(runtime, settings)
    # Disable the old instance's scanner while a fresh app acquires the same persisted work.
    original = delegation.reconcile

    async def fresh_only(services):
        if services is not runtime.groups.business:
            await original(services)

    monkeypatch.setattr(delegation, "reconcile", fresh_only)
    await finish(runtime, child, "Verified result")
    restarted = create_app(settings)
    async with restarted.router.lifespan_context(restarted):
        fresh = restarted.state.runtime
        summary = await claim_next(fresh, settings)
        assert summary and summary["config"]["lineage"]["parent_run_id"] == str(parent["id"])
        assert not summary["config"]["agent"]["config"]["tool_names"]
        await fresh.repository.finish(
            summary["id"],
            summary["owner"],
            "failed",
            error="execution_error",
            lease_epoch=summary["lease_epoch"],
        )
        await asyncio.gather(original(runtime.groups.business), original(fresh.groups.business))
    saved = await runtime.repository.get(parent["id"], settings.tenant_id)
    assert saved["status"] == "completed" and saved["output"] == "Verified result"
    async with runtime.repository.engine.connect() as c:
        count = await c.scalar(
            text(
                "SELECT count(*) FROM conversation_messages WHERE run_id=:rid AND role='assistant'"
            ),
            {"rid": parent["id"]},
        )
    assert count == 1


async def test_default_assistant(platform):
    client, runtime, settings = platform
    employee, _, other, headers = await prepare(platform)
    assert employee["config"]["lineage"]["entry_point"] == "workspace_employee"
    await finish(runtime, employee, "ok")
    root = "/api/v1/conversations/assistant"
    url = root + "/sessions"
    assert (await client.post(url, headers=headers)).status_code == 409
    rows = (await client.get(root + "/candidates", headers=headers)).json()
    aid = rows[0]["id"]
    assert rows[0]["resource_mode"] == "global"

    async def bind(version, **values):
        return await client.put(
            "/api/v1/system/settings/general", json={"version": version, "values": values}
        )

    assert (await bind(0, assistantAgentId=str(uuid4()))).status_code == 409
    assert (await bind(0, assistantAgentId=aid)).status_code == 200
    created = await client.post(url, headers=headers)
    assert created.status_code == 201, created.text
    cid = created.json()["id"]
    path = f"/api/v1/conversations/{cid}/messages"
    sent = await client.post(path, headers=headers, json={"content": "hello"})
    assert sent.status_code == 202, sent.text
    row = await claim_next(runtime, settings)
    assert row["config"]["lineage"]["entry_point"] == "workspace_assistant"
    assert isinstance(
        runtime.worker.runtime.tools_for_run(row, AsyncMock()), delegation.DelegationTools
    )
    await finish(runtime, row, "done")
    history = (await client.get(url, headers=headers)).json()["sessions"]
    assert len(history) == 1 and history[0]["title"] == "hello"
    recent = await client.get(
        "/api/v1/conversations?workspace_history=true&page_size=10&page=1", headers=headers
    )
    chat = next(item for item in recent.json()["items"] if item["id"] == cid)
    assert chat["title"] == "hello"
    assert chat["preview"] == "done"
    steps_url = f"/api/v1/conversations/{cid}/workspace-steps"
    for rid, expected in [(row["id"], True), (uuid4(), False)]:
        events = await client.get(steps_url, headers=headers, params={"run_id": str(rid)})
        assert events.status_code == 200
        items = events.json()["items"]
        assert bool(items) is expected
        assert all(event["run_id"] == str(rid) for event in items)
    user = await invite(client, "second-user", "operator")
    _, second = await activate(client, "second-user", user["temporary_password"])
    second["X-Workspace-ID"] = "default"
    assert (await client.get(url, headers=second)).json()["sessions"] == []
    assert (await client.get(f"/api/v1/conversations/{cid}", headers=second)).status_code in (
        403,
        404,
    )
    assert (await bind(1, assistantAgentId=other["id"])).status_code == 200
    resumed = await client.post(
        "/api/v1/runs",
        headers=headers,
        json={"conversation_id": created.json()["external_id"], "message": "again"},
    )
    assert resumed.status_code == 409, resumed.text
    assert (await client.post(path, headers=headers, json={"content": "again"})).status_code == 409
    assert (await client.post(url, headers=headers)).json()["agent_id"] == other["id"]
    status = f"/api/v1/agents/{other['id']}/work-status"
    assert (await client.patch(status, json={"enabled": False})).status_code == 200
    assert (await client.post(url, headers=headers)).status_code == 409
    assert (await client.patch(status, json={"enabled": True})).status_code == 200
    active = (await client.post(url, headers=headers)).json()
    assert (await bind(2, assistant=False)).status_code == 200
    resumed = await client.post(
        "/api/v1/runs",
        headers=headers,
        json={"conversation_id": active["external_id"], "message": "again"},
    )
    assert resumed.status_code == 409, resumed.text
    assert (await client.post(url, headers=headers)).status_code == 409


async def test_scoped_role_revocation_blocks_existing_assistant(platform):
    from agent_platform.core_platform.authorization.bindings import live_actions, restore_binding

    client, runtime, settings = platform
    parent, tools, employee, headers = await prepare(platform)
    binding = restore_binding(parent)
    rid = uuid4()
    values = {
        "tenant": settings.tenant_id,
        "rid": rid,
        "uid": UUID(binding.principal_id),
        "business": binding.business_id,
        "workspace": binding.workspace_id,
    }
    async with runtime.repository.engine.begin() as conn:
        assert "runtime.run" in await live_actions(conn, binding)
        await conn.execute(
            text("INSERT INTO roles(id,tenant_id,name) VALUES(:rid,:tenant,'Assistant reader')"),
            values,
        )
        await conn.execute(
            text(
                "INSERT INTO role_actions(role_id,business_id,workspace_id,action_code) VALUES(:rid,:business,:workspace,'ticket.read')"
            ),
            values,
        )
        await conn.execute(
            text(
                "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES(:rid,:uid,:business,:workspace)"
            ),
            values,
        )
        await conn.execute(
            text("DELETE FROM role_memberships WHERE user_id=:uid AND role_id<>:rid"), values
        )
        assert await live_actions(conn, binding) == {"ticket.read"}
    for name, args in [
        ("search_employees", {}),
        ("search_teams", {}),
        ("delegate_employee", {"employee_id": employee["id"], "task": "Review"}),
    ]:
        result = await tools.execute(name, args)
        assert not result["ok"] and result["error"] == "delegation_denied", result
    response = await client.post("/api/v1/conversations/assistant/sessions", headers=headers)
    assert response.status_code in {401, 403}
    await finish(runtime, parent, "sensitive response")
    final = await runtime.repository.get(parent["id"], settings.tenant_id)
    assert final["status"] == "failed" and final["error_code"] == "IAM_DENY"
    assert not final["output"]


@pytest.mark.parametrize(
    ("operation", "team", "required"),
    [
        ("search_employees", False, {"agent.read", "runtime.run"}),
        ("delegate_team", True, {"team.task.submit", "team.read", "agent.read", "team.task.read"}),
        ("cancel_task", True, {"team.task.control", "team.task.read"}),
        ("get_task_result", True, {"team.task.read"}),
    ],
)
async def test_delegation_actions(operation, team, required):
    assert delegation.required_actions(operation, team) == required


async def test_private_reference_delegation(platform):
    client, runtime, settings = platform
    user = await invite(client, "other-owner", "operator")
    _, foreign = await activate(client, "other-owner", user["temporary_password"])
    foreign["X-Workspace-ID"] = "default"
    raw = ("甲" * 49990 + "预算 42").encode()
    parent, tools, other, headers = await prepare(platform, document=raw)
    aid = parent["config"]["attachment_ids"][0]
    denied = await client.get(f"/api/v1/runs/{parent['id']}/trace", headers=foreign)
    assert denied.status_code in {403, 404}
    trace_url = f"/api/v1/runs/{parent['id']}/trace"
    assert (
        await client.get(trace_url + "/events", headers=foreign)
    ).status_code == denied.status_code
    async with runtime.repository.engine.begin() as c:
        await runtime.repository._event(
            c,
            parent["id"],
            "knowledge.retrieved",
            {
                "query": "api_key=private-value",
                "sources": [{"document_id": str(uuid4()), "excerpt": "private-chunk"}],
            },
        )
    snapshot = await client.get(trace_url, headers=headers)
    assert snapshot.status_code == 200
    assert "private-value" not in snapshot.text and "private-chunk" not in snapshot.text
    assert snapshot.json()["nodes"][0]["resources"][0]["kind"] == "attachment"
    assert parent["input"] == "Please get a report"
    path = f"/api/v1/attachments/{aid}"
    assert (await client.get(path + "/download", headers=headers)).content == raw
    assert (await client.get(path + "/download", headers=foreign)).status_code == 404
    denied_context = await client.put(
        f"/api/v1/conversations/{parent['conversation_id']}/attachments",
        headers=foreign,
        json={"revision": 1, "attachment_ids": []},
    )
    assert denied_context.status_code in {403, 404}
    listing = await client.get("/api/v1/attachments", headers=headers, params={"q": "PLAN"})
    assert "no-store" in listing.headers["cache-control"]
    assert [item["id"] for item in listing.json()["items"]] == [aid]
    assert (await client.get("/api/v1/attachments", headers=foreign)).json()["items"] == []
    history = await client.get(
        f"/api/v1/conversations/{parent['conversation_id']}/history", headers=headers
    )
    assert history.json()["items"][0]["attachments"][0]["id"] == aid
    args = {"employee_id": other["id"], "task": "Check totals", "attachment_ids": [aid]}
    denied = await tools.execute("delegate_employee", {**args, "attachment_ids": [str(uuid4())]})
    assert not denied["ok"] and denied["error"] == "attachment_denied", denied
    delegated = await tools.execute("delegate_employee", args)
    assert delegated["ok"], delegated
    await finish(runtime, parent, "Scheduled")
    child = await claim_next(runtime, settings)
    assert child["input"] == "Check totals"
    reader = runtime.worker.runtime.tools_for_run(child, AsyncMock())
    assert (await reader.execute("list_attachments", {}))["data"][0]["id"] == aid
    result = await reader.execute("search_attachment", {"attachment_id": aid, "query": "预算"})
    assert "预算 42" in result["data"]["chunks"][0]["content"]
    assert (await client.delete(path, headers=headers)).status_code == 204
    assert (await client.get("/api/v1/attachments", headers=headers)).json()["items"] == []
    assert not (await reader.execute("read_attachment", {"attachment_id": aid}))["ok"]
    await finish(runtime, child, "done")


async def test_follow_up_context_and_clear(platform):
    client, runtime, settings = platform
    parent, _, _, headers = await prepare(platform, document=b"Project 42")
    aid = parent["config"]["attachment_ids"][0]
    cid = parent["conversation_id"]
    base = f"/api/v1/conversations/{cid}"
    await finish(runtime, parent, "Done")

    async def history():
        response = await client.get(base + "/history", headers=headers)
        assert response.status_code == 200, response.text
        return response.json()["attachment_context"]

    async def select(ids, revision):
        return await client.put(
            base + "/attachments",
            headers=headers,
            json={"attachment_ids": ids, "revision": revision},
        )

    assert (await history())["items"][0]["id"] == aid
    fresh = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={
            "external_id": f"workspace-{uuid4()}",
            "agent_id": parent["config"]["agent"]["id"],
            "channel": "workspace",
        },
    )
    assert fresh.status_code == 201, fresh.text
    other = await client.get(f"/api/v1/conversations/{fresh.json()['id']}/history", headers=headers)
    assert other.json()["attachment_context"] == {"revision": 0, "items": []}
    # Emulate a conversation created before migration 0116.
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("DELETE FROM workspace_conversation_attachments WHERE conversation_id=:cid"),
            {"cid": cid},
        )
    assert (await history())["revision"] == 0
    response = await client.post(base + "/messages", headers=headers, json={"content": "Continue"})
    assert response.status_code == 202, response.text
    follow = await claim_next(runtime, settings)
    assert follow["config"]["attachment_ids"] == [aid]
    assert follow["input"] == "Continue"
    await finish(runtime, follow, "Ready")
    assert (await select([], 0)).status_code == 409
    assert (await select([str(uuid4())], 1)).status_code == 404
    assert (await select([], 1)).status_code == 200
    stale = await client.post(
        base + "/messages",
        headers=headers,
        json={"content": "Stale", "attachment_revision": 1, "attachment_ids": [aid]},
    )
    assert stale.status_code == 409, stale.text
    assert (await history()) == {"revision": 2, "items": []}
    assert (await client.get("/api/v1/attachments/" + aid, headers=headers)).status_code == 200
    response = await client.post(
        base + "/messages", headers=headers, json={"content": "No more files"}
    )
    assert response.status_code == 202, response.text
    clean = await claim_next(runtime, settings)
    assert not clean["config"].get("attachment_ids")
    await finish(runtime, clean, "OK")
    assert (await select([aid], 2)).status_code == 200
    assert (await history())["items"][0]["id"] == aid
    assert (await client.delete("/api/v1/attachments/" + aid, headers=headers)).status_code == 204
    assert not (await history())["items"]


async def test_delegate_implicit_and_empty_selection(platform, tmp_path):
    import os

    from agent_platform.applications.platform_runtime.attachment_inputs import stage_inputs

    _, runtime, settings = platform
    parent, tools, employee, _ = await prepare(platform, document=b"Project 42")
    for include in [True, False]:
        args = {"employee_id": employee["id"], "task": "Use inputs" if include else "Ignore inputs"}
        if not include:
            args["attachment_ids"] = []
        receipt = await tools.execute("delegate_employee", args)
        assert receipt["ok"], receipt
        child = await claim_next(runtime, settings)
        assert child["config"].get("attachment_ids", []) == (
            parent["config"]["attachment_ids"] if include else []
        )
        if include and os.name == "posix":
            async with stage_inputs(runtime.repository.engine, settings, child, tmp_path):
                source = tmp_path / ".nexusdesk-inputs" / "input-01.txt"
                assert source.read_bytes() == b"Project 42"
                assert source.stat().st_mode & 0o777 == 0o400
            assert not source.parent.exists()
        await finish(runtime, child, "Done")
    await finish(runtime, parent, "Submitted")


async def test_cleanup_waits_for_delegation_workers(monkeypatch):
    import test_platform_postgres as harness

    running = set()
    stopped = set()
    cleanup_order = []
    channel_shutdown = []

    def track(module):
        serve = module.serve

        async def tracked(services):
            running.add(module)
            try:
                await serve(services)
            finally:
                stopped.add(module)

        monkeypatch.setattr(module, "serve", tracked)

    cleanup = harness._cleanup_platform

    async def observe(settings):
        cleanup_order.append(stopped.copy())
        await cleanup(settings)

    track(delegation)
    track(team_dispatch)
    monkeypatch.setattr(harness, "_cleanup_platform", observe)
    async with harness._platform_session() as session:
        channels = session[1].groups.business.channels
        stop = channels.stop

        async def observe_stop():
            channel_shutdown.append(stopped.copy())
            await stop()

        monkeypatch.setattr(channels, "stop", observe_stop)
        await prepare(session, document=b"Project 42")
        assert running == {delegation, team_dispatch}
        assert not stopped
    assert channel_shutdown[0] == set()
    assert cleanup_order == [{delegation, team_dispatch}]


async def test_turn_controls(platform):
    from agent_platform.core_platform.agent_execution.reliability.ownership import (
        ExecutionOwnership,
    )
    from agent_platform.core_platform.agent_runtime.controls import TurnMailbox, expire_controls

    client, runtime, _ = platform
    run, _, _, headers = await prepare(platform)
    engine = runtime.repository.engine
    box = TurnMailbox(engine, ExecutionOwnership(run["id"], run["owner"], run["lease_epoch"]))
    turn = await box.create("channel", {"steer": True}, 60)
    question = await box.create("input", {"question": "choose"}, 60)
    path = f"/api/v1/runs/{run['id']}"
    url = f"{path}/interactions/{question}/respond"
    body = {
        "turn": str(turn),
        "client_id": str(uuid4()),
        "decision": "answer",
        "value": "private-answer",
    }
    assert (await client.get(path + "/interactions", headers=headers)).status_code == 200
    assert (await client.post(url, json=body)).status_code in (403, 404)
    assert (
        await client.post(url, json={**body, "turn": str(uuid4())}, headers=headers)
    ).status_code == 409
    for _ in range(2):
        response = await client.post(url, json=body, headers=headers)
        assert response.status_code == 202, response.text
    assert (
        await client.post(url, json={**body, "client_id": str(uuid4())}, headers=headers)
    ).status_code == 409
    trace = await client.get(path + "/trace", headers=headers)
    assert "private-answer" not in trace.text and str(question) in trace.text
    assert (await box.claim())["answer"] == "private-answer"
    assert await box.claim() is None
    await box.settle(question, "delivered")
    deny = await box.create("file", {"allow": False}, 60)
    res = await client.post(
        f"{path}/interactions/{deny}/respond",
        headers=headers,
        json={"turn": str(turn), "client_id": str(uuid4()), "decision": "approve_once"},
    )
    assert res.status_code == 409
    steer = {**body, "client_id": str(uuid4()), "decision": "steer"}
    assert (await client.post(path + "/steer", headers=headers, json=steer)).status_code == 202
    await finish(runtime, run, "ok")
    await expire_controls(engine)
    assert (await client.post(path + "/steer", headers=headers, json=steer)).status_code == 409
    async with engine.connect() as conn:
        assert not (
            await conn.execute(
                text("SELECT 1 FROM runtime_controls WHERE run_id=:id AND answer IS NOT NULL"),
                {"id": run["id"]},
            )
        ).first()
