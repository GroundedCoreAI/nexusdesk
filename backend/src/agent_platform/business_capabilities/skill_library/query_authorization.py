"""Live authorization for a Run explicitly bound to the reviewed query Skill."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from asyncpg import PostgresError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.bindings import RunBinding
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.platform_services.identity.permissions import permissions_for
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope

from .reviewed_query import resolve_ticket_query_version

_RESOURCE = "skill:customer.ticket-lookup-query"
_KEY = "ticket-lookup-query"
_TOOL = "ticket_lookup"


class SkillQueryAuthorization:
    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings

    async def current_choice(
        self, connection: AsyncConnection, scope: BusinessScope
    ) -> dict[str, Any]:
        row = await self._resolve_release(connection, scope, None)
        return {
            "key": _KEY,
            "name": row["skill_name"],
            "versions": [{"version": row["version"], "semver": row["semver"]}],
        }

    async def resolve_version(
        self, connection: AsyncConnection, scope: BusinessScope, version: int | None
    ) -> tuple[str, UUID]:
        row = await self._resolve_release(connection, scope, version)
        return _TOOL, row["id"]

    async def _resolve_release(
        self, connection: AsyncConnection, scope: BusinessScope, version: int | None
    ) -> dict[str, Any]:
        if (
            not self.settings.skill_query_execution_enabled
            or self.settings.authorization_mode != "enforce"
            or self.settings.assistant_profile_mode != "enforce"
            or self.settings.execution_orchestrator_enabled
            or (version is not None and (type(version) is not int or version < 1))
        ):
            raise DomainError("SKILL_NOT_READY", 404)
        return await resolve_ticket_query_version(
            connection, scope, self.settings.skill_query_contract_scope, _KEY, version
        )

    async def resolve_grant(
        self, connection: AsyncConnection, scope: BusinessScope, resource: str, version: str
    ) -> None:
        if resource != _RESOURCE:
            raise DomainError("SKILL_NOT_READY", 404)
        _, current = await self.resolve_version(connection, scope, None)
        if str(current) != version:
            raise DomainError("RESOURCE_VERSION_MISMATCH", 409)

    async def check_run(self, row: Mapping[str, Any], binding: RunBinding | None) -> None:
        if "query_skill_version" not in row["config"]:
            return
        if binding is None or row["config"].get("assistant_profile") is not True:
            raise DomainError("SKILL_NOT_READY", 403)
        await self.authorize(
            binding,
            row["config"]["query_skill_version"],
            row["config"].get("query_skill_tool"),
            row["config"].get("query_skill_release"),
            binding.run_id,
        )

    async def authorize(
        self,
        binding: RunBinding,
        version: int,
        tool_name: str | None,
        release_id: str | None,
        correlation_id: UUID,
        tool_revision: int | None = None,
    ) -> None:
        scope = BusinessScope(
            tenant_id=binding.tenant_id,
            business_id=binding.business_id,
            workspace_id=binding.workspace_id,
        )
        grant = None
        try:
            async with self.engine.begin() as connection:
                if type(version) is not int or release_id is None:
                    raise DomainError("SKILL_NOT_READY", 403)
                actual_tool, current = await self.resolve_version(connection, scope, version)
                if tool_name != actual_tool or str(current) != release_id:
                    raise DomainError("RESOURCE_VERSION_MISMATCH", 409)
                grant = await GrantRepository(self.engine).evaluate_skill(
                    binding, _RESOURCE, release_id, connection
                )
                if (
                    grant.scope
                    != (
                        binding.principal_id,
                        scope.tenant_id,
                        scope.business_id,
                        scope.workspace_id,
                    )
                    or grant.role != binding.role
                    or "skill.read" not in permissions_for(grant.role)
                ):
                    reason = "IAM_DENY"
                elif tool_revision is not None and grant.revision != tool_revision:
                    reason = "AUTHORIZATION_REVISION_CHANGED"
                else:
                    reason = "AUTHORIZED" if grant.allowed else "SKILL_GRANT_DENY"
        except DomainError as exc:
            reason = exc.code
        except (SQLAlchemyError, PostgresError, OSError, TimeoutError):
            reason = "SKILL_DECISION_UNAVAILABLE"
        await DecisionLedger(self.engine, "enforce").record(
            principal_id=binding.principal_id,
            tenant_id=scope.tenant_id,
            business_id=scope.business_id,
            workspace_id=scope.workspace_id,
            resource=_RESOURCE,
            correlation_id=correlation_id,
            reason_code=reason,
            action="USE",
            allowed=reason == "AUTHORIZED",
            policy_version="authorization-phase-3-skill",
            grant_comparison={
                "resource_type": "SKILL",
                "resource_version": release_id,
                "published_version": version,
                "run_id": str(binding.run_id),
                "conversation_id": str(binding.conversation_id),
                "matched_grant_ids": [str(item) for item in grant.matched_grant_ids]
                if grant
                else [],
                "authorization_revision": grant.revision if grant else None,
                "baseline_authorization_revision": tool_revision,
            },
        )
        if reason != "AUTHORIZED":
            raise DomainError(reason, 503 if reason == "SKILL_DECISION_UNAVAILABLE" else 403)
