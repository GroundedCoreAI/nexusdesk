"""Unified tenant and workspace roles, catalogs and change invalidation."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.identity.permissions import (
    ROLE_PERMISSIONS,
    WORKSPACE_ACTIONS,
)
from agent_platform.core_platform.platform_services.persistence.store import execute, many, one
from agent_platform.extension_contracts import BusinessScope

SCOPE = "tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id"


async def catalog(conn: AsyncConnection, scope: BusinessScope) -> list[dict]:
    roles = await many(
        conn,
        """SELECT id,name,coalesce(code,id::text) AS code,code IS NOT NULL AS builtin,
        code IS NOT NULL AS is_protected,scope_type,retired_at,retired_at IS NOT NULL AS retired,
        ARRAY(SELECT a.action_code FROM role_actions a WHERE a.role_id=b.id AND a.business_id=b.business_id AND a.workspace_id=b.workspace_id ORDER BY 1) AS actions,
        ARRAY(SELECT m.user_id FROM effective_role_memberships m
          JOIN enterprise_users u ON u.id=m.user_id AND u.tenant_id=b.tenant_id
          WHERE m.role_id=b.id AND m.business_id=b.business_id AND m.workspace_id=b.workspace_id AND b.retired_at IS NULL ORDER BY lower(u.name),u.id) AS member_ids
        FROM workspace_roles b WHERE tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
        ORDER BY retired_at NULLS FIRST,b.code NULLS LAST,lower(name),id""",
        **scope.model_dump(),
    )
    for role in roles:
        if role["builtin"]:
            role["actions"] = sorted(ROLE_PERMISSIONS[role["code"]])
    return roles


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


async def has_workspace_action(
    conn: AsyncConnection, scope: BusinessScope, user_id: UUID, action: str
) -> bool:
    if action not in WORKSPACE_ACTIONS or not scope.business_id or not scope.workspace_id:
        return False
    return bool(
        await one(
            conn,
            """SELECT 1 FROM roles r
           JOIN role_actions a ON a.role_id=r.id
           JOIN role_memberships m ON m.role_id=r.id
           JOIN enterprise_users u ON u.id=m.user_id AND u.tenant_id=r.tenant_id
           WHERE r.tenant_id=:tenant_id AND a.business_id=:business_id AND m.business_id=a.business_id
           AND a.workspace_id=:workspace_id AND m.workspace_id=a.workspace_id AND r.retired_at IS NULL
           AND u.enabled AND m.user_id=:user AND a.action_code=:action
           LIMIT 1""",
            **scope.model_dump(),
            user=user_id,
            action=action,
        )
    )
