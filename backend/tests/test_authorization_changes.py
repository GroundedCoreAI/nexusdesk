import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from authorization_phase4_fixtures import SCOPE, seed_scope
from test_authorization_phase_0 import _engine
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate

from agent_platform.applications.customer_service.authorization_audit_routes import (
    _CHANGES,
    MEMBERS,
    RESOURCES,
    ROLES,
)
from agent_platform.core_platform.platform_services.persistence.store import execute, one

migration_database = _migration_database


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_audit_scope_projection_and_aggregate(migration_database: str) -> None:
    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        user = await seed_scope(engine)
        now = datetime.now(UTC)
        async with engine.begin() as conn:
            target = str(uuid4())
            for workspace, action, outcome in [
                ("a", "member.created", "committed"),
                ("a", "authorization.role.create", "committed"),
                ("b", "member.created", "committed"),
                ("a", "authorization.grant.create", "rejected"),
                ("a", "unknown", "committed"),
                ("a", "authorization.role.batch", "committed"),
                ("a", "authorization.department.transfer", "committed"),
            ]:
                await execute(
                    conn,
                    """INSERT INTO audit_records
                (tenant_id,business_id,workspace_id,actor,resource,action,details)
                VALUES(:tenant,:business,:workspace,:actor,:resource,:action,cast(:details as jsonb))""",
                    tenant=user.tenant,
                    business=SCOPE.business_id,
                    workspace=workspace,
                    actor="enterprise:" + user.user_id,
                    resource=user.user_id,
                    action=action,
                    details=json.dumps(
                        {
                            "outcome": outcome,
                            "private_value": "redact_me",
                            "effect": {"private_value": "redact_me"},
                            "added": [{"private_value": "redact_me"}],
                            "before": [{"private_value": "redact_me"}],
                            "member_ids": [target, str(uuid4())]
                            if action.endswith("batch")
                            else [],
                            "affected_ids": [target] if action.endswith("transfer") else [],
                        }
                    ),
                )
            await execute(
                conn,
                """INSERT INTO audit_records
                (tenant_id,business_id,workspace_id,actor,resource,action,details)
                VALUES(:tenant_id,:business_id,:workspace_id,'Fixture','redact_me',
                    'authorization.grant.create','{"workspace_id":"b"}')""",
                **SCOPE.model_dump(),
            )
            params = dict(
                **SCOPE.model_dump(),
                start=now - timedelta(days=1),
                end_time=now + timedelta(days=1),
                members=MEMBERS,
                roles=ROLES,
                actions=MEMBERS + ROLES + RESOURCES,
                category="",
                operation="",
                actor="fixture",
                target="",
                size=1,
                skip=0,
            )
            result = await one(conn, _CHANGES, **params, member="")
            assert result["total"] == 4 and len(result["items"]) == 1
            assert result["roles"] == 1 and result["members"] == 3
            assert result["total"] == sum(result[k] for k in ("members", "roles", "resources"))
            first = await one(conn, _CHANGES, **params, member=target)
            second = await one(conn, _CHANGES, **(params | {"skip": 1}), member=target)
            assert first["total"] == second["total"] == 2
            transfer, batch = first["items"][0], second["items"][0]
            assert transfer["created_at"] == batch["created_at"]
            assert transfer["id"] > batch["id"]
            assert batch["delta"]["count"] == "2"
            assert "redact_me" not in str([transfer, batch])
            end = datetime.fromisoformat(transfer["created_at"])
            excluded = await one(conn, _CHANGES, **(params | {"end_time": end}), member="")
            assert excluded["total"] == 0
            individual = await one(conn, _CHANGES, **params, member=user.user_id)
            assert individual["total"] == 1
            assert individual["items"][0]["target"] == "Fixture"
            assert "redact_me" not in str(individual)
            assert result["complete"]
            await execute(
                conn,
                """INSERT INTO audit_records(tenant_id,business_id,workspace_id,actor,resource,action,details,created_at)
                VALUES(:tenant_id,:business_id,:workspace_id,'legacy','unverified','member.created','{}',now()-interval '1 hour')""",
                **SCOPE.model_dump(),
            )
            partial = await one(conn, _CHANGES, **params, member="")
            assert not partial["complete"] and partial["items"] == result["items"]
    finally:
        await engine.dispose()


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_decision_read_and_export_are_independent(migration_database: str) -> None:
    import csv
    import io
    from dataclasses import replace

    from authorization_phase4_fixtures import NOW, OTHER, seed_decision

    from agent_platform.core_platform.authorization.explorer import DecisionExplorer, ExplorerQuery
    from agent_platform.core_platform.platform_services.persistence.store import DomainError

    await asyncio.to_thread(migrate, migration_database, "head")
    engine = _engine(migration_database)
    try:
        admin = await seed_scope(engine)
        uid = uuid4()
        viewer = replace(admin, user_id=str(uid), role="viewer")
        async with engine.begin() as conn:
            params = dict(**SCOPE.model_dump(), uid=uid)
            await execute(
                conn,
                """INSERT INTO enterprise_users(id,tenant_id,name)
                           VALUES(:uid,:tenant_id,'Verifier')""",
                **params,
            )
            await execute(
                conn,
                """SELECT assign_builtin_role(:uid,'viewer',:business_id,:workspace_id)""",
                **params,
            )
            await execute(
                conn,
                """INSERT INTO authorization_governance_delegations
                (tenant_id,business_id,workspace_id,user_id,operation,expires_at)
                VALUES(:tenant_id,:business_id,:workspace_id,:uid,'explorer.read',now()+interval '1 day')""",
                **params,
            )
        visible = await seed_decision(engine, SCOPE, NOW)
        foreign = await seed_decision(engine, OTHER, NOW)
        explorer = DecisionExplorer(engine, clock=lambda: NOW)
        query = ExplorerQuery(correlation_id=visible)
        page = await explorer.page(SCOPE, viewer, query)
        assert len(page.items) == 1 and page.items[0].reason_code == "GRANT_DENY"
        assert await explorer.export(SCOPE, admin, query, "json") == page.model_dump_json()
        csv_body = await explorer.export(SCOPE, admin, query, "csv")
        assert list(csv.DictReader(io.StringIO(csv_body))) == [
            {k: v or "" for k, v in page.items[0].model_dump(mode="json").items()}
        ]
        assert "private fixture" not in page.model_dump_json() + csv_body
        for output in ("json", "csv"):
            with pytest.raises(DomainError, match="AUDIT_NOT_AVAILABLE"):
                await explorer.export(SCOPE, viewer, query, output)
            with pytest.raises(DomainError, match="AUDIT_NOT_AVAILABLE"):
                await explorer.export(SCOPE, admin, ExplorerQuery(correlation_id=foreign), output)
    finally:
        await engine.dispose()
