"""Phase 4 emergency tests."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from authorization_phase4_fixtures import NOW, SCOPE, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)

migration_database = _migration_database


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_it04_emergency_approval_use_review_expiry_revocation_and_immutability(
    migration_database,
):
    from dataclasses import replace

    from sqlalchemy.exc import SQLAlchemyError

    from agent_platform.core_platform.authorization.emergency import (
        EmergencyGovernance,
        EmergencyIntent,
        StepUpProof,
    )

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        requester = await seed_scope(engine)
        async with engine.begin() as conn:
            identities = [uuid4(), uuid4()]
            for identity in identities:
                await execute(
                    conn,
                    "INSERT INTO enterprise_users(id,tenant_id,name) VALUES(:u,:t,'Other')",
                    u=identity,
                    t=SCOPE.tenant_id,
                )
                await execute(
                    conn,
                    "SELECT assign_builtin_role(:u,'admin',:business,:workspace)",
                    u=identity,
                    business=SCOPE.business_id,
                    workspace=SCOPE.workspace_id,
                )
        approver, reviewer = [
            replace(requester, user_id=str(identity), session_id=str(uuid4()))
            for identity in identities
        ]
        now = NOW

        async def verify(actor, scope):
            assert scope == SCOPE
            return StepUpProof(actor.session_id, actor.user_id, now)

        async def mandatory_boundaries(conn, scope, actor, intent):
            assert scope == SCOPE
            return intent.resource_id == "tool:customer.ticket.lookup"

        service = EmergencyGovernance(engine, verify, mandatory_boundaries, clock=lambda: now)
        intent = EmergencyIntent(
            resource_id="tool:customer.ticket.lookup",
            resource_version="v1",
            action="INVOKE",
            reason="INCIDENT_FIXTURE",
        )
        emergency = await service.request(SCOPE, requester, intent)
        with pytest.raises(DomainError, match="EMERGENCY_APPROVAL_REQUIRED"):
            await service.approve(SCOPE, requester, emergency)
        await service.approve(SCOPE, approver, emergency)
        with pytest.raises(DomainError, match="EMERGENCY_APPROVAL_REQUIRED"):
            await service.use(
                SCOPE, requester, emergency, intent.model_copy(update={"resource_version": "v2"})
            )
        async with engine.begin() as conn:
            await execute(
                conn,
                """CREATE FUNCTION fixture_emergency_alert_fault() RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN RAISE EXCEPTION 'fixture alert fault'; END $$""",
            )
            await execute(
                conn,
                """CREATE TRIGGER fixture_emergency_alert_fault
                    BEFORE INSERT ON authorization_governance_alerts
                    FOR EACH ROW EXECUTE FUNCTION fixture_emergency_alert_fault()""",
            )
        with pytest.raises(DomainError, match="LEDGER_WRITE_FAILED"):
            await service.use(SCOPE, requester, emergency, intent)
        async with engine.begin() as conn:
            assert (
                await one(
                    conn,
                    "SELECT count(*) AS n FROM authorization_emergency_events WHERE kind='used'",
                )
            )["n"] == 0
            await execute(
                conn,
                "DROP TRIGGER fixture_emergency_alert_fault ON authorization_governance_alerts",
            )
        outcomes = await asyncio.gather(
            service.use(SCOPE, requester, emergency, intent),
            service.use(SCOPE, requester, emergency, intent),
            return_exceptions=True,
        )
        errors = [item for item in outcomes if isinstance(item, DomainError)]
        assert [(error.code, error.status) for error in errors] == [("EMERGENCY_ALREADY_USED", 409)]
        (use_id,) = [item for item in outcomes if not isinstance(item, BaseException)]
        with pytest.raises(DomainError, match="EMERGENCY_APPROVAL_REQUIRED"):
            await service.review(SCOPE, approver, emergency)
        await service.review(SCOPE, reviewer, emergency)
        async with engine.connect() as conn:
            assert (await one(conn, "SELECT count(*) AS n FROM authorization_governance_alerts"))[
                "n"
            ] == 1
            assert (await one(conn, "SELECT count(*) AS n FROM authorization_emergency_events"))[
                "n"
            ] == 3
            linked = await one(
                conn,
                """SELECT a.details, d.decision FROM audit_records a
                    JOIN authorization_decision_records d
                    ON a.tenant_id=d.tenant_id AND a.resource=d.correlation_id::text
                    WHERE d.correlation_id=:id AND a.action='authorization.emergency.use'""",
                id=use_id,
            )
            assert linked["decision"]["reason_code"] == "EMERGENCY_APPROVED"
            assert linked["details"]["outcome"] == "accepted"
        with pytest.raises(SQLAlchemyError, match="append-only"):
            async with engine.begin() as conn:
                await execute(conn, "UPDATE authorization_emergency_events SET kind='revoked'")
        second = await service.request(SCOPE, requester, intent)
        await service.approve(SCOPE, approver, second)
        await service.revoke(SCOPE, approver, second)
        with pytest.raises(DomainError, match="EMERGENCY_REVOKED"):
            await service.use(SCOPE, requester, second, intent)
        now += timedelta(minutes=15)
        with pytest.raises(DomainError, match="EMERGENCY_EXPIRED"):
            await service.use(SCOPE, requester, emergency, intent)
        rejected = await asyncio.to_thread(
            migrate, migration_database, "0093_governance_simulation", "downgrade", False
        )
        assert "Emergency evidence must be retained" in rejected.stderr
    finally:
        await engine.dispose()


def test_p4_ut04_step_up_is_fresh_and_exact_session():
    from agent_platform.core_platform.authorization.emergency import StepUpProof

    actor = Principal(
        SCOPE.tenant_id,
        "admin",
        "fixture",
        user_id=str(uuid4()),
        session_id=str(uuid4()),
        auth_source="sso",
    )
    assert StepUpProof(actor.session_id, actor.user_id, NOW).matches(actor, NOW)
    assert not StepUpProof(actor.session_id, actor.user_id, NOW - timedelta(minutes=5)).matches(
        actor, NOW
    )
    assert not StepUpProof(str(uuid4()), actor.user_id, NOW).matches(actor, NOW)
    assert not StepUpProof(actor.session_id, str(uuid4()), NOW).matches(actor, NOW)
    assert not StepUpProof(
        actor.session_id, actor.user_id, NOW + timedelta(microseconds=1)
    ).matches(actor, NOW)
    assert not StepUpProof(actor.session_id, actor.user_id, NOW.replace(tzinfo=None)).matches(
        actor, NOW
    )


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_startup_without_trusted_adapters_assembles_no_emergency_service():
    from agent_platform.applications.customer_service.main import create_app
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    app = create_app(
        Settings(
            tenant_id=SCOPE.tenant_id,
            authorization_governance_scope=SCOPE,
        )
    )
    async with app.router.lifespan_context(app):
        # No adapters means no emergency service at all; the routes answer with
        # EMERGENCY_APPROVAL_REQUIRED instead of the process refusing to boot.
        assert app.state.emergency_governance is None


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_factory_registered_emergency_http_lifecycle(migration_database):
    import httpx
    from pydantic import SecretStr
    from test_access_control import invite

    from agent_platform.applications.customer_service.main import create_app
    from agent_platform.core_platform.authorization.emergency import (
        EmergencyAdapters,
        EmergencyIntent,
        StepUpProof,
    )
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        await seed_scope(engine)
    finally:
        await engine.dispose()

    actors = {}

    async def verify(actor, scope):
        assert scope == SCOPE
        actors[actor.user_id] = actor
        return StepUpProof(actor.session_id, actor.user_id, datetime.now(UTC))

    async def boundary(conn, scope, actor, intent):
        assert scope == SCOPE
        return intent.resource_id == "tool:customer.ticket.lookup"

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
        require_password_change=False,
        authorization_governance_scope=SCOPE,
    )
    app = create_app(settings, emergency_adapters=EmergencyAdapters(verify, boundary))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {admin_token}"},
        ) as client,
    ):
        credentials = []
        for name in ("governance-requester", "governance-approver", "governance-reviewer"):
            member = await invite(client, name, "admin")
            response = await client.post(
                "/api/v1/auth/local/login",
                json={
                    "username": name,
                    "password": member["temporary_password"],
                },
            )
            assert response.status_code == 200
            credentials.append(
                (
                    member["member"]["id"],
                    {
                        "Authorization": "Bearer " + response.json()["access_token"],
                        "X-Workspace-ID": SCOPE.workspace_id,
                    },
                )
            )
        (requester_id, requester), (_, approver), (_, reviewer) = credentials
        root = "/api/v1/authorization/governance/emergency/requests"
        intent = EmergencyIntent(
            resource_id="tool:customer.ticket.lookup",
            resource_version="v1",
            action="INVOKE",
            reason="FIXTURE",
        )
        response = await client.post(root, json=intent.model_dump(), headers=requester)
        assert response.status_code == 201
        identifier = UUID(response.json()["id"])
        assert (
            await client.post(f"{root}/{identifier}/approve", headers=requester)
        ).status_code == 403
        assert (
            await client.post(f"{root}/{identifier}/approve", headers=approver)
        ).status_code == 200
        service = app.state.emergency_governance
        await service.use(SCOPE, actors[requester_id], identifier, intent)
        with pytest.raises(DomainError, match="EMERGENCY_ALREADY_USED"):
            await service.use(SCOPE, actors[requester_id], identifier, intent)
        assert (
            await client.post(f"{root}/{identifier}/review", headers=approver)
        ).status_code == 403
        assert (
            await client.post(f"{root}/{identifier}/review", headers=reviewer)
        ).status_code == 204
        assert (
            await client.post(f"{root}/{identifier}/revoke", headers=approver)
        ).status_code == 204
        with pytest.raises(DomainError, match="EMERGENCY_REVOKED"):
            await service.use(SCOPE, actors[requester_id], identifier, intent)
