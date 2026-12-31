import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from test_access_control import activate, invite
from test_execution_migration import migration_database as _migration_database
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform
from test_ticket_migrations import migrate, query

from agent_platform.applications.platform_runtime.runtime_hooks import (
    BusinessRuntimePersistenceHooks,
)
from agent_platform.business_capabilities.customer_service.service import TicketProposal
from agent_platform.business_capabilities.customer_service.service_apps.connections import (
    ApplicationConnectionService,
)
from agent_platform.business_capabilities.customer_service.tools import (
    CustomerServiceToolContribution,
)
from agent_platform.business_capabilities.skill_library.models import SkillDefinition
from agent_platform.business_capabilities.skill_library.testing import SkillTestExecutor
from agent_platform.core_platform.agent_runtime.admission import RuntimeAdmission
from agent_platform.core_platform.agent_runtime.engine import RuntimeFault
from agent_platform.core_platform.agent_runtime.repository import RunRepository
from agent_platform.core_platform.agent_runtime.schemas import RunRequest, RunView
from agent_platform.core_platform.agent_runtime.worker import RuntimeWorker
from agent_platform.core_platform.authorization.bindings import (
    RunBinding,
    RunIdentity,
    assistant_version,
    check_owner,
    identity_for,
    restore_binding,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.permissions import ROLE_PERMISSIONS
from agent_platform.core_platform.platform_services.integrations.business_tools.platform_tools import (
    PlatformTools,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy
from agent_platform.core_platform.tool_gateway.service import HttpTool, ToolGateway
from agent_platform.extension_contracts import BusinessScope, RuntimeBindings

migration_database = _migration_database
platform = _platform


@pytest.mark.asyncio
async def test_direct_gateway_disabled():
    def upstream(_):
        pytest.fail("unbound execution reached upstream")

    spec = HttpTool(
        name="test_query",
        description="Synthetic query",
        url="https://example.test/query",
        parameters={"type": "object", "additionalProperties": False},
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(upstream)) as client:
        result = await ToolGateway(client, [spec]).execute(spec.name, {})
    assert result == {"ok": False, "error": "ENTRYPOINT_UNGATED"}


def _identity(user="user-one", role="operator", **scope):
    return RunIdentity(
        principal_id=user,
        role=role,
        tenant_id=scope.get("tenant_id", "authorization-test"),
        business_id=scope.get("business_id", "customer-service"),
        workspace_id=scope.get("workspace_id", "default"),
    )


def _snapshot():
    return {"fingerprint": "phase-zero", "agent": {"id": str(uuid4()), "version": 1, "tools": []}}


def _scope(identity):
    return BusinessScope(
        tenant_id=identity.tenant_id,
        business_id=identity.business_id,
        workspace_id=identity.workspace_id,
    )


def _row(identity):
    config = _snapshot()
    binding = RunBinding(
        **identity.model_dump(),
        conversation_id=uuid4(),
        run_id=uuid4(),
        assistant_version=assistant_version(config),
    )
    return {
        **_scope(identity).model_dump(),
        "id": binding.run_id,
        "conversation_id": binding.conversation_id,
        "authorization_owner_id": binding.principal_id,
        "conversation_authorization_owner_id": binding.principal_id,
        "authorization_binding": binding.model_dump(mode="json"),
        "config": config,
    }


def test_binding_validates_authenticated_identity_and_owner():
    scope = _scope(_identity())
    principal = Principal(scope.tenant_id, "operator", "enterprise:one", "one", "local")
    bound = identity_for(principal, scope)
    assert bound.principal_id == "one"
    check_owner(bound, "one")
    with pytest.raises(DomainError, match="IDENTITY_MISMATCH"):
        identity_for(principal, scope.model_copy(update={"tenant_id": "other"}))
    with pytest.raises(DomainError, match="CONVERSATION_OWNER_MISMATCH"):
        check_owner(bound, "two")
    with pytest.raises(DomainError, match="OWNER_UNRESOLVED"):
        check_owner(bound, None)


@pytest.mark.parametrize("key", ["tenant_id", "business_id", "workspace_id", "principal_id"])
def test_binding_restores_complete_shape_and_denies_incomplete_or_conflicting(key):
    row = _row(_identity())
    binding = restore_binding(row)
    assert binding.model_dump(mode="json") == row["authorization_binding"]
    row["authorization_binding"][key] = "different"
    with pytest.raises(DomainError, match="RUN_SCOPE_CONFLICT"):
        restore_binding(row)
    row["authorization_binding"].pop(key)
    with pytest.raises(DomainError, match="RUN_SCOPE_MISSING"):
        restore_binding(row)


async def _submit(repository, identity, config, external_id="conversation"):
    return await repository.submit(
        identity.tenant_id,
        RunRequest(conversation_id=external_id, message="synthetic message"),
        config,
        10,
        10,
        120,
        scope=_scope(identity),
        identity=identity,
    )


def _engine(url, **options):
    return create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://", 1), **options)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_postgres_admission_worker_restart_and_retry(migration_database):
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database, pool_size=1, max_overflow=0, pool_timeout=2)
    try:
        hooks = BusinessRuntimePersistenceHooks()
        owner = await _authorized_identity(engine)
        config = {"fingerprint": "phase-zero"}
        repo = RunRepository(engine, hooks)
        row = await _submit(repo, owner, config)
        agents = SimpleNamespace(snapshot=AsyncMock())
        admission = RuntimeAdmission(engine, repo, agents, Settings(), config)
        with pytest.raises(DomainError, match="CONVERSATION_OWNER_MISMATCH"):
            await admission.submit(
                owner.tenant_id,
                RunRequest(conversation_id="conversation", message="ignored"),
                _scope(owner),
                principal=Principal(
                    owner.tenant_id, "operator", "enterprise:another", "another", "local"
                ),
            )
        agents.snapshot.assert_not_called()
        for identity, code in (
            (_identity("user-two"), "CONVERSATION_OWNER_MISMATCH"),
            (_identity(tenant_id="other"), "IDENTITY_MISMATCH"),
        ):
            with pytest.raises(DomainError, match=code):
                await repo.submit(
                    owner.tenant_id,
                    RunRequest(conversation_id="conversation", message="ignored"),
                    config,
                    10,
                    10,
                    120,
                    scope=_scope(owner),
                    identity=identity,
                )

        async with engine.begin() as connection:
            await connection.execute(
                text("""
                INSERT INTO runtime_conversations (id, tenant_id, external_id)
                VALUES (gen_random_uuid(), :tenant, 'old-conversation')
            """),
                {"tenant": owner.tenant_id},
            )
        with pytest.raises(DomainError, match="OWNER_UNRESOLVED"):
            await _submit(repo, owner, config, "old-conversation")

        # A newly constructed worker and repository claim the persisted attempt.
        runtime = SimpleNamespace(
            run=AsyncMock(side_effect=RuntimeFault("synthetic_pre_launch_failure"))
        )
        settings = Settings()
        restarted = RunRepository(engine, hooks)
        first_worker = RuntimeWorker(restarted, runtime, settings, "phase-zero")
        claimed = await restarted.claim(first_worker.owner, 30, owner.tenant_id)
        assert restore_binding(claimed).model_dump(mode="json") == row["authorization_binding"]
        await first_worker._execute(claimed)
        runtime.run.assert_awaited_once()

        retry = await restarted.prepare_retry(row["id"], owner.tenant_id)
        assert retry["authorization_binding"] == {
            **row["authorization_binding"],
            "run_id": str(retry["id"]),
        }
        async with engine.begin() as connection:
            await connection.execute(
                text("""
                UPDATE runtime_runs SET authorization_binding = authorization_binding - 'workspace_id'
                WHERE id = :run
            """),
                {"run": retry["id"]},
            )
        hooks.on_finished = AsyncMock(wraps=hooks.on_finished)
        second_worker = RuntimeWorker(restarted, runtime, settings, "phase-zero")
        claimed_retry = await restarted.claim(second_worker.owner, 30, owner.tenant_id)
        await second_worker._execute(claimed_retry)
        runtime.run.assert_awaited_once()
        hooks.on_finished.assert_not_called()
        assert (await restarted.get(retry["id"], owner.tenant_id))[
            "error_code"
        ] == "RUN_SCOPE_MISSING"
        async with engine.connect() as connection:
            records = (
                await connection.scalars(
                    text("""
                SELECT decision FROM authorization_decision_records ORDER BY id
            """)
                )
            ).all()
            old_owner = await connection.scalar(
                text("""
                SELECT authorization_owner_id FROM runtime_conversations
                WHERE external_id = 'old-conversation'
            """)
            )
        assert old_owner is None
        assert [r["reason_code"] for r in records] == [
            "CONVERSATION_OWNER_MISMATCH",
            "CONVERSATION_OWNER_MISMATCH",
            "IDENTITY_MISMATCH",
            "OWNER_UNRESOLVED",
            "RUN_SCOPE_MISSING",
        ]
        assert "authorization_binding" not in RunView.model_validate(row).model_dump()
    finally:
        await engine.dispose()


async def _seed_workspace(
    connection, tenant_id, business_id="customer-service", workspace_id="default"
):
    params = {"tenant": tenant_id, "business": business_id, "workspace": workspace_id}
    await connection.execute(
        text("""INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix)
                VALUES (:tenant,:business,'Fixture','/') ON CONFLICT DO NOTHING"""),
        params,
    )
    await connection.execute(
        text("""INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
                VALUES (:tenant,:business,:workspace,'Fixture') ON CONFLICT DO NOTHING"""),
        params,
    )


async def _authorized_identity(engine, role="operator", **scope):
    from agent_platform.applications.customer_service.grant_routes import reviewed_grant_inputs
    from agent_platform.core_platform.authorization.repository import GrantRepository

    identity = _identity(str(uuid4()), role, **scope)
    async with engine.begin() as connection:
        await _seed_workspace(connection, **_scope(identity).model_dump())
        await connection.execute(
            text("""INSERT INTO enterprise_users(id, tenant_id, name)
                    VALUES (:id, :tenant, :id_text)"""),
            {
                "id": UUID(identity.principal_id),
                "tenant": identity.tenant_id,
                "id_text": identity.principal_id,
            },
        )
        await connection.execute(
            text("SELECT assign_builtin_role(:id,:role,:business_id,:workspace_id)"),
            {"id": UUID(identity.principal_id), "role": role, **_scope(identity).model_dump()},
        )
    grant = reviewed_grant_inputs()[0].model_copy(update={"subject_id": role})
    await GrantRepository(engine).provision_reviewed(_scope(identity), (grant,))
    return identity


def _query_tools(engine, row, mode, lookup, spec=(), allowed=None):
    policy = ExecutionPolicy(SimpleNamespace(enabled=AsyncMock(return_value=True)))
    gateway = ToolGateway(None, spec)
    contribution = CustomerServiceToolContribution(
        SimpleNamespace(
            lookup=lookup, propose=AsyncMock(side_effect=AssertionError("proposal ran"))
        )
    )
    return PlatformTools(
        gateway,
        RuntimeBindings(
            engine=engine,
            settings=Settings(),
            policy=policy,
            tool_contributions=(contribution,),
        ),
        row,
        allowed if allowed is not None else ["ticket_lookup", "propose_ticket"],
        (),
        AsyncMock(),
    )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_query_policy_and_prehandler_ledger(migration_database):
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        ticket_id = uuid4()
        args = {"ticket_id": str(ticket_id)}
        all_roles = ("viewer", "operator", "admin")
        for role in all_roles:
            row = _row(await _authorized_identity(engine, role))

            async def lookup(tenant, cid, tid, scope, expected=row):
                assert (tenant, cid, tid) == (
                    expected["tenant_id"],
                    expected["conversation_id"],
                    ticket_id,
                )
                assert scope.workspace_id == expected["workspace_id"]
                async with engine.connect() as connection:
                    recorded = await connection.scalar(
                        text("""
                        SELECT decision FROM authorization_decision_records ORDER BY id DESC LIMIT 1
                    """)
                    )
                assert recorded["reason_code"] == "AUTHORIZED"
                return {"status": "open"}

            handler = AsyncMock(side_effect=lookup)
            write = HttpTool(
                name="test_write",
                description="Synthetic write",
                url="https://example.test/write",
                method="POST",
                effect="write",
                parameters={"type": "object", "additionalProperties": False},
            )
            read = write.model_copy(update={"name": "test_read", "method": "GET", "effect": "read"})
            tools = _query_tools(engine, row, "enforce", handler, spec=(write, read))
            response = await tools.execute("ticket_lookup", args)
            if role == "viewer":
                assert response["error"] == "IAM_DENY"
            else:
                assert response["data"] == {"status": "open"}
            for name in ("propose_ticket", "test_write"):
                assert (await tools.execute(name, {}))["error"] == "RESOURCE_NOT_QUERY_ONLY"
            assert (await tools.execute("test_read", {}))["error"] == "RESOURCE_UNAVAILABLE"
            assert handler.await_count == int(role != "viewer")

        for mode in ("enforce",):
            row = _row(await _authorized_identity(engine))
            handler = AsyncMock(side_effect=AssertionError("denied handler ran"))
            denied = _query_tools(engine, row, mode, handler, allowed=[])
            assert (await denied.execute("ticket_lookup", args))["error"] == "PROFILE_DENY"
            unbound = {**row, "authorization_binding": None}
            missing = _query_tools(engine, unbound, mode, handler)
            assert (await missing.execute("ticket_lookup", args))["error"] == "RUN_SCOPE_MISSING"
            for dimension in ("tenant_id", "business_id", "workspace_id"):
                crossed = {**row, dimension: "other-scope"}
                tools = _query_tools(engine, crossed, mode, handler)
                assert (await tools.execute("ticket_lookup", args))["error"] == "RUN_SCOPE_CONFLICT"
            unavailable = _query_tools(None, row, mode, handler)
            assert (await unavailable.execute("ticket_lookup", args))[
                "error"
            ] == "LEDGER_WRITE_FAILED"
            handler.assert_not_called()
        async with engine.connect() as connection:
            decisions = (
                await connection.scalars(
                    text("""
                SELECT decision FROM authorization_decision_records ORDER BY id
            """)
                )
            ).all()
        assert len(decisions) == 4 * len(all_roles) + 5
        scope_denials = [d for d in decisions if d["reason_code"] == "RUN_SCOPE_CONFLICT"]
        assert len(scope_denials) == 3
        assert all(
            "other-scope" in (d["tenant_id"], d["business_id"], d["workspace_id"])
            for d in scope_denials
        )
        assert set(decisions[0]) == {
            "candidate_reason",
            "authorization_revision",
            "baseline_authorization_revision",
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
            "schema_version",
            "principal_type",
            "assistant_id",
            "assistant_version",
            "conversation_id",
            "run_id",
            "resource_type",
            "resource_version",
            "resource_key",
            "matched_acl_ids",
            "live_revision",
            "baseline_revision",
            "config_version",
            "cache_hit",
            "timestamp",
            "latency_ms",
        }
        assert decisions[0]["resource"] == "tool:customer.ticket.lookup"
        assert decisions[0]["resource_type"] == "TOOL"
        assert decisions[0]["resource_version"] == "v1"
        assert len(decisions[0]["matched_grant_ids"]) == 1
        # Scope conflicts are rejected before grant lookup.
        assert all(d["grant_evaluation"] == "off" for d in scope_denials)
        assert str(ticket_id) not in repr(decisions)
    finally:
        await engine.dispose()


@pytest.fixture
def viewer_without_ticket_read(monkeypatch):
    # All production roles currently have ticket.read. Model its removal without
    # adding an unsupported role or replacing the authorization check itself.
    monkeypatch.setitem(ROLE_PERMISSIONS, "viewer", ROLE_PERMISSIONS["viewer"] - {"ticket.read"})
    return _identity(role="viewer")


@pytest.mark.postgres
@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["enforce"])
async def test_query_missing_permission_denies_before_handler(
    migration_database, viewer_without_ticket_read, mode
):
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        row = _row(viewer_without_ticket_read)
        handler = AsyncMock(side_effect=AssertionError("denied handler ran"))
        tools = _query_tools(engine, row, mode, handler)
        result = await tools.execute("ticket_lookup", {"ticket_id": str(uuid4())})
        assert result["ok"] is False
        assert result["error"] == "MISSING_PERMISSION"
        assert result["execution_status"] == "failed"
        handler.assert_not_called()
        async with engine.connect() as connection:
            decisions = (
                await connection.scalars(
                    text("SELECT decision FROM authorization_decision_records")
                )
            ).all()
        assert len(decisions) == 1
        decision = decisions[0]
        assert decision["reason_code"] == "MISSING_PERMISSION"
        assert decision["decision"] == "deny"
        assert decision["principal_id"] == viewer_without_ticket_read.principal_id
        assert decision["resource"] == "tool:customer.ticket.lookup"
        assert decision["mode"] == mode
        assert decision["correlation_id"] == result["call_id"]
    finally:
        await engine.dispose()


@pytest.mark.postgres
def test_populated_upgrade_and_guarded_downgrade(migration_database):
    previous = "0082_knowledge_draft_index"
    migrate(migration_database, previous)
    cid = uuid4()
    query(
        migration_database,
        """
        INSERT INTO runtime_conversations(id, tenant_id, external_id)
        VALUES($1, 'authorization-test', 'historical')
    """,
        cid,
    )
    migrate(migration_database, "0083_authorization_bindings")
    assert query(
        migration_database,
        """
        SELECT id, authorization_owner_id FROM runtime_conversations WHERE id=$1
    """,
        cid,
    )[0][:] == (cid, None)
    migrate(migration_database, previous, "downgrade")
    assert (
        query(migration_database, "SELECT id FROM runtime_conversations WHERE id=$1", cid)[0][0]
        == cid
    )
    migrate(migration_database, "head")
    query(
        migration_database,
        """
        INSERT INTO authorization_decision_records(correlation_id, tenant_id, decision)
        VALUES (gen_random_uuid(), 'authorization-test', '{}')
    """,
    )
    result = migrate(migration_database, previous, "downgrade", success=False)
    assert "Authorization data must be retained" in result.stderr
    assert (
        query(migration_database, "SELECT count(*) FROM authorization_decision_records")[0][0] == 1
    )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_http_authenticated_binding_and_spoof_rejection(platform):
    client, services, _settings = platform
    alice = await invite(client, "phase-zero-alice", "operator")
    _, alice_headers = await activate(client, "phase-zero-alice", alice["temporary_password"])
    bob = await invite(client, "phase-zero-bob", "operator")
    _, bob_headers = await activate(client, "phase-zero-bob", bob["temporary_password"])
    alice_headers["X-Workspace-ID"] = bob_headers["X-Workspace-ID"] = "default"
    body = {"conversation_id": "protected-authorization", "message": "synthetic request"}

    spoofed = await client.post(
        "/api/v1/runs",
        json={**body, "principal_id": bob["member"]["id"]},
        headers=alice_headers,
    )
    assert spoofed.status_code == 422
    assert spoofed.json()["detail"] == "IDENTITY_MISMATCH"
    accepted = await client.post("/api/v1/runs", json=body, headers=alice_headers)
    assert accepted.status_code == 202, accepted.text
    assert "authorization_binding" not in accepted.json()
    run = accepted.json()["id"]
    assert (await client.get(f"/api/v1/runs/{run}", headers=alice_headers)).status_code == 200
    for method, path in (
        ("GET", f"/api/v1/runs/{run}"),
        ("GET", f"/api/v1/runs/{run}/events"),
        ("GET", f"/api/v1/observability/runs/{run}/trace"),
        ("POST", f"/api/v1/conversations/{accepted.json()['conversation_id']}/handoffs"),
        ("POST", f"/api/v1/runs/{run}/cancel"),
        ("GET", f"/api/v1/conversations/{accepted.json()['conversation_id']}"),
        ("GET", f"/api/v1/conversations/{accepted.json()['conversation_id']}/history"),
        ("GET", f"/api/v1/conversations/{accepted.json()['conversation_id']}/runs"),
    ):
        denied = await client.request(
            method,
            path,
            headers=bob_headers,
            **({"json": {"reason": "synthetic handoff"}} if path.endswith("/handoffs") else {}),
        )
        assert denied.status_code == 403, denied.text
        assert denied.json()["detail"] == "CONVERSATION_OWNER_MISMATCH"
    duplicate = await client.post("/api/v1/runs", json=body, headers=bob_headers)
    assert duplicate.status_code == 403
    assert duplicate.json()["detail"] == "CONVERSATION_OWNER_MISMATCH"
    async with services.repository.engine.connect() as connection:
        binding = await connection.scalar(
            text("SELECT authorization_binding FROM runtime_runs WHERE id = CAST(:run AS uuid)"),
            {"run": run},
        )
    assert binding["principal_id"] == alice["member"]["id"]
    assert binding["authorization_revision"] >= 0
    assert binding["authorized_at"] is not None
    assert (await services.worker.runtime.base_runtime.tools.execute("test_query", {}))[
        "error"
    ] == ("ENTRYPOINT_UNGATED")


@pytest.mark.asyncio
async def test_skill_live_query_stays_blocked_regardless_of_dependencies():
    none = AsyncMock(side_effect=AssertionError("live dependency was invoked"))
    executor = SkillTestExecutor(
        Settings(),
        gateway=none,
        retrieval=none,
        tools=none,
        workspace=none,
    )
    result = await executor.execute(
        tenant="authorization-test",
        actor="test-staff",
        definition=SkillDefinition(type="query"),
        payload={},
        scenario="default",
    )
    assert result.status == "blocked"
    assert result.reason_code == "ENTRYPOINT_UNGATED"
    none.assert_not_called()


@pytest.mark.asyncio
async def test_connection_http_is_disabled_before_credentials(monkeypatch):
    target = "agent_platform.business_capabilities.customer_service.service_apps.connections"
    engine = SimpleNamespace(connect=MagicMock(return_value=AsyncMock()))
    service = ApplicationConnectionService(engine, Settings())
    monkeypatch.setattr(
        service,
        "_application",
        AsyncMock(return_value={"id": uuid4(), "scope": _scope(_identity())}),
    )
    credentials = AsyncMock(side_effect=AssertionError("credential decryption was reached"))
    monkeypatch.setattr(service, "_decrypted_credential", credentials)
    monkeypatch.setattr(target + ".one", AsyncMock(return_value={"executor_kind": "http"}))
    with pytest.raises(DomainError, match="ENTRYPOINT_UNGATED"):
        await service.test("authorization-test", "application", "connection")
    credentials.assert_not_called()


def test_entrypoint_inventory_tracks_gateway_constructors_and_disabled_transport():
    backend = Path(__file__).resolve().parents[1]
    source = backend / "src" / "agent_platform"
    constructors = set()
    for file in source.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name) and node.func.id == "ToolGateway":
                constructors.add(file.relative_to(source).as_posix())
    assert constructors == {
        "applications/platform_runtime/runtime_composition.py",
        "applications/platform_runtime/runtime_factory.py",
    }
    inventory = (
        backend.parent
        / "docs"
        / "requirement"
        / "authorization"
        / "phase-0-identity-enforcement"
        / "08-implementation-breakdown.md"
    ).read_text(encoding="utf-8")
    for file in source.rglob("*.py"):
        if file.name == "service.py" and file.parent.name == "tool_gateway":
            continue
        assert "._send(" not in file.read_text(
            encoding="utf-8"
        ) or "ToolGateway" not in file.read_text(encoding="utf-8")
    for entry in (
        "Normal Tool invocation",
        "HTTP Tool adapter",
        "Base runtime adapter",
        "Connection live test",
        "Workbench live test",
        "Skill live Tool test",
        "Direct gateway",
        "Schema/simulation check",
    ):
        assert f"| {entry} |" in inventory


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_persisted_ticket_scope(platform):
    client, services, settings = platform
    invited = await invite(client, "phase-zero-ticket-owner", "operator")
    _, headers = await activate(client, "phase-zero-ticket-owner", invited["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, _ = await create_agent(client, ["ticket_lookup"])
    key = "authorization-ticket-" + uuid4().hex
    conversation = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"external_id": key, "agent_id": agent["id"]},
    )
    assert conversation.status_code == 201, conversation.text
    response = await client.post(
        "/api/v1/runs", headers=headers, json={"conversation_id": key, "message": "ticket query"}
    )
    assert response.status_code == 202, response.text
    owner = services.worker.owner
    row = await services.repository.claim(owner, 30, settings.tenant_id)
    assert str(row["id"]) == response.json()["id"]
    customer = services.groups.business.customer
    proposal = await customer.propose(
        settings.tenant_id,
        row["conversation_id"],
        row["id"],
        TicketProposal(title="Synthetic ticket", description="Scoped fixture"),
    )
    await services.repository.finish(
        row["id"],
        owner,
        "completed",
        output="Fixture submitted",
        history=[],
        lease_epoch=row["lease_epoch"],
    )
    approved = await client.post(
        f"/api/v1/actions/{proposal['action_id']}/decision", json={"approve": True}
    )
    assert approved.status_code == 200, approved.text
    ticket_id = approved.json()["id"]
    query_run = await client.post(
        "/api/v1/runs", headers=headers, json={"conversation_id": key, "message": "ticket query"}
    )
    assert query_run.status_code == 202, query_run.text
    row = await services.repository.claim(owner, 30, settings.tenant_id)
    runtime = await services.worker.runtime.for_run(row, AsyncMock())
    assert [schema["function"]["name"] for schema in runtime.tools.schemas] == ["ticket_lookup"]
    own = await runtime.tools.execute("ticket_lookup", {"ticket_id": ticket_id})
    assert own["ok"] and str(own["data"]["id"]) == ticket_id
    engine = services.repository.engine
    attempted_scopes = (
        _identity(tenant_id=settings.tenant_id + "-other"),
        _identity(tenant_id=settings.tenant_id, business_id="other-business"),
        _identity(tenant_id=settings.tenant_id, workspace_id="other-workspace"),
        _identity(tenant_id=settings.tenant_id),
    )
    for origin in attempted_scopes:
        other = _row(await _authorized_identity(engine, **_scope(origin).model_dump()))
        tools = _query_tools(engine, other, "enforce", customer.lookup)
        denied = await tools.execute("ticket_lookup", {"ticket_id": ticket_id})
        assert denied["error"] == "ticket_not_found" and "data" not in denied
        async with engine.connect() as connection:
            decision = await connection.scalar(
                text("""
                    SELECT decision FROM authorization_decision_records
                    WHERE correlation_id = CAST(:call AS uuid) ORDER BY id DESC LIMIT 1
                """),
                {"call": denied["call_id"]},
            )
        assert decision["reason_code"] == "RESOURCE_SCOPE_DENIED"
        assert decision["decision"] == "deny"
        assert decision["tenant_id"] == other["tenant_id"]
        assert decision["workspace_id"] == other["workspace_id"]
        assert ticket_id not in repr(decision)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_flag_rollback_and_database_ledger_failure(migration_database):
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        identity = await _authorized_identity(engine)
        original = await _submit(
            RunRepository(engine, BusinessRuntimePersistenceHooks()),
            identity,
            _snapshot(),
        )
        row = {**original, "conversation_authorization_owner_id": identity.principal_id}
        args = {"ticket_id": str(uuid4())}
        handler = AsyncMock(return_value={"status": "open"})
        assert (await _query_tools(engine, row, "enforce", handler).execute("ticket_lookup", args))[
            "ok"
        ]

        off = RunRepository(engine, BusinessRuntimePersistenceHooks())
        after = await off.get(original["id"], identity.tenant_id)
        assert after["authorization_binding"] == original["authorization_binding"]
        denied = _query_tools(engine, row, "enforce", handler, allowed=[])
        assert (await denied.execute("ticket_lookup", args))["error"] == "PROFILE_DENY"
        broken_policy = _query_tools(engine, row, "enforce", handler)
        broken_policy.bindings.policy.registry.enabled.side_effect = RuntimeError("fixture failure")
        assert (await broken_policy.execute("ticket_lookup", args))["error"] == "POLICY_DENY"
        async with engine.connect() as connection:
            records = (
                await connection.scalars(
                    text("""
                SELECT decision FROM authorization_decision_records ORDER BY id
            """)
                )
            ).all()
        assert [r["mode"] for r in records] == ["enforce", "enforce", "enforce"]
        assert [r["decision"] for r in records] == ["allow", "deny", "deny"]
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "ALTER TABLE authorization_decision_records RENAME TO unavailable_ledger_fixture"
                )
            )
        for mode in ("enforce",):
            tools = _query_tools(engine, row, mode, handler)
            assert (await tools.execute("ticket_lookup", args))["error"] == "LEDGER_WRITE_FAILED"
        handler.assert_awaited_once()
    finally:
        await engine.dispose()


@pytest.mark.postgres
def test_backfill_uses_only_unambiguous_playground_creation_audit(migration_database):
    migrate(migration_database, "0082_knowledge_draft_index")
    query(
        migration_database,
        """INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix)
        VALUES ('authorization-test','customer-service','Fixture','/')""",
    )
    query(
        migration_database,
        """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
        VALUES ('authorization-test','customer-service','default','Fixture')""",
    )
    owner, other, verified, conflicting, unresolved = (uuid4() for _ in range(5))
    query(
        migration_database,
        """
        INSERT INTO enterprise_users(id, tenant_id, name, role)
        VALUES ($1, 'authorization-test', 'First', 'operator'),
               ($2, 'authorization-test', 'Second', 'operator')
    """,
        owner,
        other,
    )
    query(
        migration_database,
        """
        INSERT INTO runtime_conversations(id, tenant_id, external_id, source)
        VALUES ($1, 'authorization-test', 'verified', 'playground'),
               ($2, 'authorization-test', 'conflicting', 'playground'),
               ($3, 'authorization-test', 'unresolved', 'playground')
    """,
        verified,
        conflicting,
        unresolved,
    )
    query(
        migration_database,
        """
        INSERT INTO audit_records(tenant_id, actor, action, resource)
        VALUES ('authorization-test', $1, 'conversation.created', $3),
               ('authorization-test', $1, 'conversation.created', $4),
               ('authorization-test', $2, 'conversation.created', $4),
               ('another-tenant',     $1, 'conversation.created', $5)
    """,
        f"enterprise:{owner}",
        f"enterprise:{other}",
        str(verified),
        str(conflicting),
        str(unresolved),
    )
    migrate(migration_database, "head")
    rows = query(migration_database, "SELECT id, authorization_owner_id FROM runtime_conversations")
    assert {row["id"]: row["authorization_owner_id"] for row in rows} == {
        verified: str(owner),
        conflicting: None,
        unresolved: None,
    }


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_restart_preserves_revoked_baseline(platform):
    from sqlalchemy import text

    from agent_platform.applications.customer_service.grant_routes import provision_reviewed_grants

    _, services, settings = platform
    engine = services.repository.engine
    assert await provision_reviewed_grants(engine, settings) == []
    async with engine.begin() as connection:
        revoked = await connection.execute(
            text("""UPDATE resource_grants SET status='REVOKED', revoked_at=now(),
                revoked_by='admin' WHERE tenant_id=:tenant AND status='ACTIVE'
                AND reason='REVIEWED_SEED'"""),
            {"tenant": settings.tenant_id},
        )
        assert revoked.rowcount > 0
    assert await provision_reviewed_grants(engine, settings) == []
    async with engine.connect() as connection:
        assert not await connection.scalar(
            text(
                "SELECT count(*) FROM resource_grants WHERE tenant_id=:tenant AND status='ACTIVE'"
            ),
            {"tenant": settings.tenant_id},
        )


@pytest.mark.postgres
@pytest.mark.asyncio
@pytest.mark.parametrize("bound_agent", [False, True], ids=["default", "published"])
async def test_run_inspector_filters_unowned_runs_before_pagination(
    platform, monkeypatch, bound_agent: bool, request: pytest.FixtureRequest
) -> None:
    from test_platform_postgres import execute_next

    client, services, settings = platform
    member = await invite(client, "inspector-owner", "operator")
    _, human = await activate(client, "inspector-owner", member["temporary_password"])
    human["X-Workspace-ID"] = "default"
    path = "/api/v1/observability/runs"

    # Exercise the production admission path without a default model or a user profile.
    if bound_agent:
        agent, _ = await create_agent(client)
        monkeypatch.setattr(settings, "model_backend", "unconfigured")
        base = {"conversation_id": str(uuid4()), "message": "synthetic"}
        denied = await client.post("/api/v1/runs", json=base)
        assert denied.status_code == 409 and denied.json()["detail"] == "model_not_configured"
        explicit = {**base, "profile": {"agent_id": agent["id"], "version": 1}}
        denied = await client.post("/api/v1/runs", json=explicit)
        assert denied.status_code == 404 and denied.json()["detail"] == "PROFILE_DENY"

    async def submit(headers):
        key = str(uuid4())
        if bound_agent:
            created = await client.post(
                "/api/v1/conversations",
                json={"external_id": key, "agent_id": agent["id"], "source": "business"},
                headers=headers,
            )
            assert created.status_code == 201
        response = await client.post(
            "/api/v1/runs",
            json={"conversation_id": key, "message": "synthetic"},
            headers=headers,
        )
        assert response.status_code == 202, response.text
        row = await execute_next(services, settings)
        assert str(row["id"]) == response.json()["id"]
        assert row["status"] == "completed", row["error_code"]
        return response.json()["id"]

    admin = await invite(client, "machine-auditor", "admin")
    _, auditor = await activate(client, "machine-auditor", admin["temporary_password"])
    auditor["X-Workspace-ID"] = "default"
    owned = await submit(human)
    machine = await submit({})
    for headers, expected in [(human, owned), ({}, machine), (auditor, machine)]:
        page = (await client.get(path + "?page_size=1", headers=headers)).json()
        assert page["total"] == 1
        assert [item["id"] for item in page["items"]] == [expected]
        for view in ("detail", "steps", "trace"):
            result = await client.get(f"{path}/{expected}/{view}", headers=headers)
            assert result.status_code == 200, result.text
            if view == "steps":
                assert result.json()["coverage"] == "complete"
                assert result.json()["items"][-1]["kind"] == "run.completed"
    assert set(result.json()) == {"id", "status", "service_actor", "model_calls", "tool_calls"}
    assert result.json()["service_actor"] == "service_token:admin"
    async with services.repository.engine.connect() as conn:
        logged = await conn.scalars(
            text("""SELECT decision->>'view' FROM authorization_decision_records
                WHERE tenant_id=:tenant AND decision->>'run_id'=:rid
                AND decision->>'reason_code'='MACHINE_RUN_AUDIT'"""),
            {"tenant": settings.tenant_id, "rid": machine},
        )
        assert set(logged) == {"detail", "trace", "steps"}
    evidence = getattr(request.config, "nexusdesk_retest", None)
    if evidence and bound_agent:
        evidence.append(
            {"event": "IT-1A-04", "run_id": machine, "views": ["detail", "trace", "steps"]}
        )
    assert (await client.post(f"/api/v1/runs/{machine}/cancel", headers=auditor)).status_code == 403
    assert (await client.get(f"{path}/{owned}/detail", headers=auditor)).status_code == 403
    for view in ("detail", "steps", "trace"):
        denied = await client.get(f"{path}/{machine}/{view}", headers=human)
        assert denied.status_code == 403
        assert denied.json()["detail"] == "OWNER_UNRESOLVED"
        assert (await client.get(f"{path}/{owned}/{view}")).status_code == 403


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_human_replays_rejected_sandbox_tool(platform, monkeypatch):
    """Only replace model inference. Exercise admission, the real tool guard and persisted replay."""
    import json

    from langchain_core.messages import AIMessage, ToolMessage
    from test_access_control import login
    from test_platform_postgres import execute_next

    from agent_platform.applications.platform_runtime.runtime_factory import RuntimeFactory

    client, services, settings = platform
    name = "step-replay-owner"
    member = await invite(client, name, "operator")
    _, headers = await activate(client, name, member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, _ = await create_agent(client, ["ticket_lookup"])
    key = str(uuid4())
    created = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"external_id": key, "agent_id": agent["id"]},
    )
    assert created.status_code == 201
    sandbox = AsyncMock(side_effect=AssertionError("unauthorized dispatch"))
    monkeypatch.setattr(services.groups.business.skill_sandbox, "submit", sandbox)

    async def infer(messages):
        if isinstance(messages[-1], ToolMessage):
            assert json.loads(messages[-1].content)["ok"] is False
            return AIMessage(content="Denied")
        return AIMessage(
            content="",
            tool_calls=[
                {"name": "sandbox_calculate", "args": {"items": [1250, 1250]}, "id": "probe"}
            ],
        )

    model = SimpleNamespace(ainvoke=AsyncMock(side_effect=infer))
    monkeypatch.setattr(RuntimeFactory, "bound_model", lambda *args, **kwargs: model)
    accepted = await client.post(
        "/api/v1/runs", headers=headers, json={"conversation_id": key, "message": "synthetic"}
    )
    assert accepted.status_code == 202
    row = await execute_next(services, settings)
    assert str(row["id"]) == accepted.json()["id"]
    assert row["status"] == "completed", row["error_code"]
    _, fresh = await login(client, name)
    fresh["X-Workspace-ID"] = "default"
    path = f"/api/v1/observability/runs/{row['id']}"
    assert (await client.get(path + "/detail", headers=fresh)).status_code == 200
    page = (await client.get(path + "/steps", headers=fresh)).json()
    assert page["coverage"] == "complete"
    items = page["items"]
    assert [s["round"] for s in items if s["kind"] == "model.started"] == [1, 2]
    assert [s["facts"]["ok"] for s in items if s["kind"] == "tool.completed"] == [False]
    assert [s["kind"] for s in items if s["kind"].startswith("feedback.")] == [
        "feedback.inserted",
        "feedback.consumed",
    ]
    assert items[-1]["kind"] == "run.completed"
    assert model.ainvoke.await_count == 2
    sandbox.assert_not_awaited()
    async with services.repository.engine.connect() as conn:
        assert not await conn.scalar(
            text("SELECT count(*) FROM sandbox_jobs WHERE tenant_id=:t"), {"t": settings.tenant_id}
        )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_demo_replay_with_published_ticket_tool(
    platform, request: pytest.FixtureRequest
) -> None:
    from test_platform_postgres import execute_next

    client, services, settings = platform
    member = await invite(client, "demo-replay", "operator")
    _, headers = await activate(client, "demo-replay", member["temporary_password"])
    headers["X-Workspace-ID"] = "default"
    agent, _ = await create_agent(client, ["ticket_lookup"])
    key = str(uuid4())
    created = await client.post(
        "/api/v1/conversations", headers=headers, json={"external_id": key, "agent_id": agent["id"]}
    )
    assert created.status_code == 201
    accepted = await client.post(
        "/api/v1/runs", headers=headers, json={"conversation_id": key, "message": "/demo-replay"}
    )
    assert accepted.status_code == 202
    row = await execute_next(services, settings)
    assert row["status"] == "completed", row["error_code"]
    page = await client.get(f"/api/v1/observability/runs/{row['id']}/steps", headers=headers)
    items = page.json()["items"]
    assert [s["round"] for s in items if s["kind"] == "model.started"] == [1, 2], items
    assert {"tool.completed", "feedback.inserted", "feedback.consumed", "run.completed"} <= {
        s["kind"] for s in items
    }
    # Verify the success branch against a real, conversation-scoped synthetic record.
    assert [s["facts"]["ok"] for s in items if s["kind"] == "tool.completed"] == [False]
    proposal = await services.groups.business.customer.propose(
        settings.tenant_id,
        row["conversation_id"],
        row["id"],
        TicketProposal(title="Replay fixture", description="Synthetic scoped lookup"),
    )
    approved = await client.post(
        f"/api/v1/actions/{proposal['action_id']}/decision", json={"approve": True}
    )
    assert approved.status_code == 200, approved.text
    followup = await client.post(
        "/api/v1/runs",
        headers=headers,
        json={"conversation_id": key, "message": "lookup ticket " + approved.json()["id"]},
    )
    assert followup.status_code == 202, followup.text
    completed = await execute_next(services, settings)
    assert completed["status"] == "completed"
    history = await client.get(
        f"/api/v1/observability/runs/{completed['id']}/steps", headers=headers
    )
    steps = history.json()["items"]
    assert [s["facts"]["ok"] for s in steps if s["kind"] == "tool.completed"] == [True]
    assert [s["round"] for s in steps if s["kind"] == "model.started"] == [1, 2]
    assert [s["kind"] for s in steps if s["kind"].startswith("feedback.")] == [
        "feedback.inserted",
        "feedback.consumed",
    ]
    # Knowing a ticket ID does not authorize a different conversation by the same operator.
    other = str(uuid4())
    opened = await client.post(
        "/api/v1/conversations",
        headers=headers,
        json={"external_id": other, "agent_id": agent["id"]},
    )
    assert opened.status_code == 201
    crossed = await client.post(
        "/api/v1/runs",
        headers=headers,
        json={"conversation_id": other, "message": "lookup ticket " + approved.json()["id"]},
    )
    assert crossed.status_code == 202
    blocked = await execute_next(services, settings)
    assert str(blocked["id"]) == crossed.json()["id"]
    assert "ticket_not_found" in blocked["output"]
    assert "Replay fixture" not in blocked["output"]
    evidence = getattr(request.config, "nexusdesk_retest", None)
    if evidence:
        evidence.append(
            {
                "event": "IT-1A-01",
                "missing_run": row["id"],
                "found_run": completed["id"],
                "other_conversation_denied": blocked["id"],
            }
        )
