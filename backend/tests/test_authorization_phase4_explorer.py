"""Phase 4 explorer tests."""

import asyncio
from datetime import timedelta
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


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_p4_it01_scoped_cursor_export_and_legacy_backfill(migration_database):
    from agent_platform.core_platform.authorization.explorer import DecisionExplorer, ExplorerQuery

    await asyncio.to_thread(migrate, migration_database, "0090_application_tab_grants")
    engine = _engine(migration_database)
    try:
        actor = await seed_scope(engine, legacy=True)
        first = await seed_decision(engine, SCOPE, NOW)
        await seed_decision(engine, SCOPE.model_copy(update={"workspace_id": "unregistered"}), NOW)
        await asyncio.to_thread(migrate, migration_database, "head")
        second = await seed_decision(engine, SCOPE, NOW)
        third = await seed_decision(engine, SCOPE, NOW)
        foreign = await seed_decision(engine, OTHER, NOW)
        expired = await seed_decision(engine, SCOPE, NOW - timedelta(days=31))
        explorer = DecisionExplorer(engine, visibility_days=30, clock=lambda: NOW)
        page = await explorer.page(SCOPE, actor, ExplorerQuery(limit=2))
        assert [item.correlation_id for item in page.items] == [third, second]
        last = await explorer.page(SCOPE, actor, ExplorerQuery(cursor=page.cursor))
        assert [item.correlation_id for item in last.items] == [first]
        assert last.cursor is None
        for cid in (foreign, expired, uuid4()):
            with pytest.raises(DomainError, match="AUDIT_NOT_AVAILABLE"):
                await explorer.page(SCOPE, actor, ExplorerQuery(correlation_id=cid))
        for cursor in (page.cursor, uuid4()):
            with pytest.raises(DomainError, match="AUDIT_NOT_AVAILABLE"):
                await explorer.page(OTHER, actor, ExplorerQuery(cursor=cursor))
        async with engine.begin() as conn:
            await execute(conn, "SET LOCAL enable_seqscan=off")
            plan = await one(
                conn,
                """EXPLAIN (FORMAT JSON) SELECT id FROM authorization_decision_records
                    WHERE tenant_id=:tenant_id AND business_id=:business_id
                        AND workspace_id=:workspace_id AND created_at<=:at
                    ORDER BY created_at DESC,id DESC LIMIT 2""",
                **SCOPE.model_dump(),
                at=NOW,
            )
            assert "ix_authorization_decisions_scope_page" in repr(plan)
        result = await explorer.export(SCOPE, actor, ExplorerQuery(limit=2), "csv")
        assert str(first) not in result
        assert str(second) in result
        assert "private fixture" not in result
        assert "payload" not in result
        async with engine.connect() as conn:
            count = await one(
                conn,
                """SELECT count(*) AS n FROM audit_records WHERE tenant_id=:t
                   AND workspace_id='a' AND action='authorization.explorer.export'""",
                t=SCOPE.tenant_id,
            )
        assert count["n"] == 1
        await asyncio.to_thread(
            migrate, migration_database, "0090_application_tab_grants", "downgrade"
        )
        async with engine.connect() as conn:
            count = await one(conn, "SELECT count(*) AS n FROM authorization_decision_records")
        assert count["n"] == 6
    finally:
        await engine.dispose()


def test_p4_ut01_explorer_limits_are_bounded():
    from pydantic import ValidationError

    from agent_platform.core_platform.authorization.explorer import ExplorerQuery

    for limit in (0, 101):
        with pytest.raises(ValidationError):
            ExplorerQuery(limit=limit)
