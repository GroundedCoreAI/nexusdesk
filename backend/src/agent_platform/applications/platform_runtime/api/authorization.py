"""Ownership checks shared by the platform-runtime HTTP surface.

These helpers used to live in the customer-service package, which forced the
platform surface to import a business module. They only depend on Core Platform
ports, so they belong next to the routes that use them.
"""

from uuid import uuid4

from fastapi import Request

from agent_platform.core_platform.authorization.bindings import check_row_owner, identity_for
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
)


def runtime_identity(request: Request, user: Principal):
    return identity_for(user, persisted_scope(user.tenant, request.state.business_scope))


async def verify_runtime_owner(
    request: Request, tenant: str, row: dict, *, shared_conversation: bool = False
) -> None:
    user = getattr(request.state, "principal", None)
    if row.get("authorization_owner_id") is None:
        if shared_conversation and row.get("source") != "playground":
            return
        if user is None and not shared_conversation:
            return
    scope = persisted_scope(tenant, request.state.business_scope)
    identity = identity_for(user, scope) if user else None
    try:
        if shared_conversation and row.get("authorization_owner_id") is None:
            raise DomainError("OWNER_UNRESOLVED", 403)
        check_row_owner(identity, row)
    except DomainError as exc:
        await request.app.state.runtime.repository.authorization_ledger.record(
            principal_id=identity.principal_id if identity else None,
            tenant_id=scope.tenant_id,
            business_id=scope.business_id,
            workspace_id=scope.workspace_id,
            resource="runtime:conversation" if shared_conversation else "runtime:run",
            action="ACCESS",
            correlation_id=uuid4(),
            reason_code=exc.code,
        )
        raise


async def verify_observation(request: Request, user: Principal, row: dict) -> None:
    """Allow audited machine replay only on the inspector's read routes."""
    identity = runtime_identity(request, user)
    if (
        identity
        and user.can("audit.read")
        and row.get("authorization_owner_id") is None
        and row["config"].get("service_actor")
        and row["tenant_id"] == identity.tenant_id
        and row["business_id"] == identity.business_id
        and row["workspace_id"] == identity.workspace_id
    ):
        await request.app.state.runtime.repository.authorization_ledger.record(
            principal_id=identity.principal_id,
            tenant_id=identity.tenant_id,
            business_id=identity.business_id,
            workspace_id=identity.workspace_id,
            resource="runtime:run",
            action="ACCESS",
            correlation_id=uuid4(),
            reason_code="MACHINE_RUN_AUDIT",
            allowed=True,
            grant_comparison={
                "run_id": str(row["id"]),
                "view": request.url.path.rsplit("/", 1)[-1],
            },
        )
        return
    await verify_runtime_owner(request, user.tenant, row)


__all__ = ["runtime_identity", "verify_runtime_owner"]
