import pytest
from test_execution_migration import migration_database as _migration_database
from test_platform_postgres import platform as _platform

from agent_platform.core_platform.authorization.resources import resolve_query_resource
from agent_platform.core_platform.platform_services.persistence.store import DomainError

migration_database = _migration_database
platform = _platform


@pytest.mark.parametrize(
    ("key", "version", "reason"),
    [
        ("tool:customer.ticket.lookup", "v2", "RESOURCE_VERSION_MISMATCH"),
        ("tool:customer.ticket%2elookup", "v1", "RESOURCE_KEY_INVALID"),
        ("tool:customer.ticket.*", "v1", "RESOURCE_KEY_INVALID"),
        ("tool:customer.ticket.lookup\n", "v1", "RESOURCE_KEY_INVALID"),
        ("tool:knowledge.list", "v1", "RESOURCE_UNAVAILABLE"),
    ],
)
def test_exact_query_resource_rejects_invalid_candidates(key, version, reason):
    with pytest.raises(DomainError) as exc:
        resolve_query_resource(key, version)
    assert exc.value.code == reason


def test_reviewed_ticket_resource_resolves():
    assert resolve_query_resource("tool:customer.ticket.lookup", "v1").permission == "ticket.read"


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_scoped_grant_lifecycle(migration_database):
    from asyncio import to_thread
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    from sqlalchemy import text
    from test_authorization_phase_0 import _engine, _identity, _row
    from test_ticket_migrations import migrate

    from agent_platform.core_platform.authorization.bindings import restore_binding
    from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
    from agent_platform.core_platform.platform_services.identity.access import Principal
    from agent_platform.extension_contracts import BusinessScope

    await to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        user, admin = uuid4(), uuid4()
        scope = BusinessScope(
            tenant_id="phase-one", business_id="customer-service", workspace_id="default"
        )
        async with engine.begin() as connection:
            for uid, role in ((user, "viewer"), (admin, "admin")):
                await connection.execute(
                    text(
                        "INSERT INTO enterprise_users(id,tenant_id,name,role) VALUES(:u,:t,:r,:r)"
                    ),
                    {"u": uid, "t": scope.tenant_id, "r": role},
                )
        actor = Principal(
            scope.tenant_id, "admin", "admin", user_id=str(admin), auth_source="local"
        )
        viewer = Principal(
            scope.tenant_id, "viewer", "viewer", user_id=str(user), auth_source="local"
        )
        repo = GrantRepository(engine)
        now = datetime.now(UTC)
        grant = GrantInput(
            subject_type="ROLE",
            subject_id="viewer",
            resource_id="tool:customer.ticket.lookup",
            resource_version="v1",
            effect="ALLOW",
            effective_at=now - timedelta(days=1),
            reason="TEST",
        )
        for caller in (None, viewer):
            with pytest.raises(DomainError) as exc:
                await repo.create(scope, caller, grant)
            assert exc.value.code == "ADMIN_REQUIRED"
        expired = await repo.create(
            scope, actor, grant.model_copy(update={"expires_at": now - timedelta(hours=1)})
        )
        allow = await repo.create(scope, actor, grant)
        assert expired != allow
        assert await repo.create(scope, actor, grant) == allow
        binding = restore_binding(
            _row(_identity(str(user), role="viewer", tenant_id=scope.tenant_id))
        )
        result = await repo.evaluate(binding, grant.resource_id, "v1")
        assert result.allowed and result.matched_grant_ids == (allow,)
        assert not (
            await repo.evaluate(
                binding.model_copy(update={"workspace_id": "other"}), grant.resource_id, "v1"
            )
        ).allowed
        deny = await repo.create(
            scope,
            actor,
            grant.model_copy(
                update={
                    "subject_type": "USER",
                    "subject_id": str(user),
                    "effect": "DENY",
                }
            ),
        )
        result = await repo.evaluate(binding, grant.resource_id, "v1")
        assert not result.allowed and set(result.matched_grant_ids) == {allow, deny}
        await repo.revoke(scope, actor, deny)
        current = await repo.evaluate(binding, grant.resource_id, "v1")
        assert current.allowed and current.revision > result.revision
        async with engine.connect() as connection:
            assert (
                await connection.scalar(
                    text("SELECT status FROM resource_grants WHERE id=:id"), {"id": expired}
                )
                == "EXPIRED"
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM audit_records WHERE action LIKE 'authorization.grant.%'"
                    )
                )
                == 7
            )
        result = await to_thread(
            migrate, migration_database, "0083_authorization_bindings", "downgrade", success=False
        )
        assert "grants/revisions must be retained" in result.stderr
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_authenticated_seed_and_live_shadow(platform):
    from datetime import UTC, datetime, timedelta
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from sqlalchemy import text
    from test_access_control import activate, invite
    from test_authorization_phase_0 import _identity, _query_tools, _row

    client, services, settings = platform
    admin_name = "phase-one-admin"
    member = await invite(client, admin_name, "admin")
    _, admin_headers = await activate(client, admin_name, member["temporary_password"])
    member = await invite(client, "phase-one-viewer", "viewer")
    _, viewer_headers = await activate(client, "phase-one-viewer", member["temporary_password"])
    url = "/api/v1/authorization/grants/seed"
    for headers in ({"Authorization": ""}, viewer_headers):
        response = await client.post(url, headers=headers)
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "ADMIN_REQUIRED"

    engine = services.repository.engine
    row = _row(_identity(member["member"]["id"], role="viewer", tenant_id=settings.tenant_id))
    handler = AsyncMock(return_value={"status": "open"})
    tools = _query_tools(engine, row, "shadow", handler)

    async def compare(expected):
        response = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
        assert response["ok"], response
        async with engine.connect() as connection:
            record = await connection.scalar(
                text(
                    "SELECT decision FROM authorization_decision_records WHERE correlation_id=:id"
                ),
                {"id": response["call_id"]},
            )
        assert record["grant_evaluation"] == expected
        assert record["decision"] == "allow"
        assert {
            "principal_id",
            "tenant_id",
            "business_id",
            "workspace_id",
            "resource",
            "action",
            "decision",
            "reason_code",
            "matched_grant_ids",
            "policy_version",
            "correlation_id",
            "mode",
            "grant_evaluation",
            "authorization_revision",
        } <= record.keys()
        assert not {"token", "password", "prompt", "arguments"} & record.keys()
        return record

    before = await compare("EXPLAINABLE_EXTRA_DENY")
    response = await client.post(url, headers=admin_headers)
    assert response.status_code == 201, response.text
    ids = response.json()
    assert len(ids["ids"]) == 2
    repeat = await client.post(url, headers=admin_headers)
    assert repeat.json() == ids
    seeded = await compare("MATCH")
    assert seeded["authorization_revision"] > before["authorization_revision"]
    viewer_grant = seeded["matched_grant_ids"][0]
    resource_url = "/api/v1/authorization/grants/ticket-query"
    disabled = await client.put(resource_url, headers=admin_headers, json={"enabled": False})
    assert disabled.status_code == 204, disabled.text
    assert (await compare("EXPLAINABLE_EXTRA_DENY"))["candidate_reason"] == "RESOURCE_UNAVAILABLE"
    enabled = await client.put(resource_url, headers=admin_headers, json={"enabled": True})
    assert enabled.status_code == 204, enabled.text

    # Exercise the enforce branch internally while the server readiness gate rejects it.
    tools.authorization_ledger.mode = "enforce"
    allowed = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
    assert allowed["ok"], allowed
    tools.bindings.settings.authorization_context_ttl_seconds = 5
    row["authorization_binding"]["authorized_at"] = (
        datetime.now(UTC) - timedelta(seconds=6)
    ).isoformat()
    expired = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
    assert expired["error"] == "AUTHORIZATION_CONTEXT_EXPIRED"
    tools.bindings.settings.authorization_context_ttl_seconds = None
    for scope_key in ("tenant_id", "business_id", "workspace_id"):
        crossed = _row(
            _identity(
                member["member"]["id"],
                role="viewer",
                **{"tenant_id": settings.tenant_id, scope_key: "phase-one-other"},
            )
        )
        forbidden_handler = AsyncMock(side_effect=AssertionError("cross-scope handler reached"))
        scoped = _query_tools(engine, crossed, "off", forbidden_handler)
        scoped.authorization_ledger.mode = "enforce"
        response = await scoped.execute("ticket_lookup", {"ticket_id": str(uuid4())})
        assert response["error"] == ("IAM_DENY" if scope_key == "tenant_id" else "GRANT_DENY")
        forbidden_handler.assert_not_called()
        async with engine.connect() as connection:
            decision = await connection.scalar(
                text(
                    "SELECT decision FROM authorization_decision_records WHERE correlation_id=:id"
                ),
                {"id": response["call_id"]},
            )
        assert decision[scope_key] == "phase-one-other"
        assert decision["decision"] == "deny"
        assert decision["matched_grant_ids"] == []
        assert not {"arguments", "prompt", "token"} & decision.keys()
    async with engine.begin() as connection:
        await connection.execute(
            text("UPDATE enterprise_users SET role='operator' WHERE id=:id"),
            {"id": member["member"]["id"]},
        )
    tools.authorization_ledger.mode = "shadow"
    changed = await compare("MATCH")
    assert changed["authorization_revision"] > seeded["authorization_revision"]
    async with engine.begin() as connection:
        await connection.execute(
            text("UPDATE enterprise_users SET role='viewer' WHERE id=:id"),
            {"id": member["member"]["id"]},
        )

    forbidden = await client.delete(
        f"/api/v1/authorization/grants/{viewer_grant}", headers=viewer_headers
    )
    assert forbidden.status_code == 403
    response = await client.delete(
        f"/api/v1/authorization/grants/{viewer_grant}", headers=admin_headers
    )
    assert response.status_code == 204, response.text
    revoked = await compare("EXPLAINABLE_EXTRA_DENY")
    assert revoked["authorization_revision"] > seeded["authorization_revision"]
    tools.authorization_ledger.mode = "enforce"
    denied = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
    assert denied["error"] == "GRANT_DENY"
    tools.authorization_ledger.mode = "off"
    rollback = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
    assert rollback["ok"], rollback
    async with engine.connect() as connection:
        retained = await connection.scalar(
            text("SELECT status FROM resource_grants WHERE id=:id"),
            {"id": viewer_grant},
        )
        assert retained == "REVOKED"
        assert (
            await connection.scalar(
                text(
                    "SELECT count(*) FROM audit_records WHERE tenant_id=:tenant AND action='authorization.grant.revoke'"
                ),
                {"tenant": settings.tenant_id},
            )
            == 2
        )
    assert handler.await_count == 7
    async with engine.connect() as connection:
        rows = (
            (
                await connection.execute(
                    text("""SELECT actor,tenant_id,action,resource,details,created_at
            FROM audit_records WHERE tenant_id=:tenant AND action LIKE 'authorization.grant.%'"""),
                    {"tenant": settings.tenant_id},
                )
            )
            .mappings()
            .all()
        )
    for audit in rows:
        assert audit["actor"] and audit["resource"] and audit["tenant_id"] == settings.tenant_id
        assert audit["created_at"] is not None
        assert {
            "subject_type",
            "subject_id",
            "resource_version",
            "grant_action",
            "effect",
            "reason",
            "outcome",
        } <= audit["details"].keys()
        assert not {"token", "password", "prompt", "arguments"} & audit["details"].keys()
    assert {"accepted", "ADMIN_REQUIRED"} <= {audit["details"]["outcome"] for audit in rows}


def test_packaged_seed_matches_approved_manifest():
    from pathlib import Path

    import yaml

    from agent_platform.core_platform.authorization.resources import QUERY_RESOURCES

    root = Path(__file__).resolve().parents[2]
    approved = root / "docs/requirement/authorization/phase-1-query-tool-grants/allowlist.yaml"
    packaged = root / (
        "backend/src/agent_platform/applications/customer_service/authorization_allowlist.yaml"
    )
    reviewed = yaml.safe_load(packaged.read_text(encoding="utf-8"))
    seeded = [item for item in reviewed["resources"] if item["review_status"] == "approved"]
    assert seeded == yaml.safe_load(approved.read_text(encoding="utf-8"))["resources"]
    assert {item["key"] for item in reviewed["resources"]} == {
        resource.resource_id for resource in QUERY_RESOURCES.values()
    }
    for item in reviewed["resources"]:
        resource = QUERY_RESOURCES[item["capability"], item["invocation_name"]]
        assert (resource.resource_id, resource.version, resource.permission) == (
            item["key"],
            item["tool_version"],
            item["required_iam_permission"],
        )
        if resource.enforce_only:
            assert item["review_status"] == "scoped_pilot" and item["roles"] == []


@pytest.mark.parametrize(
    ("baseline", "candidate", "scope", "boundaries", "expected"),
    [
        (True, True, True, True, "MATCH"),
        (True, False, True, True, "EXPLAINABLE_EXTRA_DENY"),
        (False, True, True, True, "UNEXPLAINED_NEW_ALLOW"),
        (True, True, False, True, "PRINCIPAL_SCOPE_MIXUP"),
        (True, True, True, False, "BYPASS"),
    ],
)
def test_shadow_comparison_taxonomy(baseline, candidate, scope, boundaries, expected):
    from agent_platform.core_platform.authorization.shadow import classify_candidate

    assert (
        classify_candidate(
            baseline_allowed=baseline,
            candidate_allowed=candidate,
            scope_matches=scope,
            passed_boundaries=boundaries,
        )
        == expected
    )


@pytest.mark.parametrize("duplicate", [False, True])
def test_resource_mapping_rejects_disabled_or_ambiguous(monkeypatch, duplicate):
    from agent_platform.core_platform.authorization import resources

    key = "tool:customer.ticket.lookup"
    entries = {
        ("customer-service", "ticket_lookup"): resources.QueryResource(
            key, "ticket.read", enabled=duplicate
        )
    }
    if duplicate:
        entries[("other", "another_lookup")] = resources.QueryResource(key, "ticket.read")
    monkeypatch.setattr(resources, "QUERY_RESOURCES", entries)
    with pytest.raises(DomainError) as exc:
        resolve_query_resource(key, "v1")
    assert exc.value.code == ("RESOURCE_KEY_AMBIGUOUS" if duplicate else "RESOURCE_UNAVAILABLE")


@pytest.mark.postgres
def test_phase_one_clean_downgrade_and_reupgrade(migration_database):
    from test_ticket_migrations import migrate, query

    migrate(migration_database, "head")
    migrate(migration_database, "0083_authorization_bindings", "downgrade")
    row = query(
        migration_database,
        "SELECT to_regclass('resource_grants'), to_regclass('authorization_decision_records')",
    )[0]
    assert row[0] is None and row[1] is not None
    migrate(migration_database, "head")
    assert query(migration_database, "SELECT count(*) FROM resource_grants")[0][0] == 0


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_deployed_readiness_and_rollback(platform):
    from dataclasses import replace
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from test_access_control import activate, invite
    from test_authorization_phase_0 import _identity, _query_tools, _row

    from agent_platform.applications.customer_service.main import create_app
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    client, _, settings = platform
    viewer = await invite(client, "cutover-viewer", "viewer")
    member = await invite(client, "cutover-admin", "admin")
    _, headers = await activate(client, "cutover-admin", member["temporary_password"])
    url = "/api/v1/authorization/grants"
    reference = uuid4()
    config = {
        **settings.model_dump(),
        "authorization_mode": "enforce",
        "authorization_readiness_id": reference,
        "embedded_channel_worker": False,
    }
    enforce_settings = Settings.model_validate(config)
    app = create_app(enforce_settings)
    with pytest.raises(RuntimeError, match="ENFORCE_NOT_READY"):
        async with app.router.lifespan_context(app):
            pytest.fail("unprepared service started in enforce")
    settings.authorization_mode = "shadow"
    settings.authorization_readiness_id = reference
    assert (await client.put(f"{url}/readiness", headers=headers)).status_code == 409
    assert (await client.post(f"{url}/seed", headers=headers)).status_code == 201
    assert (await client.put(f"{url}/readiness")).status_code == 403
    prepared = await client.put(f"{url}/readiness", headers=headers)
    assert prepared.status_code == 204, prepared.text
    async with app.router.lifespan_context(app):
        assert app.state.runtime.repository.authorization_ledger.mode == "enforce"
        engine = app.state.runtime.repository.engine
        row = _row(_identity(viewer["member"]["id"], role="viewer", tenant_id=settings.tenant_id))
        handler = AsyncMock(return_value={"status": "open"})
        tools = _query_tools(engine, row, "off", handler)
        tools.bindings = replace(tools.bindings, settings=enforce_settings)
        tools.authorization_ledger = app.state.runtime.repository.authorization_ledger
        assert (await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())}))["ok"]
        assert (await client.delete(f"{url}/readiness", headers=headers)).status_code == 204
        denied = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
        assert denied["error"] == "ENFORCE_NOT_READY"
        handler.assert_awaited_once()
    with pytest.raises(RuntimeError, match="ENFORCE_NOT_READY"):
        async with app.router.lifespan_context(app):
            pytest.fail("cleared readiness allowed enforce startup")
    off = create_app(Settings.model_validate({**config, "authorization_mode": "off"}))
    async with off.router.lifespan_context(off):
        assert off.state.runtime.repository.authorization_ledger.mode == "off"


@pytest.mark.asyncio
async def test_cli_routes_through_authenticated_api(monkeypatch):
    import argparse
    from uuid import uuid4

    import httpx

    from agent_platform.applications import authorization_cli

    sent = []
    grant = uuid4()

    def handler(request):
        sent.append((request.method, request.url.path, request.headers["Authorization"]))
        if request.method == "POST":
            return httpx.Response(201, json={"ids": [str(grant)]})
        return httpx.Response(204)

    original = httpx.AsyncClient
    monkeypatch.setattr(
        authorization_cli.httpx,
        "AsyncClient",
        lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(handler)),
    )
    for command in ("seed", "revoke"):
        assert (
            await authorization_cli._run(
                argparse.Namespace(base_url="https://example.test", command=command, id=grant),
                "fixture-token",
            )
            == 0
        )
    assert sent == [
        ("POST", "/api/v1/authorization/grants/seed", "Bearer fixture-token"),
        ("DELETE", f"/api/v1/authorization/grants/{grant}", "Bearer fixture-token"),
    ]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_shadow_faults_are_ledgered_and_enforce_blocks(platform, monkeypatch):
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from sqlalchemy import text
    from test_authorization_phase_0 import _identity, _query_tools, _row

    from agent_platform.core_platform.authorization.repository import GrantDecision, GrantRepository

    _, services, settings = platform
    engine = services.repository.engine
    user = str(uuid4())
    row = _row(_identity(user, tenant_id=settings.tenant_id))
    scope = (user, settings.tenant_id, "customer-service", "default")
    handler = AsyncMock(return_value={"status": "open"})
    calls = AsyncMock(return_value=GrantDecision("operator", 1, (), True, (*scope[:3], "other")))
    monkeypatch.setattr(GrantRepository, "evaluate", calls)

    async def invoke(tools):
        result = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
        async with engine.connect() as connection:
            record = await connection.scalar(
                text(
                    "SELECT decision FROM authorization_decision_records WHERE correlation_id=:id"
                ),
                {"id": result["call_id"]},
            )
        return result, record

    tools = _query_tools(engine, row, "shadow", handler)
    result, record = await invoke(tools)
    assert result["ok"] and record["grant_evaluation"] == "PRINCIPAL_SCOPE_MIXUP"
    tools.authorization_ledger.mode = "enforce"
    result, record = await invoke(tools)
    assert result["error"] == record["grant_evaluation"] == "PRINCIPAL_SCOPE_MIXUP"
    assert handler.await_count == 1

    calls.return_value = GrantDecision("operator", 1, (), True, scope)
    monkeypatch.setattr(
        "agent_platform.core_platform.platform_services.integrations.business_tools.platform_tools.candidate_allows",
        lambda **_: True,
    )
    denied = _query_tools(engine, row, "shadow", handler)
    denied.bindings.policy.evaluate_tool = AsyncMock(side_effect=TimeoutError())
    result, record = await invoke(denied)
    assert result["error"] == "POLICY_DENY" and record["grant_evaluation"] == "BYPASS"
    assert handler.await_count == 1


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_dispatch_matrix_preserves_query_only_boundary(platform, monkeypatch):
    from unittest.mock import AsyncMock
    from uuid import uuid4

    from sqlalchemy import text
    from test_authorization_phase_0 import _identity, _query_tools, _row

    from agent_platform.business_capabilities.customer_service.tools import (
        CustomerServiceToolContribution,
    )
    from agent_platform.core_platform.authorization.repository import GrantDecision, GrantRepository
    from agent_platform.core_platform.platform_services.integrations.business_tools.registry import (
        BuiltinToolHandler,
    )
    from agent_platform.core_platform.tool_gateway.service import HttpTool
    from agent_platform.extension_contracts import ToolDefinition

    original_handlers = CustomerServiceToolContribution.handlers
    approval = AsyncMock(side_effect=AssertionError("approval handler reached"))

    def with_approval(self, row, emit):
        return (
            *original_handlers(self, row, emit),
            BuiltinToolHandler(
                ToolDefinition(
                    name="approve_ticket",
                    description="Synthetic approval",
                    parameters={"type": "object"},
                    capability="customer-service",
                    risk="irreversible",
                ),
                approval,
            ),
        )

    monkeypatch.setattr(CustomerServiceToolContribution, "handlers", with_approval)
    _, services, settings = platform
    engine = services.repository.engine
    user = str(uuid4())
    row = _row(_identity(user, tenant_id=settings.tenant_id))
    scope = (user, settings.tenant_id, "customer-service", "default")
    grants = AsyncMock(return_value=GrantDecision("operator", 1, (), True, scope))
    monkeypatch.setattr(GrantRepository, "evaluate", grants)
    handler = AsyncMock(return_value={"status": "open"})
    write = HttpTool(
        name="test_write",
        description="Synthetic write",
        url="https://example.test/write",
        method="POST",
        effect="write",
        parameters={"type": "object", "additionalProperties": False},
    )

    async def check(tools, mode, error=None, name="ticket_lookup"):
        tools.authorization_ledger.mode = mode
        before = handler.await_count
        result = await tools.execute(name, {"ticket_id": str(uuid4())})
        assert result.get("error") == error
        assert handler.await_count == before + (error is None)
        async with engine.connect() as connection:
            record = await connection.scalar(
                text(
                    "SELECT decision FROM authorization_decision_records WHERE correlation_id=:id"
                ),
                {"id": result["call_id"]},
            )
        assert record["reason_code"] == (error or "AUTHORIZED")
        assert record["decision"] == ("deny" if error else "allow")

    for mode in ("off", "shadow", "enforce"):
        grants.return_value = GrantDecision("operator", 1, (), True, scope)
        normal = _query_tools(engine, row, "off", handler, spec=(write,))
        await check(normal, mode)
        for name in ("propose_ticket", "test_write", "approve_ticket"):
            await check(normal, mode, "RESOURCE_NOT_QUERY_ONLY", name)
        await check(
            _query_tools(engine, row, "off", handler, allowed=[]),
            mode,
            "PROFILE_DENY" if mode == "enforce" else "POLICY_DENY",
        )
        broken_policy = _query_tools(engine, row, "off", handler)
        broken_policy.bindings.policy.evaluate_tool = AsyncMock(side_effect=TimeoutError())
        await check(broken_policy, mode, "POLICY_DENY")
        broken_ledger = _query_tools(engine, row, "off", handler)
        broken_ledger.authorization_ledger.mode = mode
        broken_ledger.authorization_ledger.record = AsyncMock(
            side_effect=DomainError("LEDGER_WRITE_FAILED", 503)
        )
        before = handler.await_count
        assert (await broken_ledger.execute("ticket_lookup", {"ticket_id": str(uuid4())}))[
            "error"
        ] == "LEDGER_WRITE_FAILED"
        assert handler.await_count == before
        wrong_owner = {**row, "conversation_authorization_owner_id": str(uuid4())}
        await check(_query_tools(engine, wrong_owner, "off", handler), mode, "RUN_SCOPE_CONFLICT")
        with monkeypatch.context() as patch:
            patch.setattr(
                "agent_platform.core_platform.platform_services.integrations.business_tools.platform_tools.permissions_for",
                lambda _: frozenset(),
            )
            await check(normal, mode, "MISSING_PERMISSION")
        grants.return_value = GrantDecision("operator", 1, (), False, scope)
        await check(normal, mode, "GRANT_DENY" if mode == "enforce" else None)

    approval.assert_not_called()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_open_and_concurrent_first_messages_capture_independent_baselines(platform):
    import asyncio
    from uuid import uuid4

    from sqlalchemy import text
    from test_access_control import activate, invite
    from test_platform_postgres import create_agent

    client, services, settings = platform
    agent, body = await create_agent(client)
    owner = await invite(client, "snapshot-owner", "operator")
    _, headers = await activate(client, "snapshot-owner", owner["temporary_password"])
    engine = services.repository.engine

    async def open_conversation():
        response = await client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"external_id": str(uuid4()), "agent_id": agent["id"], "source": "playground"},
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    ids = await asyncio.gather(open_conversation(), open_conversation())
    async with engine.connect() as connection:
        assert (
            await connection.scalar(
                text("SELECT count(*) FROM runtime_runs WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )
            == 0
        )
        previous = await connection.scalar(
            text("SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:tenant"),
            {"tenant": settings.tenant_id},
        )
    update = await client.put(
        f"/api/v1/agents/{agent['id']}",
        json={**body, "revision": 1, "description": "Synthetic revision"},
    )
    assert update.status_code == 200, update.text
    published = await client.post(f"/api/v1/agents/{agent['id']}/publish", json={"revision": 2})
    assert published.status_code == 200, published.text

    async def send(cid):
        response = await client.post(
            f"/api/v1/conversations/{cid}/messages",
            headers=headers,
            json={"content": "hello"},
        )
        assert response.status_code == 202, response.text

    await asyncio.gather(*(send(cid) for cid in ids))
    async with engine.connect() as connection:
        bindings = (
            await connection.scalars(
                text("SELECT authorization_binding FROM runtime_runs WHERE tenant_id=:tenant"),
                {"tenant": settings.tenant_id},
            )
        ).all()
    assert len(bindings) == 2
    assert {b["conversation_id"] for b in bindings} == set(ids)
    assert len({b["run_id"] for b in bindings}) == 2
    assert all(b["authorized_at"] and b["authorization_revision"] > previous for b in bindings)
