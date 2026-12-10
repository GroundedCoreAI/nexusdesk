"""Ownership checks for the customer-service runtime HTTP surfaces."""

from uuid import UUID

from fastapi import Request

from agent_platform.applications.platform_runtime.api.authorization import verify_runtime_owner
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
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
