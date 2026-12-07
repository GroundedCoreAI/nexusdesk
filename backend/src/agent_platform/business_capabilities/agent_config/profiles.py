"""Published Assistant/Profile discovery and run authorization."""

from collections.abc import Mapping
from datetime import UTC, datetime
from time import monotonic
from typing import Any
from uuid import UUID, uuid4

from asyncpg import PostgresError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.agent_runtime.admission import ProfileAdmissionDenied
from agent_platform.core_platform.agent_runtime.schemas import AssistantProfileRef
from agent_platform.core_platform.authorization.bindings import (
    RunBinding,
    RunIdentity,
    identity_for,
)
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.tool_gateway.registry import PUBLISHED_DATABASE_TOOLS
from agent_platform.extension_contracts import BusinessScope

from .service import AgentService

# Legacy ReAct publishes can predate the engine field. The Agent Config parser
# also interprets those snapshots as ReAct.
_PUBLISHED_PROFILES = f"""
    FROM agents a
    JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
    JOIN gateway_profiles m ON m.id::text=v.config->>'model_profile_id'
        AND m.tenant_id=a.tenant_id AND m.enabled AND NOT m.archived
    JOIN gateway_profile_versions mv ON mv.profile_id=m.id
        AND mv.version::text=v.config->>'model_profile_version'
    WHERE a.tenant_id=:tenant_id AND a.business_id=:business_id AND a.workspace_id=:workspace_id
      AND NOT a.archived AND COALESCE(v.config #>> '{{engine,engine_id}}', 'react')='react'
      AND NOT EXISTS (
          SELECT 1
          FROM jsonb_array_elements_text(COALESCE(v.config->'tool_names', '[]')) AS required(name)
          WHERE NOT (required.name=ANY(CAST(:local_tools AS text[])))
          AND NOT EXISTS (
              SELECT 1 {PUBLISHED_DATABASE_TOOLS}
              AND t.tenant_id=a.tenant_id AND t.name=required.name
          )
      )
"""
_RUN_ROLES = frozenset({"admin", "operator"})
_STORE_FAILURES = (SQLAlchemyError, PostgresError, OSError, TimeoutError)


class AssistantProfiles:
    def __init__(self, engine: AsyncEngine, settings: Settings, agents: AgentService) -> None:
        self.engine = engine
        self.settings = settings
        self.agents = agents

    def _in_scope(self, scope: BusinessScope | None) -> bool:
        return bool(scope and scope.workspace_id and scope == self.settings.assistant_profile_scope)

    def _request_identity(
        self, principal: Principal | None, scope: BusinessScope | None
    ) -> RunIdentity:
        if self.settings.assistant_profile_mode == "off" or not self._in_scope(scope):
            raise DomainError("PROFILE_DENY", 404)
        identity = identity_for(principal, scope) if principal is not None and scope else None
        if identity is None or identity.role not in _RUN_ROLES:
            raise DomainError("PROFILE_DENY", 404)
        return identity

    async def _check_user(self, connection: AsyncConnection, identity: RunIdentity) -> None:
        try:
            user_id = UUID(identity.principal_id)
        except ValueError:
            raise DomainError("PROFILE_DENY", 404) from None
        user = await one(
            connection,
            """SELECT u.role FROM enterprise_users u
               JOIN tenant_businesses b ON b.tenant_id=u.tenant_id AND b.business_id=:business
               JOIN tenant_workspaces w ON w.tenant_id=b.tenant_id
                   AND w.business_id=b.business_id AND w.workspace_id=:workspace
               WHERE u.tenant_id=:tenant AND u.id=:user_id
                   AND u.enabled AND b.enabled AND w.enabled FOR SHARE OF u,b,w""",
            tenant=identity.tenant_id,
            business=identity.business_id,
            workspace=identity.workspace_id,
            user_id=user_id,
        )
        if not user or user["role"] != identity.role or identity.role not in _RUN_ROLES:
            raise DomainError("PROFILE_DENY", 404)

    async def _live_revision(self, connection: AsyncConnection, tenant: str) -> int:
        revision = await one(
            connection,
            """SELECT revision, readiness_id FROM tenant_authorization_revisions
               WHERE tenant_id=:tenant FOR SHARE""",
            tenant=tenant,
        )
        if self.settings.assistant_profile_mode == "enforce" and (
            self.settings.authorization_mode != "enforce"
            or self.settings.authorization_readiness_id is None
            or revision is None
            or revision["readiness_id"] != self.settings.authorization_readiness_id
        ):
            raise DomainError("PROFILE_ENFORCE_NOT_READY", 503)
        return revision["revision"] if revision else 0

    async def _current_version(
        self, connection: AsyncConnection, scope: BusinessScope, agent_id: UUID
    ) -> int | None:
        row = await one(
            connection,
            "SELECT v.version " + _PUBLISHED_PROFILES + " AND a.id=:agent_id FOR SHARE OF a,m",
            agent_id=agent_id,
            local_tools=list(self.agents.tools.local_tool_names()),
            **scope.model_dump(),
        )
        return row["version"] if row else None

    def _require_version(self, current: int | None, requested: int, revision: int) -> None:
        if current is None:
            raise ProfileAdmissionDenied("PROFILE_DENY", 404, revision)
        shadow = self.settings.assistant_profile_mode == "shadow"
        if current != requested:
            if shadow:
                raise ProfileAdmissionDenied("PROFILE_SHADOW_VERSION_MISMATCH", 404, revision)
            raise ProfileAdmissionDenied("RESOURCE_VERSION_MISMATCH", 409, revision)
        if shadow:
            raise ProfileAdmissionDenied("PROFILE_SHADOW_MATCH", 404, revision)

    async def discover(
        self, principal: Principal, scope: BusinessScope | None, page: int, page_size: int
    ) -> dict[str, object]:
        started = monotonic()
        try:
            identity = self._request_identity(principal, scope)
            async with self.engine.begin() as connection:
                await self._check_user(connection, identity)
                revision = await self._live_revision(connection, identity.tenant_id)
                rows = await many(
                    connection,
                    "SELECT a.id AS agent_id, v.version, a.name "
                    + _PUBLISHED_PROFILES
                    + " ORDER BY a.id LIMIT :limit OFFSET :offset",
                    **self.settings.assistant_profile_scope.model_dump(),
                    local_tools=list(self.agents.tools.local_tool_names()),
                    limit=page_size + 1,
                    offset=(page - 1) * page_size,
                )
                await self.record(
                    principal,
                    scope,
                    "DISCOVER",
                    "AUTHORIZED",
                    revision=revision,
                    started=started,
                    connection=connection,
                )
        except DomainError as exc:
            if exc.code != "LEDGER_WRITE_FAILED":
                await self.record(principal, scope, "DISCOVER", exc.code, started=started)
            raise
        except _STORE_FAILURES:
            await self.record(
                principal, scope, "DISCOVER", "PROFILE_DECISION_UNAVAILABLE", started=started
            )
            raise DomainError("PROFILE_DECISION_UNAVAILABLE", 503) from None
        if self.settings.assistant_profile_mode != "enforce":
            raise DomainError("PROFILE_DENY", 404)
        return {
            "items": rows[:page_size],
            "page": page,
            "page_size": page_size,
            "has_more": len(rows) > page_size,
        }

    async def select(
        self,
        connection: AsyncConnection,
        principal: Principal | None,
        scope: BusinessScope | None,
        profile: AssistantProfileRef,
    ) -> tuple[dict[str, object], int]:
        identity = self._request_identity(principal, scope)
        try:
            await self._check_user(connection, identity)
            # Publication locks the Agent before bumping the tenant revision.
            # Use the same order so a publish and an admission cannot deadlock.
            current = await self._current_version(connection, scope, profile.agent_id)
            revision = await self._live_revision(connection, identity.tenant_id)
            self._require_version(current, profile.version, revision)
            snapshot = await self.agents.snapshot(
                identity.tenant_id, profile.agent_id, connection, version=profile.version
            )
        except _STORE_FAILURES:
            raise DomainError("PROFILE_DECISION_UNAVAILABLE", 503) from None
        return snapshot, revision

    async def record(
        self,
        principal: Principal | RunIdentity | None,
        scope: BusinessScope | None,
        action: str,
        reason: str,
        *,
        profile: AssistantProfileRef | None = None,
        run: Mapping[str, object] | None = None,
        revision: int | None = None,
        started: float | None = None,
        connection: AsyncConnection | None = None,
    ) -> None:
        mode = self.settings.assistant_profile_mode
        if mode == "off" or scope is None or not self._in_scope(scope):
            return
        allowed = mode == "enforce" and reason == "AUTHORIZED"
        shadow = mode == "shadow" and reason in {"AUTHORIZED", "PROFILE_SHADOW_MATCH"}
        resource = f"assistant:{profile.agent_id}" if profile else "assistant:catalog"
        principal_id = (
            principal.principal_id
            if isinstance(principal, RunIdentity)
            else principal.user_id
            if principal
            else None
        )
        await DecisionLedger(self.engine, mode).record(
            principal_id=principal_id,
            tenant_id=scope.tenant_id,
            business_id=scope.business_id,
            workspace_id=scope.workspace_id,
            resource=resource,
            action=action,
            allowed=allowed,
            reason_code="PROFILE_SHADOW_MATCH" if shadow else reason,
            correlation_id=run["id"] if run else uuid4(),
            policy_version="authorization-phase-3-profile",
            grant_comparison={
                "principal_type": "USER" if principal_id else None,
                "resource_type": "ASSISTANT",
                "resource_key": resource,
                "resource_version": str(profile.version) if profile else None,
                "assistant_version": f"{profile.agent_id}:{profile.version}" if profile else None,
                "conversation_id": str(run["conversation_id"]) if run else None,
                "run_id": str(run["id"]) if run else None,
                "authorization_revision": revision,
                "baseline_authorization_revision": (
                    principal.authorization_revision
                    if isinstance(principal, RunBinding)
                    else revision
                    if run
                    else None
                ),
                "latency_ms": int((monotonic() - started) * 1000) if started is not None else None,
                "grant_evaluation": "not_applicable",
                "cache_hit": False,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            connection=connection,
        )

    async def check_run(self, row: Mapping[str, Any], binding: RunBinding | None) -> None:
        config = row["config"]
        if not config.get("assistant_profile"):
            return
        started = monotonic()
        scope = BusinessScope(
            tenant_id=row["tenant_id"],
            business_id=row["business_id"],
            workspace_id=row["workspace_id"],
        )
        if (
            binding is None
            or self.settings.assistant_profile_mode != "enforce"
            or not self._in_scope(scope)
        ):
            raise DomainError("PROFILE_DENY", 404)
        try:
            agent = config["agent"]
            profile = AssistantProfileRef(agent_id=agent["id"], version=agent["version"])
        except (KeyError, TypeError, ValidationError):
            raise DomainError("PROFILE_DENY", 403) from None
        revision = None
        try:
            async with self.engine.begin() as connection:
                await self._check_user(connection, binding)
                current = await self._current_version(connection, scope, profile.agent_id)
                revision = await self._live_revision(connection, binding.tenant_id)
                self._require_version(current, profile.version, revision)
                if revision != binding.authorization_revision:
                    raise DomainError("AUTHORIZATION_REVISION_CHANGED", 403)
                await self.record(
                    binding,
                    scope,
                    "RESTORE",
                    "AUTHORIZED",
                    profile=profile,
                    run=row,
                    revision=revision,
                    started=started,
                    connection=connection,
                )
        except DomainError as exc:
            if exc.code != "LEDGER_WRITE_FAILED":
                await self.record(
                    binding,
                    scope,
                    "RESTORE",
                    exc.code,
                    profile=profile,
                    run=row,
                    revision=revision,
                    started=started,
                )
            raise
        except _STORE_FAILURES:
            raise DomainError("PROFILE_DECISION_UNAVAILABLE", 503) from None
