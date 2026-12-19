"""Ownership checks for the customer-service runtime HTTP surfaces."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from fastapi import Request

from agent_platform.applications.platform_runtime.api.authorization import verify_runtime_owner
from agent_platform.core_platform.authorization.business_roles import has_workspace_action
from agent_platform.core_platform.platform_services.identity.access import Authenticated, Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resolve_scope,
    scope_predicate,
)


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


def workspace_operation(action: str, *required_actions: str) -> Callable[..., Awaitable[Principal]]:
    async def check(request: Request, user: Authenticated) -> Principal:
        missing = [code for code in (action, *required_actions) if not user.can(code)]
        if not missing:
            return user
        scope = request.state.business_scope
        if user.user_id and user.auth_source in {"local", "sso"} and user.tenant == scope.tenant_id:
            async with request.app.state.runtime.repository.engine.connect() as conn:
                for code in missing:
                    if not await has_workspace_action(conn, scope, UUID(user.user_id), code):
                        raise DomainError("insufficient_permission", 403)
                return user
        raise DomainError("insufficient_permission", 403)

    return check
