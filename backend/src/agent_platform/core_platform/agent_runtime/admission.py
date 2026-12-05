"""Runtime admission services assembled by the application composition root."""

from agent_platform.core_platform.authorization.bindings import check_row_owner, identity_for
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    scope_predicate,
)
from agent_platform.extension_contracts import BusinessScope

from .schemas import RunRequest


class RuntimeAdmission:
    """Submit legacy application requests without exposing platform services."""

    def __init__(
        self,
        engine: object,
        repository: object,
        agents: object,
        settings: object,
        snapshot: dict[str, object],
    ) -> None:
        self.engine = engine
        self.repository = repository
        self.agents = agents
        self.settings = settings
        self.snapshot = snapshot

    async def submit(
        self,
        tenant: str,
        body: RunRequest,
        scope: BusinessScope | None = None,
        *,
        principal: Principal | None = None,
    ) -> object:
        resolved_scope = persisted_scope(tenant, scope)
        scope_sql, scope_params = scope_predicate(resolved_scope)
        try:
            identity = identity_for(principal, resolved_scope) if principal else None
            async with self.engine.begin() as connection:
                await execute(connection, "SELECT pg_advisory_xact_lock(71432019)")
                conversation = await one(
                    connection,
                    """SELECT tenant_id,business_id,workspace_id,authorization_owner_id,agent_id,agent_version
                    FROM runtime_conversations
                    WHERE tenant_id=:t AND """
                    + scope_sql
                    + " AND external_id=:key",
                    t=tenant,
                    **scope_params,
                    key=body.conversation_id,
                )
                if conversation:
                    check_row_owner(identity, conversation)
                snapshot = dict(self.snapshot)
                if conversation and conversation["agent_id"]:
                    snapshot["agent"] = await self.agents.snapshot(
                        tenant,
                        conversation["agent_id"],
                        connection,
                        version=conversation["agent_version"],
                    )
                elif self.settings.model_backend == "unconfigured":
                    raise DomainError("model_not_configured", 409)
                return await self.repository.submit(
                    tenant,
                    body,
                    snapshot,
                    self.settings.queue_capacity,
                    self.settings.tenant_capacity,
                    self.settings.queue_timeout_seconds,
                    scope=resolved_scope,
                    connection=connection,
                    identity=identity,
                )
        except DomainError as exc:
            await self.repository.record_submission_denial(
                resolved_scope, principal.user_id if principal else None, exc.code
            )
            raise
