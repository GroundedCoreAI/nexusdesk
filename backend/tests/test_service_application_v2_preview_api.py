"""API-level checks for previews that run the real customer chain.

A preview opens a ``kind='preview'`` application session and submits the
message through the same routing, queue and worker path a customer message
takes. The tests below assert the persisted trace, source isolation and the
write-skill gates; the worker is driven manually because the platform fixture
runs with ``embedded_worker=False``.
"""

from uuid import uuid4

import pytest
from sqlalchemy import text
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


async def _create_application(client, agent, *, key=None):
    application_key = key or "preview-" + uuid4().hex[:12]
    response = await client.post(
        "/api/v1/service-apps",
        json={
            "key": application_key,
            "name": "预览测试应用",
            "description": "",
            "agent_id": agent["id"],
            "agent_version": 1,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _add_handoff_skill(client, application_key):
    response = await client.post(
        f"/api/v1/service-apps/{application_key}/skills",
        json={
            "key": "handoff",
            "name": "转人工",
            "type": "handoff",
            "description": "进入人工队列",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _publish(client, application_key):
    detail = (await client.get(f"/api/v1/service-apps/{application_key}")).json()
    response = await client.post(
        f"/api/v1/service-apps/{application_key}/publish",
        json={"revision": detail["revision"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _add_http_connection(client, application_key):
    response = await client.post(
        f"/api/v1/service-apps/{application_key}/connections",
        json={
            "key": "tickets",
            "name": "工单接口",
            "executor_kind": "http",
            "endpoint": "https://business.example.com/tickets",
            "method": "POST",
            "public_headers": {},
            "auth_kind": "none",
            "timeout_seconds": 5,
            "max_response_bytes": 2048,
            "config": {},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _add_write_skill(client, application_key):
    response = await client.post(
        f"/api/v1/service-apps/{application_key}/skills",
        json={
            "key": "ticket_create",
            "name": "创建工单",
            "type": "action",
            "connection_key": "tickets",
            "write_operation": True,
            "safety": {"requires_confirmation": True},
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"title": {"type": "string"}},
                "required": ["title"],
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _update_application(client, application_key, detail, **overrides):
    payload = {
        "agent_id": detail["agent_id"],
        "agent_version": detail["agent_version"],
        "revision": detail["revision"],
        **overrides,
    }
    response = await client.put(
        f"/api/v1/service-apps/{application_key}",
        json=payload,
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _runtime_conversation(runtime, conversation_id):
    async with runtime.groups.runtime.engine.connect() as connection:
        return (
            await connection.execute(
                text(
                    "SELECT source,application_id,application_version,agent_id,agent_version"
                    " FROM runtime_conversations WHERE id=CAST(:id AS uuid)",
                ),
                {"id": conversation_id},
            )
        ).mappings().one()


async def _drive_worker(runtime, settings, run_id):
    row = await runtime.repository.claim(runtime.worker.owner, 30, settings.tenant_id)
    assert row is not None, "run was not queued"
    assert str(row["id"]) == str(run_id)
    await runtime.worker._execute(row)
    return row


async def test_preview_runs_the_real_chain_and_persists_kind_preview(platform):
    client, runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    agent, _ = await create_agent(client)
    application = await _create_application(client, agent)

    response = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "预览真实链路", "session_key": "sess-1"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["draft"] is True
    assert payload["trace"]["conversation_id"]
    assert payload["trace"]["ledger_conversation_id"]
    assert payload["trace"]["simulation"] is False
    run_id = payload["trace"]["run_id"]
    assert run_id
    # wait=0: the run is queued but not executed yet.
    assert payload["status"] == "timeout"

    await _drive_worker(runtime, settings, run_id)

    history = (
        await client.get(f"/api/v1/service-apps/{application['key']}/previews")
    ).json()
    assert history["total"] == 1
    item = history["items"][0]
    assert item["run_id"] == run_id
    assert item["status"] == "completed"
    assert item["draft"] is True
    assert item["input"] == "预览真实链路"

    detail = (
        await client.get(
            f"/api/v1/service-apps/{application['key']}/previews/{item['id']}",
        )
    ).json()
    assert detail["status"] == "completed"
    assert isinstance(detail["reply"], str)
    assert detail["trace"]["run_id"] == run_id
    # A refreshed drawer must show the same identity as the live payload: the
    # trace is rebuilt from the run snapshot, not from the summary row.
    assert detail["trace"]["application_key"] == application["key"]
    assert detail["trace"]["application_version"] == (
        payload["trace"]["application_version"]
    )
    assert detail["trace"]["ledger_conversation_id"] == (
        payload["trace"]["ledger_conversation_id"]
    )
    assert detail["trace"]["status"] == "submitted"
    assert detail["trace"]["simulation"] is False
    assert detail["trace"]["skills"] == payload["trace"]["skills"]

    conv = await _runtime_conversation(runtime, payload["trace"]["conversation_id"])
    assert conv["source"] == "debug"

    async with runtime.groups.runtime.engine.connect() as connection:
        ledger_kind = (
            await connection.execute(
                text(
                    "SELECT kind FROM service_application_conversations"
                    " WHERE id=CAST(:id AS uuid)",
                ),
                {"id": payload["trace"]["ledger_conversation_id"]},
            )
        ).scalar()
    assert ledger_kind == "debug"

    # Workbench isolation: the preview conversation never appears in the
    # customer conversation list or counts.
    workbench = (await client.get("/api/v1/conversations?page=1&page_size=50")).json()
    assert all(
        str(item["id"]) != payload["trace"]["conversation_id"]
        for item in workbench["items"]
    )


async def test_preview_session_reuses_the_same_debug_conversation(platform):
    client, runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    agent, _ = await create_agent(client)
    application = await _create_application(client, agent)

    first = (
        await client.post(
            f"/api/v1/service-apps/{application['key']}/preview",
            json={"message": "第一句", "session_key": "cont-1"},
        )
    ).json()
    # One active run per conversation (real-chain rule): finish the first
    # debug turn before sending the second, exactly like the drawer does.
    await _drive_worker(runtime, settings, first["trace"]["run_id"])
    second = (
        await client.post(
            f"/api/v1/service-apps/{application['key']}/preview",
            json={"message": "第二句", "session_key": "cont-1"},
        )
    ).json()
    assert second["trace"]["conversation_id"] == first["trace"]["conversation_id"]
    assert second["trace"]["ledger_conversation_id"] == first["trace"]["ledger_conversation_id"]

    fresh = (
        await client.post(
            f"/api/v1/service-apps/{application['key']}/preview",
            json={"message": "新会话", "session_key": "cont-2"},
        )
    ).json()
    assert fresh["trace"]["conversation_id"] != first["trace"]["conversation_id"]

    history = (
        await client.get(f"/api/v1/service-apps/{application['key']}/previews")
    ).json()
    assert history["total"] == 3


async def test_preview_history_filters_by_session_key(platform):
    """A refreshed browser restores only its own session's turns."""

    client, runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    agent, _ = await create_agent(client)
    application = await _create_application(client, agent)

    first = (
        await client.post(
            f"/api/v1/service-apps/{application['key']}/preview",
            json={"message": "会话一句", "session_key": "filter-1"},
        )
    ).json()
    await _drive_worker(runtime, settings, first["trace"]["run_id"])
    (
        await client.post(
            f"/api/v1/service-apps/{application['key']}/preview",
            json={"message": "新会话一句", "session_key": "filter-2"},
        )
    )
    # The second turn's run stays queued; the ledger turn exists either way.

    session_history = (
        await client.get(
            f"/api/v1/service-apps/{application['key']}/previews",
            params={"session_key": "filter-1"},
        )
    ).json()
    assert session_history["total"] == 1
    assert session_history["items"][0]["input"] == "会话一句"

    other = (
        await client.get(
            f"/api/v1/service-apps/{application['key']}/previews",
            params={"session_key": "filter-2"},
        )
    ).json()
    assert other["total"] == 1
    assert other["items"][0]["input"] == "新会话一句"

    unknown = (
        await client.get(
            f"/api/v1/service-apps/{application['key']}/previews",
            params={"session_key": "never-used"},
        )
    ).json()
    assert unknown["total"] == 0

    # Without the filter everything (all debug sessions) is listed.
    everything = (
        await client.get(f"/api/v1/service-apps/{application['key']}/previews")
    ).json()
    assert everything["total"] == 2


async def test_frozen_release_preview_pins_release_agent_and_version(platform):
    client, runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    original_agent, _ = await create_agent(client)
    application = await _create_application(client, original_agent)
    await _add_handoff_skill(client, application["key"])
    first_release = await _publish(client, application["key"])
    assert first_release["published_version"] == 1

    replacement_agent, _ = await create_agent(client)
    detail = (await client.get(f"/api/v1/service-apps/{application['key']}")).json()
    updated = await _update_application(
        client,
        application["key"],
        detail,
        agent_id=replacement_agent["id"],
        agent_version=1,
    )
    assert updated["agent_id"] == replacement_agent["id"]

    frozen = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "测试固定版本", "version": 1, "session_key": "frozen"},
    )
    assert frozen.status_code == 200, frozen.text
    frozen_conv = await _runtime_conversation(
        runtime,
        frozen.json()["trace"]["conversation_id"],
    )
    assert str(frozen_conv["agent_id"]) == original_agent["id"]
    assert frozen_conv["agent_version"] == 1
    assert frozen_conv["application_version"] == 1

    draft = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "测试当前草稿", "session_key": "draft"},
    )
    assert draft.status_code == 200, draft.text
    assert draft.json()["draft"] is True
    draft_conv = await _runtime_conversation(
        runtime,
        draft.json()["trace"]["conversation_id"],
    )
    assert str(draft_conv["agent_id"]) == replacement_agent["id"]
    assert draft_conv["application_version"] == 0


async def test_preview_excludes_write_skills_unless_both_gates_allow_them(platform):
    client, _runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    agent, _ = await create_agent(client)
    application = await _create_application(client, agent)
    await _add_http_connection(client, application["key"])
    await _add_write_skill(client, application["key"])

    read_only = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "默认预览"},
    )
    assert read_only.status_code == 200, read_only.text

    rules_closed = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "测试写预览", "allow_write": True},
    )
    assert rules_closed.status_code == 403, rules_closed.text

    detail = (await client.get(f"/api/v1/service-apps/{application['key']}")).json()
    await _update_application(
        client,
        application["key"],
        detail,
        rules={
            "fallback": "handoff",
            "handoff_queue": "customer-service",
            "handoff_message": "",
            "require_confirmation": True,
            "preview_write_enabled": True,
            "validate_results": True,
        },
    )

    enabled = await client.post(
        f"/api/v1/service-apps/{application['key']}/preview",
        json={"message": "测试写预览", "allow_write": True},
    )
    assert enabled.status_code == 200, enabled.text


async def test_preview_history_requires_the_application_scope(platform):
    client, _runtime, settings = platform
    settings.service_app_preview_wait_seconds = 0
    agent, _ = await create_agent(client)
    application = await _create_application(client, agent)

    missing_id = uuid4()
    missing = await client.get(
        f"/api/v1/service-apps/{application['key']}/previews/{missing_id}",
    )
    assert missing.status_code == 404, missing.text


@pytest.mark.parametrize("published", [False, True])
async def test_simulation_no_live_dispatch(platform, published, monkeypatch):
    from sandbox_simulation_checks import SimulationWrites

    client, runtime, _ = platform
    agent, _ = await create_agent(client)
    key = (await _create_application(client, agent))["key"]
    await _add_handoff_skill(client, key)
    if published:
        await _publish(client, key)
    path = f"/api/v1/service-apps/{key}/simulations"
    from unittest.mock import AsyncMock

    apps = runtime.groups.business.service_apps
    live = AsyncMock(side_effect=AssertionError("live dependency"))
    monkeypatch.setattr(apps.agents, "snapshot", live)
    monkeypatch.setattr(apps.preview_runner, "for_run", live)
    monkeypatch.setattr(apps.preview_runner, "bound_model", live)
    writes = SimulationWrites()
    with writes.watch(runtime):
        response = await client.get(path + "/snapshot" + ("?version=1" if published else ""))
        assert response.status_code == 200, response.text
        meta = response.json()
        body = {"scenario": "handoff-v1", "digest": meta["digest"], "version": meta["version"]}
        assert (await client.post(path, json={**body, "allow_write": True})).status_code == 422
        response = await client.post(path, json=body)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["effects"] == ["would_handoff"], result
        trace = (await client.get("/api/v1" + result["steps_url"])).json()
        assert trace["items"][-1]["kind"] == "simulation.completed"
        assert "DEMO-001" not in str(trace)
        assert (await client.get(f"{path}/{uuid4()}/steps")).status_code == 404
        for patch in ({"scenario": "ticket-v1"}, {"mode": "gateway"}):
            assert (await client.post(path, json={**body, **patch})).json()["status"] == "blocked"
        live.assert_not_called()
        assert writes.allowed["insert execution_steps"] > 0
        assert not writes.unexpected


async def test_knowledge_simulation_gateway_boundaries(platform, monkeypatch):
    from unittest.mock import AsyncMock

    client, runtime, settings = platform
    agent, definition = await create_agent(client)
    app = await _create_application(client, agent)
    path = "/api/v1/service-apps/" + app["key"]
    added = await client.post(
        path + "/skills",
        json={"key": "demo-search", "name": "Synthetic search", "type": "knowledge"},
    )
    assert added.status_code == 201, added.text
    path += "/simulations"
    forbidden = AsyncMock(side_effect=AssertionError("real dependency called"))
    business = runtime.groups.business
    monkeypatch.setattr(business.retrieval, "search", forbidden)
    monkeypatch.setattr(business.retrieval, "search_for_principal", forbidden)
    monkeypatch.setattr(business.skill_sandbox, "submit", forbidden)
    monkeypatch.setattr(runtime.groups.runtime.gateway, "invoke", forbidden)
    meta = (await client.get(path + "/snapshot")).json()
    assert meta["scenarios"] == {"knowledge-v1": "demo-search"}
    body = {"digest": meta["digest"], "scenario": "knowledge-v1"}
    response = await client.post(path, json=body)
    result = response.json()
    assert result["fixture_result"]["return_window_days"] == 7
    assert (
        await client.post(path, json={**body, "digest": "sha256:" + "0" * 64})
    ).status_code == 409
    async with runtime.repository.engine.connect() as conn:
        owner = (
            (
                await conn.execute(
                    text(
                        "SELECT * FROM execution_step_streams WHERE origin_id=:id AND origin='simulation'"
                    ),
                    {"id": result["simulation_id"]},
                )
            )
            .mappings()
            .one()
        )
    approval = {
        "tenant": settings.tenant_id,
        "workspace": owner["workspace_id"],
        "business": owner["business_id"],
        "actor": owner["actor"],
        "application": str(app["id"]),
        "version": None,
        "digest": meta["digest"],
        "profile": definition["config"]["model_profile_id"],
        "profile_version": 1,
        "max_calls": 2,
    }
    gateway = {**body, "mode": "gateway", "consent": True}

    async def gateway_count():
        async with runtime.repository.engine.connect() as connection:
            return await connection.scalar(
                text("SELECT count(*) FROM gateway_calls WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )

    baseline = await gateway_count()
    assert not settings.simulation_gateway_approvals
    for consent in (False, True):
        denied = await client.post(path, json={**gateway, "consent": consent})
        assert denied.status_code == 200
        assert denied.json()["status"] == "blocked"
        assert denied.json()["reason"] == "policy_denied"
        assert await gateway_count() == baseline
        forbidden.assert_not_called()
    settings.simulation_gateway_approvals = [{**approval, "max_calls": 1}]
    assert (await client.post(path, json=gateway)).json()["status"] == "blocked"
    forbidden.assert_not_called()
    settings.simulation_gateway_approvals = [approval]
    calls = []

    async def invoke(tenant, profile, version, request, run_id):
        assert tenant == settings.tenant_id and str(profile) == approval["profile"] and version == 1
        assert run_id is None and definition["config"]["system_prompt"] not in str(request)
        calls.append(request)
        tool_calls = (
            [{"name": "knowledge_search", "args": {"query": "DEMO-FAQ-001"}, "id": "demo"}]
            if len(calls) == 1
            else []
        )
        return {
            "payload": {"content": "" if tool_calls else "synthetic", "tool_calls": tool_calls},
            "call_id": uuid4(),
            "model_name": "fixture",
            "usage": {"input_tokens": 3, "output_tokens": 2},
        }

    monkeypatch.setattr(runtime.groups.runtime.gateway, "invoke", invoke)
    result = (await client.post(path, json=gateway)).json()
    assert result["status"] == "completed", result
    assert len(calls) == 2
    trace = (await client.get("/api/v1" + result["steps_url"])).json()
    kinds = [s["kind"] for s in trace["items"]]
    assert kinds.count("model.completed") == 2
    assert kinds.index("simulation.simulated_read") < kinds.index("feedback.inserted")
    assert "DEMO-FAQ-001" not in str(trace)
    assert len(calls) == 2
    forbidden.assert_not_called()


@pytest.mark.parametrize(
    "response", [None, {"ok": False}, {"ok": True, "result": {"queue": "wrong"}}]
)
async def test_missing_simulated_response_never_reports_success(platform, monkeypatch, response):
    from agent_platform.business_capabilities.customer_service.service_apps.simulation_fixtures import (
        Fixture,
    )

    client, _, _ = platform
    agent, _ = await create_agent(client)
    key = (await _create_application(client, agent))["key"]
    await _add_handoff_skill(client, key)
    path = f"/api/v1/service-apps/{key}/simulations"
    original = Fixture.tools

    def corrupted(self):
        tools = original(self)
        tools.responses = {} if response is None else {self.name: response}
        return tools

    monkeypatch.setattr(Fixture, "tools", corrupted)
    meta = (await client.get(path + "/snapshot")).json()
    result = (
        await client.post(path, json={"digest": meta["digest"], "scenario": "handoff-v1"})
    ).json()
    assert result["status"] == "blocked"
    assert (
        result["effects"] == [] and result["response"] is None and result["fixture_result"] is None
    )
    trace = (await client.get("/api/v1" + result["steps_url"])).json()
    kinds = [item["kind"] for item in trace["items"]]
    assert "simulation.would_handoff" not in kinds
    assert kinds[-1] == "simulation.blocked"


async def test_published_simulation_revocation_on_next_page(platform):
    from test_access_control import activate, invite, login

    client, _, _ = platform
    agent, _ = await create_agent(client)
    key = (await _create_application(client, agent))["key"]
    await _add_handoff_skill(client, key)
    await _publish(client, key)
    path = f"/api/v1/service-apps/{key}/simulations"
    name = "simulation-reviewer"
    invited = await invite(client, name, "operator")
    member = invited["member"]
    _, headers = await activate(client, name, invited["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    meta = await client.get(path + "/snapshot?version=1", headers=headers)
    assert meta.status_code == 200, meta.text
    body = {"version": 1, "digest": meta.json()["digest"], "scenario": "handoff-v1"}
    result = await client.post(path, json=body, headers=headers)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "completed"
    replay = "/api/v1" + result.json()["steps_url"]
    first = await client.get(replay + "?limit=1", headers=headers)
    assert first.status_code == 200 and first.json()["has_more"]
    assert (await client.get(replay)).status_code == 404
    changed = await client.patch(
        "/api/v1/members/" + member["id"],
        json={
            "name": member["name"],
            "role": "viewer",
            "enabled": True,
            "revision": member["revision"],
        },
    )
    assert changed.status_code == 200, changed.text
    _, reduced = await login(client, name)
    reduced["X-Workspace-ID"] = "default"
    params = {"after": first.json()["next_after"], "watermark": first.json()["watermark"]}
    denied = await client.get(replay, params=params, headers=reduced)
    assert denied.status_code == 403 and "items" not in denied.json()
    assert (await client.get(path + "/snapshot?version=1", headers=reduced)).status_code == 403


async def test_custom_role_published_rehearsal_only(platform):
    from test_access_control import activate, invite

    client, services, settings = platform
    agent, _ = await create_agent(client)
    key = (await _create_application(client, agent))["key"]
    await _add_handoff_skill(client, key)
    await _publish(client, key)
    name = "qa-rehearsal"
    member = await invite(client, name, "viewer")
    _, headers = await activate(client, name, member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    params = {"rid": uuid4(), "tenant": settings.tenant_id, "uid": member["member"]["id"]}
    async with services.repository.engine.begin() as c:
        await c.execute(text("DELETE FROM role_memberships WHERE user_id=:uid"), params)
        await c.execute(
            text("INSERT INTO roles(id,tenant_id,name) VALUES(:rid,:tenant,'QA')"), params
        )
        await c.execute(
            text(
                "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES (:rid,:uid,'customer-service','default')"
            ),
            params,
        )
        for code in ("application.simulation.run", "application.simulation.read", "handoff.manage"):
            await c.execute(
                text(
                    "INSERT INTO role_actions(role_id,business_id,workspace_id,action_code) VALUES (:rid,'customer-service','default',:code)"
                ),
                {**params, "code": code},
            )
    path = f"/api/v1/service-apps/{key}/simulations"
    meta = await client.get(path + "/snapshot?version=1", headers=headers)
    assert meta.status_code == 200, meta.text
    assert (await client.get(path + "/snapshot", headers=headers)).status_code == 404
    body = {"version": 1, "digest": meta.json()["digest"], "scenario": "handoff-v1"}
    assert (
        await client.post(path, json={**body, "mode": "gateway"}, headers=headers)
    ).status_code == 403
    result = await client.post(path, json=body, headers=headers)
    assert result.status_code == 200, result.text
    replay = "/api/v1" + result.json()["steps_url"]
    page = await client.get(replay + "?limit=1", headers=headers)
    assert page.status_code == 200 and page.json()["has_more"]
    async with services.repository.engine.begin() as c:
        await c.execute(
            text(
                "DELETE FROM role_actions WHERE role_id=:rid AND action_code='application.simulation.read'"
            ),
            params,
        )
    denied = await client.get(
        replay,
        params={"after": page.json()["next_after"], "watermark": page.json()["watermark"]},
        headers=headers,
    )
    assert denied.status_code == 403
