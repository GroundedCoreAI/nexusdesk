"""Runtime admission services assembled by the application composition root."""

from collections.abc import Awaitable, Callable, Mapping
from time import monotonic
from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.bindings import check_row_owner, identity_for
from agent_platform.core_platform.authorization.personal_assistant import validate_session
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

from .schemas import (
    AssistantProfileRef,
    RunRequest,
    assistant_profile_fingerprint,
    skill_query_fingerprint,
)


class ProfileAdmissionDenied(DomainError):
    def __init__(self, code: str, status: int, revision: int) -> None:
        super().__init__(code, status)
        self.revision = revision


class ProfileAdmission(Protocol):
    async def select(
        self,
        connection: AsyncConnection,
        principal: Principal | None,
        scope: BusinessScope | None,
        profile: AssistantProfileRef,
        *,
        resource_query: str = "",
    ) -> tuple[dict[str, object], int]: ...

    async def record(
        self,
        principal: Principal | None,
        scope: BusinessScope | None,
        action: str,
        reason: str,
        *,
        profile: AssistantProfileRef | None = None,
        run: Mapping[str, object] | None = None,
        revision: int | None = None,
        started: float | None = None,
        connection: AsyncConnection | None = None,
    ) -> None: ...

    async def discover(
        self,
        principal: Principal,
        scope: BusinessScope | None,
        page: int,
        page_size: int,
    ) -> dict[str, object]: ...


class RuntimeAdmission:
    """Submit legacy application requests without exposing platform services."""

    def __init__(
        self,
        engine: object,
        repository: object,
        agents: object,
        settings: object,
        snapshot: dict[str, object],
        *,
        profiles: ProfileAdmission | None = None,
        resolve_skill: Callable[[AsyncConnection, BusinessScope, int], Awaitable[tuple[str, UUID]]]
        | None = None,
    ) -> None:
        self.engine = engine
        self.repository = repository
        self.agents = agents
        self.settings = settings
        self.snapshot = snapshot
        self.profiles = profiles
        self.resolve_skill = resolve_skill

    async def discover_profiles(
        self, principal: Principal, scope: BusinessScope | None, page: int, page_size: int
    ) -> dict[str, object]:
        if self.profiles is None:
            raise DomainError("PROFILE_DENY", 404)
        return await self.profiles.discover(principal, scope, page, page_size)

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
        profiles = self.profiles
        started = monotonic() if body.profile is not None else None
        skill_version = body.query_skill_version
        if skill_version is not None and (
            body.profile is None
            or scope is None
            or not scope.workspace_id
            or self.resolve_skill is None
        ):
            raise DomainError("SKILL_NOT_READY", 404)
        if body.profile is not None and profiles is None:
            raise DomainError("PROFILE_DENY", 404)
        try:
            identity = identity_for(principal, resolved_scope) if principal else None
            async with self.engine.begin() as connection:
                await execute(connection, "SELECT pg_advisory_xact_lock(71432019)")
                selected = None
                if body.profile is not None and profiles is not None:
                    selected = await profiles.select(
                        connection, principal, scope, body.profile, resource_query=body.message
                    )
                conversation = await one(
                    connection,
                    """SELECT tenant_id,business_id,workspace_id,authorization_owner_id,agent_id,agent_version,channel,external_id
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
                    await validate_session(connection, self.settings, identity, conversation)
                snapshot = dict(self.snapshot)
                if principal and principal.auth_source in {"service_token", "service_credential"}:
                    snapshot["service_actor"] = f"{principal.auth_source}:{principal.actor}"
                if selected is not None:
                    if conversation and conversation["agent_id"]:
                        raise DomainError("PROFILE_DENY", 404)
                    snapshot["agent"], revision = selected
                    snapshot["assistant_profile"] = True
                    snapshot["fingerprint"] = assistant_profile_fingerprint(snapshot["fingerprint"])
                elif conversation and conversation["agent_id"]:
                    snapshot["agent"] = await self.agents.snapshot(
                        tenant,
                        conversation["agent_id"],
                        connection,
                        version=conversation["agent_version"],
                        **(
                            {"resource_query": body.message, "resource_identity": identity}
                            if conversation.get("channel") in {"workspace", "console"}
                            else {}
                        ),
                    )
                elif self.settings.model_backend == "unconfigured":
                    raise DomainError("model_not_configured", 409)
                if skill_version is not None:
                    agent = snapshot["agent"]
                    tool_name, release_id = await self.resolve_skill(
                        connection, scope, skill_version
                    )
                    if tool_name not in agent["config"]["tool_names"]:
                        raise DomainError("SKILL_NOT_READY", 404)
                    snapshot["query_skill_version"] = skill_version
                    snapshot["query_skill_tool"] = tool_name
                    snapshot["query_skill_release"] = str(release_id)
                    snapshot["fingerprint"] = skill_query_fingerprint(snapshot["fingerprint"])
                row = await self.repository.submit(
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
                if selected is not None and profiles is not None:
                    await profiles.record(
                        principal,
                        scope,
                        "ADMIT",
                        "AUTHORIZED",
                        profile=body.profile,
                        run=row,
                        revision=revision,
                        started=started,
                        connection=connection,
                    )
                return row
        except DomainError as exc:
            if (
                body.profile is not None
                and profiles is not None
                and exc.code != "LEDGER_WRITE_FAILED"
            ):
                await profiles.record(
                    principal,
                    scope,
                    "ADMIT",
                    exc.code,
                    profile=body.profile,
                    started=started,
                    revision=exc.revision if isinstance(exc, ProfileAdmissionDenied) else None,
                )
                if exc.code.startswith("PROFILE_SHADOW_"):
                    raise DomainError("PROFILE_DENY", 404) from None
            await self.repository.record_submission_denial(
                resolved_scope, principal.user_id if principal else None, exc.code
            )
            raise
