"""Phase 4 common tests."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from authorization_phase4_fixtures import NOW, OTHER, SCOPE, seed_decision, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)

migration_database = _migration_database


def test_p4_cm01_default_off_route_is_registered_and_closed():
    from agent_platform.applications.customer_service.governance_routes import router
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    assert Settings.model_fields["authorization_explorer_mode"].default == "off"
    assert Settings.model_fields["authorization_bulk_mode"].default == "off"
    assert any(route.path.endswith("/decisions") for route in router.routes)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_http_session_delegation_export_shadow_and_off(migration_database):
    import httpx
    from pydantic import SecretStr
    from test_access_control import invite

    from agent_platform.applications.customer_service.main import create_app
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    await asyncio.to_thread(migrate, migration_database, "head")
    admin_token = uuid4().hex
    settings = Settings(
        database_url=SecretStr(
            migration_database.replace("postgresql://", "postgresql+asyncpg://", 1)
        ),
        tenant_id=SCOPE.tenant_id,
        api_token=SecretStr(admin_token),
        model_backend="demo",
        embedded_worker=False,
        embedded_channel_worker=False,
        knowledge_worker_expected=False,
        monitor_enabled=False,
        seed_sample_skills=False,
        service_app_examples_enabled=False,
        require_password_change=False,
        authorization_governance_scope=SCOPE,
    )
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {admin_token}"},
        ) as client,
    ):
        engine = app.state.runtime.repository.engine
        async with engine.begin() as conn:
            await execute(
                conn,
                """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
                   VALUES (:t,:b,'a','A'),(:t,:b,'b','B')""",
                t=SCOPE.tenant_id,
                b=SCOPE.business_id,
            )
        local_admin = await invite(client, "governance-administrator", "admin")
        local_operator = await invite(client, "governance-operator", "operator")

        async def session(username, member):
            response = await client.post(
                "/api/v1/auth/local/login",
                json={"username": username, "password": member["temporary_password"]},
            )
            assert response.status_code == 200
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        admin = await session("governance-administrator", local_admin)
        delegate = await session("governance-operator", local_operator)
        scoped_admin = {**admin, "X-Workspace-ID": "a"}
        scoped_delegate = {**delegate, "X-Workspace-ID": "a"}
        root = "/api/v1/authorization/governance"
        assert (await client.get(f"{root}/capabilities", headers=admin)).status_code == 404
        assert (await client.get(f"{root}/decisions", headers=scoped_admin)).status_code == 404

        settings.authorization_explorer_mode = "enforce"
        settings.authorization_bulk_mode = "enforce"
        assert (await client.get(f"{root}/capabilities", headers=admin)).json()[
            "workspace_id"
        ] == "a"
        assert (await client.get(f"{root}/capabilities")).status_code == 404
        assert (await client.get(f"{root}/capabilities", headers=delegate)).status_code == 404

        delegate_id = local_operator["member"]["id"]
        expiry = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        for permission in ("explorer.read", "batch.preview", "batch.commit"):
            result = await client.put(
                f"{root}/delegations/{delegate_id}/{permission}",
                headers=scoped_admin,
                json={"expires_at": expiry},
            )
            assert result.status_code == 204
        assert (
            await client.put(
                f"{root}/delegations/{delegate_id}/explorer.export",
                headers=scoped_delegate,
                json={"expires_at": expiry},
            )
        ).status_code == 404
        cid = await seed_decision(engine, SCOPE, datetime.now(UTC) - timedelta(seconds=1))
        foreign = await seed_decision(engine, OTHER, datetime.now(UTC) - timedelta(seconds=1))
        result = await client.get(f"{root}/decisions", headers=scoped_delegate)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert [item["correlation_id"] for item in result.json()["items"]] == [str(cid)]
        result = await client.get(
            f"{root}/decisions/export", params={"output": "csv"}, headers=scoped_admin
        )
        assert result.status_code == 200
        assert result.headers["content-type"].startswith("text/csv")
        assert str(cid) in result.text and str(foreign) not in result.text
        assert (
            await client.get(f"{root}/decisions/export", headers=scoped_delegate)
        ).status_code == 404
        results = [
            await client.get(
                f"{root}/decisions",
                params={"correlation_id": str(identifier)},
                headers=scoped_delegate,
            )
            for identifier in (foreign, uuid4())
        ]
        assert results[0].status_code == results[1].status_code == 404
        assert results[0].json() == results[1].json()
        assert (
            await client.get(f"{root}/decisions", headers={**delegate, "X-Workspace-ID": "b"})
        ).status_code == 404
        assert (
            await client.delete(
                f"{root}/delegations/{delegate_id}/explorer.read", headers=scoped_admin
            )
        ).status_code == 204
        assert (await client.get(f"{root}/decisions", headers=scoped_delegate)).status_code == 404

        settings.authorization_bulk_mode = "shadow"
        batch = {
            "operations": [
                {
                    "operation": "create",
                    "grant": {
                        "subject_type": "ROLE",
                        "subject_id": "viewer",
                        "effect": "ALLOW",
                        "resource_id": "tool:customer.ticket.lookup",
                        "resource_version": "v1",
                        "effective_at": NOW.isoformat(),
                        "reason": "FIXTURE",
                    },
                }
            ]
        }
        preview = await client.post(
            f"{root}/grants/batches/preview", headers=scoped_delegate, json=batch
        )
        assert preview.status_code == 200
        commit = await client.post(
            f"{root}/grants/batches/{preview.json()['id']}/commit",
            json=batch,
            headers={**scoped_delegate, "Idempotency-Key": str(uuid4())},
        )
        assert commit.status_code == 404
        settings.authorization_bulk_mode = "enforce"
        commit = await client.post(
            f"{root}/grants/batches/{preview.json()['id']}/commit",
            json=batch,
            headers={**scoped_delegate, "Idempotency-Key": str(uuid4())},
        )
        assert commit.status_code == 409
        assert commit.json() == {"detail": "BATCH_PREVIEW_STALE"}
        batch["operations"][0]["grant"]["subject_id"] = "operator"
        assert (
            await client.post(f"{root}/grants/batches/preview", headers=scoped_delegate, json=batch)
        ).status_code == 404
        settings.authorization_emergency_mode = "enforce"
        emergency = await client.post(
            f"{root}/emergency/requests",
            headers=scoped_admin,
            json={
                "resource_id": "tool:customer.ticket.lookup",
                "resource_version": "v1",
                "action": "INVOKE",
                "reason": "FIXTURE",
            },
        )
        assert emergency.status_code == 404
        for action in ("approve", "revoke", "review"):
            denied = await client.post(
                f"{root}/emergency/requests/{uuid4()}/{action}", headers=scoped_admin
            )
            assert denied.status_code == 404
        async with engine.connect() as conn:
            for table in ("authorization_emergency_requests", "authorization_emergency_events"):
                assert (await one(conn, f"SELECT count(*) AS n FROM {table}"))["n"] == 0
        settings.authorization_explorer_mode = "off"
        async with engine.connect() as conn:
            assert (await one(conn, "SELECT count(*) AS n FROM authorization_decision_records"))[
                "n"
            ] == 2
            assert (await one(conn, "SELECT count(*) AS n FROM resource_grants"))["n"] == 0


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_cm02_decision_schema_and_discovery_fails_closed(migration_database):
    from agent_platform.core_platform.authorization.explorer import DecisionExplorer, ExplorerQuery
    from agent_platform.core_platform.authorization.ledger import DecisionLedger

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        live, denied = uuid4(), uuid4()
        matched = uuid4()
        ledger = DecisionLedger(engine, "enforce")
        for allowed, identifier in ((True, live), (False, denied)):
            await ledger.record(
                principal_id=actor.user_id,
                **SCOPE.model_dump(),
                resource="tool:customer.ticket.lookup",
                correlation_id=identifier,
                reason_code="AUTHORIZED" if allowed else "GRANT_DENY",
                allowed=allowed,
                grant_comparison={
                    "resource_type": "TOOL",
                    "resource_version": "v1",
                    "authorization_revision": 4,
                    "baseline_authorization_revision": 3,
                    "matched_grant_ids": [str(matched)] if allowed else [],
                },
            )
        fixed = datetime.now(UTC) + timedelta(seconds=5)
        explorer = DecisionExplorer(engine, clock=lambda: fixed)
        exported = json.loads(await explorer.export(SCOPE, actor, ExplorerQuery(), "json"))
        assert {row["correlation_id"] for row in exported["items"]} == {str(live), str(denied)}
        for item in exported["items"]:
            assert set(item) == {
                "correlation_id",
                "created_at",
                "resource_type",
                "action",
                "decision",
                "reason_code",
                "policy_version",
            }
        async with engine.begin() as conn:
            row = await one(
                conn,
                """SELECT decision FROM authorization_decision_records WHERE correlation_id=:id""",
                id=live,
            )
            record = row["decision"]
            assert record["matched_grant_ids"] == [str(matched)]
            assert record["matched_acl_ids"] == []
            assert record["live_revision"] == 4 and record["baseline_revision"] == 3
            assert {key: record[key] for key in SCOPE.model_dump()} == SCOPE.model_dump()
            assert set(record) >= {
                "principal_id",
                "principal_type",
                "assistant_id",
                "assistant_version",
                "conversation_id",
                "run_id",
                "resource_type",
                "resource_key",
                "resource_version",
                "action",
                "decision",
                "reason_code",
                "policy_version",
                "config_version",
                "mode",
                "correlation_id",
                "timestamp",
                "latency_ms",
                "cache_hit",
            }
            assert not {"payload", "prompt", "credential"} & record.keys()
            await execute(
                conn,
                """CREATE FUNCTION fixture_audit_failure() RETURNS trigger LANGUAGE plpgsql AS $$
                   BEGIN
                      IF NEW.action='authorization.explorer.export'
                      THEN RAISE EXCEPTION 'fixture audit fault'; END IF;
                      RETURN NEW;
                   END $$""",
            )
            await execute(
                conn,
                """CREATE TRIGGER fixture_audit_failure BEFORE INSERT ON audit_records
                   FOR EACH ROW EXECUTE FUNCTION fixture_audit_failure()""",
            )
        with pytest.raises(DomainError, match="AUDIT_STORE_UNAVAILABLE"):
            await explorer.export(SCOPE, actor, ExplorerQuery(), "json")
        outcomes = await asyncio.gather(
            *(explorer.page(SCOPE, actor, ExplorerQuery()) for _ in range(30)),
            return_exceptions=True,
        )
        assert sum(isinstance(outcome, DomainError) for outcome in outcomes) == 1
        assert {outcome.code for outcome in outcomes if isinstance(outcome, DomainError)} == {
            "DISCOVERY_RATE_LIMITED",
        }
    finally:
        await engine.dispose()


def test_p4_discovery_window_releases_exactly_at_sixty_seconds():
    from agent_platform.core_platform.authorization.governance import reserve_discovery

    first = NOW.replace(second=59)
    assert reserve_discovery([first] * 30, first + timedelta(seconds=2)) is None
    assert (
        reserve_discovery([first] * 30, first + timedelta(seconds=59, microseconds=999999)) is None
    )
    assert reserve_discovery([first] * 30, first + timedelta(seconds=60)) == [
        first + timedelta(seconds=60)
    ]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_database_discovery_budget_rejects_cross_minute_burst(migration_database):
    from agent_platform.core_platform.authorization.governance import accept_discovery

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    first = NOW.replace(second=59)

    async def attempt(actor_id, now, scope=SCOPE):
        async with engine.begin() as conn:
            await accept_discovery(conn, scope, actor_id, now)

    try:
        user = uuid4()
        await asyncio.gather(*(attempt(user, first) for _ in range(30)))
        results = await asyncio.gather(
            *(attempt(user, first + timedelta(seconds=2)) for _ in range(30)),
            return_exceptions=True,
        )
        assert len(results) == 30 and all(
            isinstance(result, DomainError) and result.code == "DISCOVERY_RATE_LIMITED"
            for result in results
        )
        await attempt(uuid4(), first + timedelta(seconds=2))
        await attempt(user, first + timedelta(seconds=2), scope=OTHER)
        await attempt(user, first + timedelta(seconds=60))
    finally:
        await engine.dispose()


@pytest.mark.postgres
def test_p4_review_migration_preserves_legacy_quota_and_multi_use_evidence(migration_database):
    import asyncpg
    from test_ticket_migrations import query

    parent = "0094_governance_emergency"
    migrate(migration_database, parent)
    user, request = uuid4(), uuid4()
    query(
        migration_database,
        """INSERT INTO authorization_governance_rate
           (tenant_id,business_id,workspace_id,user_id,window_start,calls)
           VALUES ('fixture','customer-service','a',$1,date_trunc('minute',now()),30)""",
        user,
    )
    query(
        migration_database,
        """INSERT INTO authorization_emergency_requests
           VALUES ($1,'fixture','customer-service','a',$2,'fixture','v1','INVOKE','FIXTURE',now())""",
        request,
        user,
    )
    record_use = """
        INSERT INTO authorization_emergency_events (id,request_id,actor,kind,occurred_at)
        VALUES (gen_random_uuid(),$1,$2,'used',now())
    """
    for _ in range(2):
        query(migration_database, record_use, request, user)
    migrate(migration_database, "head")
    assert (
        query(
            migration_database, "SELECT cardinality(accepted_at) FROM authorization_governance_rate"
        )[0][0]
        == 30
    )
    assert (
        query(migration_database, "SELECT count(*) FROM authorization_emergency_events")[0][0] == 2
    )
    with pytest.raises(asyncpg.UniqueViolationError, match="Emergency approval already used"):
        query(migration_database, record_use, request, user)
    migrate(migration_database, parent, "downgrade")
    assert query(migration_database, "SELECT calls FROM authorization_governance_rate")[0][0] == 30
    assert (
        query(migration_database, "SELECT count(*) FROM authorization_emergency_events")[0][0] == 2
    )
