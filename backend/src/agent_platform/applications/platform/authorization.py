"""Ownership checks for the customer-service runtime HTTP surfaces."""

from uuid import UUID, uuid4

from fastapi import Request

from agent_platform.core_platform.authorization.bindings import check_row_owner, identity_for
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resolve_scope,
    scope_predicate,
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


async def verify_conversation_access(
    request: Request, user: Principal, conversation_id: UUID
) -> None:
    await _verify_conversation_resource(request, user, conversation_id)


async def verify_handoff_access(request: Request, user: Principal, handoff_id: UUID) -> None:
    await _verify_conversation_resource(request, user, handoff_id, handoff=True)


async def _verify_conversation_resource(
    request: Request, user: Principal, resource_id: UUID, *, handoff: bool = False
) -> None:
    scope = resolve_scope(user.tenant, request.state.business_scope)
    scope_sql, scope_params = scope_predicate(scope, "c")
    if handoff:
        resource_sql = "JOIN handoffs h ON h.conversation_id=c.id WHERE h.id=:id"
    else:
        resource_sql = "WHERE c.id=:id"
    repository = request.app.state.runtime.repository
    async with repository.engine.connect() as connection:
        row = required(
            await one(
                connection,
                """SELECT c.authorization_owner_id,c.tenant_id,c.business_id,c.workspace_id,c.source
                FROM runtime_conversations c """
                + resource_sql
                + " AND c.tenant_id=:tenant AND "
                + scope_sql,
                id=resource_id,
                tenant=user.tenant,
                **scope_params,
            ),
            "handoff_not_found" if handoff else "not_found",
        )
    await verify_runtime_owner(request, user.tenant, row, shared_conversation=True)
