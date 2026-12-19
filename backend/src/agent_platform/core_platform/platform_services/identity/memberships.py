"""Resolve human access from live memberships independently of account metadata."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    DEFAULT_BUSINESS_ID,
)
from agent_platform.extension_contracts import BusinessScope

from .permissions import ROLE_NAMES, WORKSPACE_ACTIONS, permissions_for


async def lock_memberships(
    conn: AsyncConnection, tenant: str, *, actor: str | None = None, permission: str | None = None
) -> None:
    """Serialize account edits, role changes and recovery before locking individual users."""
    await execute(
        conn,
        "SELECT pg_advisory_xact_lock(hashtextextended(:tenant_id,0))",
        tenant_id=tenant,
    )
    if actor and actor.startswith("enterprise:") and permission:
        # An account may lose its tenant assignment while queued for the lock.
        _, actions = await live_access(conn, tenant, UUID(actor.removeprefix("enterprise:")))
        if permission not in actions:
            raise DomainError("insufficient_permission", 403)


async def invalidate_account_access(conn: AsyncConnection, tenant: str) -> None:
    """A tenant-wide legacy edit can change decisions in every workspace."""
    await execute(
        conn,
        """INSERT INTO tenant_authorization_revisions(tenant_id, revision)
           VALUES (:tenant,1) ON CONFLICT (tenant_id) DO UPDATE
           SET revision=tenant_authorization_revisions.revision+1""",
        tenant=tenant,
    )
    await execute(
        conn,
        """INSERT INTO knowledge_acl_revisions(tenant_id,business_id,workspace_id,revision)
           SELECT tenant_id,business_id,workspace_id,1 FROM tenant_workspaces
           WHERE tenant_id=:tenant ORDER BY business_id,workspace_id
           ON CONFLICT (tenant_id,business_id,workspace_id) DO UPDATE
           SET revision=knowledge_acl_revisions.revision+1""",
        tenant=tenant,
    )


async def eligible_workspaces(conn: AsyncConnection, tenant: str, user_id: UUID) -> list[dict]:
    return await many(
        conn,
        """SELECT DISTINCT w.business_id,w.workspace_id,w.name
           FROM effective_role_memberships m
           JOIN enterprise_users u ON u.id=m.user_id AND u.tenant_id=m.tenant_id AND u.enabled
           JOIN tenant_workspaces w ON w.tenant_id=m.tenant_id AND w.business_id=m.business_id
             AND w.workspace_id=m.workspace_id AND w.enabled
           JOIN tenant_businesses b ON b.tenant_id=w.tenant_id AND b.business_id=w.business_id
             AND b.enabled
           WHERE m.tenant_id=:tenant AND m.user_id=:uid
           ORDER BY w.business_id,w.workspace_id""",
        tenant=tenant,
        uid=user_id,
    )


async def active_admin_exists(conn: AsyncConnection, tenant: str) -> bool:
    return bool(
        await one(
            conn,
            """SELECT 1 FROM enterprise_users u
               JOIN role_memberships m ON m.user_id=u.id
               JOIN roles r ON r.id=m.role_id AND r.tenant_id=u.tenant_id
               WHERE u.tenant_id=:tenant AND u.enabled AND r.retired_at IS NULL
               AND r.builtin AND r.code='admin' AND m.business_id='*' AND m.workspace_id='*'
               AND (
                EXISTS (SELECT FROM local_admin_credentials a
                        WHERE a.user_id=u.id AND a.tenant_id=u.tenant_id)
                OR EXISTS (SELECT FROM enterprise_identities i
                           JOIN enterprise_providers p ON p.tenant_id=i.tenant_id
                             AND i.source='provider:'||p.id::text AND p.enabled AND p.workbench
                           WHERE i.user_id=u.id AND i.tenant_id=u.tenant_id)
               )
               LIMIT 1""",
            tenant=tenant,
        )
    )


async def live_access(
    conn: AsyncConnection, tenant: str, user_id: UUID, scope: BusinessScope | None = None
) -> tuple[str | None, frozenset[str]]:
    """Return a compatibility label and the complete set of verified actions."""
    if scope and scope.tenant_id != tenant:
        return None, frozenset()
    if not scope or not scope.workspace_id:
        # Before workspace selection a label can identify the account, but local
        # actions must never escape the scope of the corresponding assignment.
        account = await one(
            conn,
            """SELECT projected_role(u.id) AS role, r.code AS tenant_code
               FROM enterprise_users u
               LEFT JOIN role_memberships m ON m.user_id=u.id
                   AND m.business_id='*' AND m.workspace_id='*'
               LEFT JOIN roles r ON r.id=m.role_id AND r.tenant_id=u.tenant_id
                   AND r.builtin AND r.retired_at IS NULL
               WHERE u.tenant_id=:tenant AND u.id=:uid AND u.enabled""",
            tenant=tenant,
            uid=user_id,
        )
        if not account or not account["role"]:
            return None, frozenset()
        return account["role"], permissions_for(account["tenant_code"])
    rows = await many(
        conn,
        """SELECT CASE WHEN r.builtin THEN r.code END AS code, a.action_code
           FROM effective_role_memberships m
           JOIN roles r ON r.id=m.role_id AND r.tenant_id=m.tenant_id
           JOIN tenant_workspaces w ON w.tenant_id=m.tenant_id AND w.business_id=m.business_id
             AND w.workspace_id=m.workspace_id AND w.enabled
           JOIN tenant_businesses b ON b.tenant_id=w.tenant_id AND b.business_id=w.business_id
             AND b.enabled
           JOIN enterprise_users u ON u.id=m.user_id AND u.tenant_id=m.tenant_id
           LEFT JOIN role_actions a ON a.role_id=r.id AND NOT r.builtin
             AND a.workspace_id=m.workspace_id AND a.business_id=m.business_id
           WHERE m.tenant_id=:tenant AND u.id=:uid AND u.enabled AND r.retired_at IS NULL
             AND m.business_id=:business AND m.workspace_id=:workspace""",
        tenant=tenant,
        uid=user_id,
        business=scope.business_id or DEFAULT_BUSINESS_ID,
        workspace=scope.workspace_id,
    )
    if not rows:
        return None, frozenset()
    codes = {row["code"] for row in rows}
    label = next((code for code in ROLE_NAMES if code in codes), "custom")
    actions = WORKSPACE_ACTIONS.intersection(row["action_code"] for row in rows)
    return label, actions.union(*(permissions_for(code) for code in codes))
