"""Phase 4 simulation tests."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from authorization_phase4_fixtures import NOW, OTHER, SCOPE, seed_decision, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
)

migration_database = _migration_database


def test_p4_ut03_shared_grant_rule_preserves_explicit_deny():
    from agent_platform.core_platform.authorization.repository import grant_effects_allow

    assert grant_effects_allow(("ALLOW",))
    assert not grant_effects_allow(("ALLOW", "DENY"))
    assert not grant_effects_allow(())


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_it03_revision_comparison_and_coalesced_alerts(migration_database):
    from agent_platform.core_platform.authorization.governance_alerts import GovernanceAlerts
    from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
    from agent_platform.core_platform.authorization.simulation import (
        GrantSimulation,
        SimulationTarget,
    )

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        repository = GrantRepository(engine)
        simulation = GrantSimulation(engine, repository)
        target = SimulationTarget(principal_id=UUID(actor.user_id))
        before = await simulation.capture(SCOPE, actor, target)
        await repository.create(
            SCOPE,
            actor,
            GrantInput(
                subject_type="ROLE",
                subject_id="admin",
                resource_id=target.resource_id,
                resource_version=target.resource_version,
                effective_at=NOW - timedelta(days=1),
                effect="ALLOW",
                reason="FIXTURE",
            ),
        )
        after = await simulation.capture(SCOPE, actor, target)
        same = await simulation.compare(SCOPE, actor, after.id, after.id)
        diff = await simulation.compare(SCOPE, actor, before.id, after.id)
        assert same.comparison == "MATCH" and not same.reason_changed
        assert diff.reason_changed
        assert diff.baseline.reason == "GRANT_DENY"
        assert diff.candidate.reason == "GRANT_ALLOW"
        assert diff.candidate.revision > diff.baseline.revision
        with pytest.raises(DomainError, match="SIMULATION_NOT_AVAILABLE"):
            await simulation.compare(OTHER, actor, before.id, after.id)

        events = GovernanceAlerts(engine)
        triggers = (
            "repeated_denials",
            "broad_grant",
            "readiness_change",
            "projection_failure",
            "emergency_use",
        )
        async with engine.begin() as conn:
            for trigger in triggers:
                for _ in range(2):
                    await events.record(conn, SCOPE, trigger, NOW, uuid4())
        assert {item.trigger for item in await events.list(SCOPE, actor)} == set(triggers)
        assert len(await events.list(SCOPE, actor)) == 5
        assert await events.list(OTHER, actor) == []
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_alert_collector_uses_the_live_sources_and_exact_scope(migration_database):
    from agent_platform.core_platform.authorization.governance_alerts import GovernanceAlerts
    from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
    from agent_platform.core_platform.platform_services.identity.directory import (
        DirectoryRepository,
        ScopedDirectoryBinding,
    )

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine)
        alerts = GovernanceAlerts(engine)
        now = datetime.now(UTC)
        window = now.replace(second=0, microsecond=0) - timedelta(minutes=now.minute % 10)
        boundary = window - timedelta(minutes=10)
        hit = boundary - timedelta(seconds=1)
        for scope, count in ((SCOPE, 4), (OTHER, 5)):
            for _ in range(count):
                await seed_decision(engine, scope, hit)
        await alerts.collect(SCOPE, None)
        assert not await alerts.list(SCOPE, actor)

        fifth = await seed_decision(engine, SCOPE, boundary + timedelta(seconds=1))
        repository = GrantRepository(engine)
        await repository.create(
            SCOPE,
            actor,
            GrantInput(
                subject_type="ROLE",
                subject_id="viewer",
                resource_id="tool:customer.ticket.lookup",
                resource_version="v1",
                reason="FIXTURE",
                effect="ALLOW",
                effective_at=hit,
            ),
        )
        directory = ScopedDirectoryBinding(
            tenant=SCOPE.tenant_id,
            namespace="fixture",
            stream="enrolled",
            business_id=SCOPE.business_id,
            workspace_id=SCOPE.workspace_id,
            max_age_seconds=60,
        )
        async with engine.begin() as conn:
            await execute(
                conn,
                """INSERT INTO audit_records(tenant_id,business_id,workspace_id,actor,action,resource,details)
                    VALUES(:tenant_id,:business_id,:workspace_id,'fixture',
                        'authorization.readiness.clear','fixture','{"outcome":"accepted"}')""",
                **SCOPE.model_dump(),
            )
        directory_repository = DirectoryRepository(engine, max_age=timedelta(seconds=60))
        wrong_stream = directory.binding().model_copy(update={"stream": "foreign"})
        assert (
            await directory_repository.sync(wrong_stream, {})
        ).reason == "MEMBERSHIP_SCOPE_MISMATCH"
        await alerts.collect(SCOPE, directory)
        assert "projection_failure" not in {
            item.trigger for item in await alerts.list(SCOPE, actor)
        }
        assert (
            await directory_repository.sync(directory.binding(), {})
        ).reason == "MEMBERSHIP_SCOPE_MISMATCH"
        await asyncio.gather(alerts.collect(SCOPE, directory), alerts.collect(SCOPE, directory))
        items = await alerts.list(SCOPE, actor)
        assert len(items) == 4
        assert {item.trigger for item in items} == {
            "repeated_denials",
            "broad_grant",
            "readiness_change",
            "projection_failure",
        }
        repeated = next(item for item in items if item.trigger == "repeated_denials")
        assert repeated.correlation_id == fifth
        assert await alerts.list(OTHER, actor) == []
    finally:
        await engine.dispose()


def test_p4_alert_bucket_matches_utc_epoch_at_boundary():
    from datetime import timezone

    from agent_platform.core_platform.authorization.governance_alerts import alert_window_start

    start = NOW.replace(minute=10)
    assert alert_window_start(start - timedelta(microseconds=1)) == NOW
    assert alert_window_start(start) == start
    assert alert_window_start(start.astimezone(timezone(timedelta(hours=5, minutes=45)))) == start
