"""Live, workspace-scoped business-role subjects for resource policy."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import execute, many, one
from agent_platform.extension_contracts import BusinessScope

SCOPE = "tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id"


async def active_role(conn: AsyncConnection, scope: BusinessScope, role_id: str) -> bool:
    try:
        identifier = UUID(role_id)
    except ValueError:
        return False
    return bool(
        await one(
            conn,
            f"SELECT id FROM business_roles WHERE {SCOPE} AND id=:id AND retired_at IS NULL",
            id=identifier,
            **scope.model_dump(),
        )
    )


async def active_roles(
    conn: AsyncConnection, scope: BusinessScope, user_id: UUID
) -> frozenset[UUID]:
    rows = await many(
        conn,
        """SELECT b.id FROM business_roles b JOIN business_role_members m ON m.role_id=b.id
           WHERE b.tenant_id=:tenant_id AND b.business_id=:business_id
             AND b.workspace_id=:workspace_id AND b.retired_at IS NULL AND m.user_id=:user_id""",
        user_id=user_id,
        **scope.model_dump(),
    )
    return frozenset(row["id"] for row in rows)


async def invalidate_membership(conn: AsyncConnection, scope: BusinessScope) -> None:
    await execute(
        conn,
        """INSERT INTO knowledge_acl_revisions (tenant_id,business_id,workspace_id,revision)
           VALUES (:tenant_id,:business_id,:workspace_id,1)
           ON CONFLICT (tenant_id,business_id,workspace_id) DO UPDATE
           SET revision=knowledge_acl_revisions.revision+1""",
        **scope.model_dump(),
    )
    await execute(
        conn,
        """INSERT INTO tenant_authorization_revisions (tenant_id,revision)
           VALUES (:tenant_id,1) ON CONFLICT (tenant_id) DO UPDATE
           SET revision=tenant_authorization_revisions.revision+1""",
        tenant_id=scope.tenant_id,
    )
