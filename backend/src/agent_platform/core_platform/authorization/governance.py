"""Shared authority and discovery budget for the internal governance surfaces."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.extension_contracts import BusinessScope

GovernanceOperation = Literal[
    "explorer.read",
    "explorer.export",
    "batch.preview",
    "batch.commit",
    "simulation.run",
    "emergency.request",
    "emergency.approve",
    "emergency.revoke",
    "emergency.review",
]


async def require_operator(
    conn: AsyncConnection,
    scope: BusinessScope,
    actor: Principal | None,
    operation: GovernanceOperation,
    unavailable: str,
    *,
    admin_only: bool = False,
) -> UUID:
    if (
        actor is None
        or not actor.user_id
        or not actor.session_id
        or actor.auth_source not in {"local", "sso"}
        or actor.tenant != scope.tenant_id
        or not scope.business_id
        or not scope.workspace_id
        or actor.business_id not in (None, scope.business_id)
        or actor.workspace_id not in (None, scope.workspace_id)
    ):
        raise DomainError(unavailable, 404)
    try:
        user = UUID(actor.user_id)
    except ValueError:
        raise DomainError(unavailable, 404) from None
    scoped_user = await one(
        conn,
        """SELECT projected_role(u.id,:business_id,:workspace_id) AS role FROM enterprise_users u
            JOIN tenant_workspaces w ON w.tenant_id=u.tenant_id
                AND w.business_id=:business_id AND w.workspace_id=:workspace_id
            JOIN tenant_businesses b ON b.tenant_id=w.tenant_id AND b.business_id=w.business_id
            WHERE u.id=:user AND u.tenant_id=:tenant_id AND u.enabled AND w.enabled AND b.enabled
            FOR SHARE OF u,w,b""",
        **scope.model_dump(),
        user=user,
    )
    if scoped_user is None or not scoped_user["role"]:
        raise DomainError(unavailable, 404)
    if scoped_user["role"] != "admin":
        if admin_only:
            raise DomainError(unavailable, 404)
        assignment = await one(
            conn,
            """SELECT 1 FROM authorization_governance_delegations
                WHERE tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
                    AND user_id=:user AND operation=:operation AND revoked_at IS NULL
                    AND expires_at>statement_timestamp()
                FOR SHARE""",
            **scope.model_dump(),
            user=user,
            operation=operation,
        )
        if assignment is None:
            raise DomainError(unavailable, 404)
    return user


def reserve_discovery(history: list[datetime], now: datetime) -> list[datetime] | None:
    """Return the bounded window after admitting one call, or signal exhaustion."""
    # Requests may reach the row lock out of timestamp order.
    effective_at = max(now, history[-1]) if history else now
    cutoff = effective_at - timedelta(seconds=60)
    remaining = [accepted_at for accepted_at in history if accepted_at > cutoff]
    if len(remaining) >= 30:
        return None
    return [*remaining, effective_at]


async def accept_discovery(
    conn: AsyncConnection, scope: BusinessScope, user: UUID, now: datetime | None = None
) -> None:
    params = {**scope.model_dump(), "user": user}
    await execute(
        conn,
        """INSERT INTO authorization_governance_rate (tenant_id,business_id,workspace_id,user_id)
           VALUES (:tenant_id,:business_id,:workspace_id,:user) ON CONFLICT DO NOTHING""",
        **params,
    )
    row = await one(
        conn,
        """SELECT accepted_at FROM authorization_governance_rate WHERE tenant_id=:tenant_id
            AND business_id=:business_id AND workspace_id=:workspace_id AND user_id=:user
            FOR UPDATE""",
        **params,
    )
    admission_time = now if now is not None else await conn.scalar(text("SELECT clock_timestamp()"))
    history = reserve_discovery(row["accepted_at"], admission_time)
    if history is None:
        raise DomainError("DISCOVERY_RATE_LIMITED", 429)
    await execute(
        conn,
        """UPDATE authorization_governance_rate SET accepted_at=:history WHERE tenant_id=:tenant_id
            AND business_id=:business_id AND workspace_id=:workspace_id AND user_id=:user""",
        **params,
        history=history,
    )


async def audit_operation(
    conn: AsyncConnection,
    scope: BusinessScope,
    actor: UUID,
    action: str,
    correlation: UUID,
    outcome: str,
) -> None:
    token = bind_scope(scope)
    try:
        await audit(
            conn, scope.tenant_id, f"enterprise:{actor}", action, correlation, outcome=outcome
        )
    finally:
        reset_scope(token)
