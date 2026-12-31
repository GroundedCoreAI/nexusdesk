"""Synthetic governance fixtures. Each PostgreSQL case owns its database."""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncEngine
from test_execution_migration import migration_database as _migration_database

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    execute,
)
from agent_platform.extension_contracts import BusinessScope

migration_database = _migration_database
SCOPE = BusinessScope(tenant_id="phase-four", business_id="customer-service", workspace_id="a")
OTHER = SCOPE.model_copy(update={"workspace_id": "b"})
NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)


async def seed_scope(engine: AsyncEngine, *, legacy: bool = False) -> Principal:
    user = uuid4()
    async with engine.begin() as conn:
        await execute(
            conn,
            "INSERT INTO enterprise_users(id,tenant_id,name) VALUES(:u,:t,'Fixture')",
            u=user,
            t=SCOPE.tenant_id,
        )
        if legacy:
            await execute(conn, "UPDATE enterprise_users SET role='admin' WHERE id=:uid", uid=user)
        else:
            await execute(conn, "SELECT assign_builtin_role(:u,'admin')", u=user)
        await execute(
            conn,
            """INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix)
               VALUES(:t,:b,'Fixture','/')""",
            t=SCOPE.tenant_id,
            b=SCOPE.business_id,
        )
        await execute(
            conn,
            """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
               VALUES (:t,:b,'a','A'),(:t,:b,'b','B')""",
            t=SCOPE.tenant_id,
            b=SCOPE.business_id,
        )
    return Principal(
        SCOPE.tenant_id,
        "admin",
        "fixture",
        user_id=str(user),
        auth_source="local",
        session_id=str(uuid4()),
    )


async def seed_decision(engine: AsyncEngine, scope: BusinessScope, when: datetime) -> UUID:
    correlation = uuid4()
    async with engine.begin() as conn:
        await execute(
            conn,
            """INSERT INTO authorization_decision_records (tenant_id,correlation_id,decision,created_at)
               VALUES (:t,:cid,CAST(:doc AS jsonb),:at)""",
            t=scope.tenant_id,
            cid=correlation,
            at=when,
            doc=json.dumps(
                {
                    **scope.model_dump(),
                    "resource": "tool:customer.ticket.lookup",
                    "decision": "deny",
                    "reason_code": "GRANT_DENY",
                    "payload": "private fixture",
                    "prompt": "private fixture",
                }
            ),
        )
    return correlation


def governance_runtime(engine):
    from types import SimpleNamespace as Obj

    sandbox = Obj(approved_actor=lambda scope, actor: False)
    return Obj(
        repository=Obj(engine=engine),
        ui_extensions=Obj(list=list),
        groups=Obj(business=Obj(skill_sandbox=sandbox)),
    )
