import asyncio
import tomllib
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from test_access_control import activate, invite
from test_platform_postgres import claim_next, create_agent
from test_platform_postgres import platform as _platform
from test_skill_library_api_postgres import create_with_definition, make_definition, run_skill_test

from agent_platform.applications.platform_runtime.runtime_factory import RuntimeFactory
from agent_platform.business_capabilities.agent_config.global_resources import (
    collaboration_candidates,
)
from agent_platform.core_platform.agent_execution.adapters.codex.workspace_bridge import (
    WorkspaceBridge,
)
from agent_platform.core_platform.agent_runtime.lineage import RunOrigin, build_lineage
from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy
from agent_platform.core_platform.tool_gateway.egress import ToolEgressPolicy
from agent_platform.extension_contracts import RuntimeBindings

platform = _platform


async def allow_connector(conn, settings, principal, tool_id):
    scope = persisted_scope(settings.tenant_id, None)
    grant = GrantInput(
        subject_type="USER",
        subject_id=principal,
        resource_type="CONNECTOR",
        resource_id=f"connector:{tool_id}",
        resource_version="1",
        effect="ALLOW",
        reason="PILOT",
        effective_at=datetime.now(UTC),
    )
    repo = GrantRepository(conn.engine)
    await repo.validate_grant(conn, scope, grant)
    await repo._insert(conn, scope, principal, grant)


@pytest.mark.asyncio
async def test_global_draft(platform):
    client, _, settings = platform
    member = await invite(client, "resource-user", "operator")
    _, headers = await activate(client, "resource-user", member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    identity = RunIdentity(
        principal_id=member["member"]["id"],
        role="operator",
        **persisted_scope(settings.tenant_id, None).model_dump(),
    )
    agent, body = await create_agent(client, tools=["memory_search"], publish=False)
    path = f"/api/v1/agents/{agent['id']}"
    for revision, mode, status in [(1, "global", 200), (2, "manual", 200)]:
        body["config"]["resource_mode"] = mode
        saved = await client.put(path, json={**body, "revision": revision})
        assert saved.status_code == 200, saved.text
        assert saved.json()["draft"]["resource_mode"] == mode
        published = await client.post(path + "/publish", json={"revision": revision + 1})
        assert published.status_code == status, published.text
        assert saved.json()["draft"]["tool_names"] == ["memory_search"]
        if mode == "manual":
            _, runtime, settings = platform
            async with runtime.repository.engine.connect() as conn:
                manual = await runtime.groups.business.agents.snapshot(
                    settings.tenant_id, UUID(agent["id"]), conn
                )
                assert manual["config"]["tool_names"] == ["memory_search"]
                assert not manual["config"]["skill_refs"]
                assert not manual["config"]["knowledge_base_ids"]
        if mode == "global":
            skill = await create_with_definition(
                client,
                make_definition(
                    instructions="Always answer politely.",
                    dependencies={
                        "model_profile_id": body["config"]["model_profile_id"],
                        "model_profile_version": 1,
                    },
                ),
            )
            tested = await run_skill_test(client, skill, {})
            assert tested["status"] == "passed", tested
            release = await client.post(
                f"/api/v1/skills/{skill['key']}/publish",
                json={"revision": 1, "bump": "minor", "release_notes": "Initial release"},
            )
            assert release.status_code == 200, release.text
            kb = (await client.post("/api/v1/knowledge-bases", json={"name": "Dynamic KB"})).json()
            tool = (
                await client.post(
                    "/api/v1/tools",
                    json={
                        "name": "order_lookup",
                        "description": "Order status",
                        "url": "http://127.0.0.1:8010/orders",
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "additionalProperties": False,
                        },
                    },
                )
            ).json()
            async with platform[1].repository.engine.begin() as conn:
                agents = platform[1].groups.business.agents

                async def resolve(owner, agents=agents, settings=settings):
                    return await agents.snapshot(
                        settings.tenant_id,
                        UUID(agent["id"]),
                        conn,
                        resource_query="Hello",
                        resource_identity=owner,
                    )

                for invalid in [None, identity.model_copy(update={"workspace_id": "other"})]:
                    with pytest.raises(DomainError, match="IDENTITY_MISMATCH"):
                        await resolve(invalid)
                denied = await resolve(identity)
                assert "order_lookup" not in denied["config"]["tool_names"]
                await allow_connector(conn, settings, identity.principal_id, tool["id"])
                assert denied["config"]["knowledge_base_ids"] == []
                assert "knowledge_search" not in denied["config"]["tool_names"]
                assert "ticket_lookup" in denied["config"]["tool_names"]
                await GrantRepository._insert(
                    conn,
                    persisted_scope(settings.tenant_id, None),
                    identity.principal_id,
                    GrantInput(
                        subject_type="USER",
                        subject_id=identity.principal_id,
                        resource_id="tool:customer.ticket.lookup",
                        resource_version="v1",
                        effect="DENY",
                        reason="PILOT",
                        effective_at=datetime.now(UTC),
                    ),
                )
                await GrantRepository._insert(
                    conn,
                    persisted_scope(settings.tenant_id, None),
                    identity.principal_id,
                    GrantInput(
                        subject_type="USER",
                        subject_id=identity.principal_id,
                        resource_id="tool:knowledge.search",
                        resource_version="v1",
                        effect="ALLOW",
                        reason="PILOT",
                        effective_at=datetime.now(UTC),
                    ),
                )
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
            result = await client.post(
                f"/api/v1/conversations/{conv.json()['id']}/messages",
                headers=headers,
                json={"content": "Hello"},
            )
            assert result.status_code in (200, 202), result.text
            _, runtime, settings = platform

            row = await runtime.repository.get(UUID(result.json()["run"]["id"]), settings.tenant_id)
            snap = row["config"]["agent"]
            assert snap["config"]["skill_refs"] == [{"id": skill["id"], "version": 1}]
            assert "Always answer politely." in snap["config"]["system_prompt"]
            assert "memory_search" not in snap["config"]["tool_names"]
            assert snap["config"]["knowledge_base_ids"] == [kb["id"]]
            assert "knowledge_search" in snap["config"]["tool_names"]
            assert "ticket_lookup" not in snap["config"]["tool_names"]
            assert any(item.get("id") == tool["id"] for item in snap["tools"])
            await client.patch(f"/api/v1/tools/{tool['id']}", json={"enabled": False})
            async with runtime.repository.engine.connect() as conn:
                directory = await collaboration_candidates(
                    conn, persisted_scope(settings.tenant_id, None), UUID(agent["id"]), ""
                )
                assert not directory["employees"] and not directory["teams"]
                refreshed = await runtime.groups.business.agents.snapshot(
                    settings.tenant_id,
                    UUID(agent["id"]),
                    conn,
                    resource_query="Hello",
                    resource_identity=identity,
                )
                assert "order_lookup" not in refreshed["config"]["tool_names"]
                with pytest.raises(DomainError, match="global_workspace_required"):
                    await runtime.groups.business.agents.snapshot(
                        settings.tenant_id, UUID(agent["id"]), conn
                    )


@pytest.mark.asyncio
async def test_lineage():
    conn = AsyncMock()
    root = uuid4()
    employee = await build_lineage(conn, root, "workspace", None, None)
    assert employee["entry_point"] == "workspace_employee"
    team, task = uuid4(), uuid4()
    for kind in ("team_member", "team_summary"):
        row = await build_lineage(
            conn, uuid4(), "workspace", None, RunOrigin("team", kind, team, task)
        )
        assert row["team_task_id"] == str(task) and row["parent_run_id"] is None
    assistant = await build_lineage(conn, root, "workspace", None, RunOrigin("workspace_assistant"))
    identity = RunIdentity(
        principal_id="p", role="viewer", tenant_id="t", business_id="b", workspace_id="w"
    )
    origin = RunOrigin("workspace_assistant", "delegation", parent_run_id=root)
    result = MagicMock()
    conn.execute.return_value = result
    result.scalar_one_or_none.return_value = {"lineage": assistant, "agent": {"id": "a"}}
    child = await build_lineage(conn, uuid4(), "workspace", identity, origin)
    assert child["root_run_id"] == child["parent_run_id"] == str(root)
    assert child["caller_agent_id"] == "a" and child["depth"] == 1
    for invalid in (None, {"lineage": child}, {"lineage": employee}):
        result.scalar_one_or_none.return_value = invalid
        with pytest.raises(DomainError):
            await build_lineage(conn, uuid4(), "workspace", identity, origin)


@pytest.mark.asyncio
async def test_workspace_get_and_cli_bridge(platform):
    client, runtime, settings = platform
    alice = await invite(client, "pa-alice", "operator")
    _, headers = await activate(client, "pa-alice", alice["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, body = await create_agent(client, publish=False)
    path = f"/api/v1/agents/{agent['id']}"
    body["config"]["resource_mode"] = "global"
    assert (await client.put(path, json={**body, "revision": 1})).status_code == 200
    assert (await client.post(path + "/publish", json={"revision": 2})).status_code == 200
    payload = {
        "description": "Read orders",
        "url": "http://127.0.0.1:8010/orders",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    }
    for name, method in (("write_order", "POST"), ("read_order", "GET")):
        tool = await client.post("/api/v1/tools", json={**payload, "name": name, "method": method})
        assert tool.status_code == 201, tool.text
    async with runtime.repository.engine.begin() as conn:
        await allow_connector(conn, settings, alice["member"]["id"], tool.json()["id"])
    conv = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={
            "external_id": f"playground-{uuid4()}",
            "agent_id": agent["id"],
            "source": "playground",
        },
    )
    assert conv.status_code == 201, conv.text
    submitted = await client.post(
        f"/api/v1/conversations/{conv.json()['id']}/messages",
        headers=headers,
        json={"content": "Read order"},
    )
    assert submitted.status_code in {200, 202}, submitted.text
    row = await claim_next(runtime, settings)
    assert row["authorization_binding"]
    seen = []

    def upstream(request):
        seen.append((request.method, str(request.url)))
        return httpx.Response(200, json={"order": 42})

    registry = runtime.groups.tools.tools
    bindings = RuntimeBindings(
        engine=runtime.repository.engine,
        tools=registry,
        settings=settings,
        policy=ExecutionPolicy(registry),
    )
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as outbound,
        httpx.AsyncClient(trust_env=False) as local,
    ):
        factory = RuntimeFactory(
            None,
            bindings,
            outbound,
            settings,
            asyncio.Semaphore(2),
            ToolEgressPolicy(["127.0.0.1"]),
        )
        tools = factory.tools_for_run(row, AsyncMock())
        assert [s["function"]["name"] for s in tools.schemas] == ["read_order"]
        assert not (await tools.execute("write_order", {}))["ok"]
        assert not (await tools.execute("read_order", {"extra": 1}))["ok"]
        bridge = WorkspaceBridge(tools)
        config = tomllib.loads(await bridge.start())["mcp_servers"]["nexusdesk"]
        url = config["url"]

        async def rpc(method, params):
            res = await local.post(
                url,
                headers=config["http_headers"],
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            )
            assert res.status_code == 200, res.text
            return res.json()

        try:
            assert (await local.post(url, json={})).status_code == 403
            assert "capabilities" in (await rpc("initialize", {}))["result"]
            assert (await rpc("tools/list", {}))["result"]["tools"][0]["name"] == "read_order"
            assert "error" in await rpc("tools/call", {"name": "write_order"})
            answer = await rpc("tools/call", {"name": "read_order"})
            assert not answer["result"]["isError"], answer
            assert "42" in answer["result"]["content"][0]["text"]
            await client.patch(f"/api/v1/tools/{tool.json()['id']}", json={"enabled": False})
            assert not (await tools.execute("read_order", {}))["ok"]
            assert seen == [("GET", "http://127.0.0.1:8010/orders")]
        finally:
            await bridge.close()
        with pytest.raises(httpx.ConnectError):
            await local.post(url, json={})


def test_assistant_permissions():
    from agent_platform.core_platform.authorization.assistant import resource_actions
    from agent_platform.core_platform.platform_services.identity.permissions import (
        WORKSPACE_ACTIONS,
        permissions_for,
    )

    assert {"runtime.run", "tool.invoke"} <= WORKSPACE_ACTIONS
    assert "tool.read" in permissions_for("viewer")
    assert "tool.invoke" not in permissions_for("viewer")
    assert resource_actions({"tool_names": ["external"]}) == {"runtime.run", "tool.invoke"}


@pytest.mark.asyncio
async def test_workspace_assistant_isolation(platform):
    from agent_platform.core_platform.platform_services.platform_settings.managed import (
        change,
        read_group,
    )

    _, runtime, settings = platform
    engine = runtime.repository.engine
    home = persisted_scope(settings.tenant_id, None)
    other = home.model_copy(update={"workspace_id": "second"})

    async def update(scope, version, values):
        return await change(
            engine, settings, "general", "tester", version, "update", values, None, scope=scope
        )

    await update(home, 0, {"assistant": False, "timezone": "UTC"})
    async with engine.connect() as conn:
        view = await read_group(conn, settings, "general", other)
        assert view["values"]["assistant"] is True
        assert view["values"]["timezone"] == "UTC"
    await update(other, 1, {"assistant": False})
    await update(home, 2, {"assistant": True})
    async with engine.connect() as conn:
        view = await read_group(conn, settings, "general", other)
        assert view["values"]["assistant"] is False
        assert "_workspace_assistants" not in view["overrides"]
    await change(engine, settings, "general", "tester", 3, "rollback", {}, 1, scope=other)
    async with engine.connect() as conn:
        for scope in (home, other):
            assert (await read_group(conn, settings, "general", scope))["values"][
                "assistant"
            ] is True
