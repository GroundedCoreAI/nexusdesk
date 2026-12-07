"""Governed release and experience Tab for one synthetic application."""

from typing import Any, Literal
from uuid import UUID, uuid4

from asyncpg import PostgresError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.core_platform.authorization.bindings import identity_for
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.permissions import permissions_for
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope

from .models import ServiceExperienceConfig

# A grant history marks a protected application even if the deployment rolls
# back the serving flag or clears the current activation target.
_GOVERNED = """
    a.tenant_id=:tenant_id AND a.business_id=:business_id AND a.workspace_id=:workspace_id
    AND (a.id=:configured_app_id OR EXISTS (
        SELECT 1 FROM resource_grants g
        WHERE g.tenant_id=a.tenant_id AND g.business_id=a.business_id
          AND g.workspace_id=a.workspace_id AND g.action='ACCESS'
          AND ((g.resource_type='APPLICATION' AND g.resource_id='application:' || a.id::text)
               OR (g.resource_type='TAB' AND g.resource_id='tab:' || a.id::text || '.experience'))
    ))
"""


class PublishedExperienceAuthorization:
    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings

    def configured(self, scope: BusinessScope) -> bool:
        return (
            scope == self.settings.application_tab_scope
            and scope.business_id is not None
            and scope.workspace_id is not None
            and self.settings.application_tab_id is not None
        )

    def _protected_scope(self, scope: BusinessScope) -> dict[str, object]:
        return {
            **scope.model_dump(),
            "configured_app_id": self.settings.application_tab_id
            if self.configured(scope)
            else None,
        }

    async def is_governed(self, scope: BusinessScope, key: str) -> bool:
        async with self.engine.connect() as connection:
            row = await one(
                connection,
                "SELECT a.id FROM service_applications a WHERE "
                + _GOVERNED
                + " AND a.application_key=:key",
                **self._protected_scope(scope),
                key=key,
            )
        return row is not None

    async def governed_ids(self, scope: BusinessScope, ids: list[str]) -> set[str]:
        if not ids:
            return set()
        async with self.engine.connect() as connection:
            rows = await many(
                connection,
                "SELECT a.id FROM service_applications a WHERE "
                + _GOVERNED
                + " AND a.id=ANY(CAST(:ids AS uuid[]))",
                **self._protected_scope(scope),
                ids=[UUID(item) for item in ids],
            )
        return {str(row["id"]) for row in rows}

    async def _release(self, connection: AsyncConnection, scope: BusinessScope) -> dict[str, Any]:
        if not self.configured(scope) or not self.settings.application_tab_enabled:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        result = await one(
            connection,
            """SELECT a.application_key, a.id AS app_id, v.id AS release_id,
                      v.version, v.config->'experience' AS experience
               FROM service_applications a
               JOIN service_application_versions v ON v.application_id=a.id
                 AND v.tenant_id=a.tenant_id AND v.business_id=a.business_id
                 AND v.workspace_id=a.workspace_id AND v.version=a.published_version
               WHERE a.id=:app_id AND a.tenant_id=:tenant_id AND a.business_id=:business_id
                 AND a.workspace_id=:workspace_id AND NOT a.archived AND a.status='published'
                 AND NOT EXISTS (
                     SELECT 1 FROM channels c WHERE c.application_id=a.id AND c.enabled
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM open_application_targets t
                     JOIN open_applications o ON o.id=t.app_id
                     WHERE t.target_kind='service_application' AND t.target_id=a.id
                       AND o.enabled AND NOT o.archived
                 )
               FOR SHARE OF a""",
            **scope.model_dump(),
            app_id=self.settings.application_tab_id,
        )
        if result is None:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        return result

    @staticmethod
    def _resource_id(kind: Literal["APPLICATION", "TAB"], application_id: UUID) -> str:
        if kind == "APPLICATION":
            return f"application:{application_id}"
        return f"tab:{application_id}.experience"

    async def resolve_grant(
        self,
        connection: AsyncConnection,
        scope: BusinessScope,
        kind: str,
        key: str,
        version: str,
    ) -> None:
        if kind not in {"APPLICATION", "TAB"}:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        release = await self._release(connection, scope)
        if version != str(release["release_id"]) or key != self._resource_id(
            kind, release["app_id"]
        ):
            raise DomainError("RESOURCE_UNAVAILABLE", 404)

    async def authorize(
        self,
        actor: Principal,
        scope: BusinessScope,
        key: str,
        release_id: UUID | None,
    ) -> dict[str, Any]:
        identity = identity_for(actor, scope)
        if not self.configured(scope) or identity is None:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        async with self.engine.begin() as connection:
            release = await self._release(connection, scope)
            if release["application_key"] != key:
                raise DomainError("RESOURCE_UNAVAILABLE", 404)
            matches_release = release_id is None or release_id == release["release_id"]
            version = str(release_id or release["release_id"])
            repository = GrantRepository(self.engine)
            correlation = uuid4()
            checks = []
            for kind in ("APPLICATION", "TAB"):
                resource_id = self._resource_id(kind, release["app_id"])
                grant = await repository.evaluate_access(
                    identity, kind, resource_id, version, connection
                )
                checks.append((kind, resource_id, grant))
            expected = (
                identity.principal_id,
                scope.tenant_id,
                scope.business_id,
                scope.workspace_id,
            )
            same_revision = len({grant.revision for _, _, grant in checks}) == 1
            allowed = True
            for kind, resource_id, grant in checks:
                access = (
                    matches_release
                    and same_revision
                    and grant.scope == expected
                    and grant.allowed
                    and "application.experience.read" in permissions_for(grant.role)
                )
                allowed = allowed and access
                await DecisionLedger(self.engine, "enforce").record(
                    principal_id=identity.principal_id,
                    tenant_id=scope.tenant_id,
                    business_id=scope.business_id,
                    workspace_id=scope.workspace_id,
                    resource=resource_id,
                    correlation_id=correlation,
                    reason_code="AUTHORIZED" if access else "RESOURCE_UNAVAILABLE",
                    action="ACCESS",
                    allowed=access,
                    policy_version="authorization-phase-3-tab",
                    grant_comparison={
                        "resource_type": kind,
                        "resource_version": version,
                        "matched_grant_ids": [str(item) for item in grant.matched_grant_ids],
                        "authorization_revision": grant.revision,
                    },
                    connection=connection,
                )
        if not allowed:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        return release

    async def published_experience(
        self, actor: Principal, scope: BusinessScope, key: str, release_id: UUID
    ) -> dict[str, Any]:
        try:
            release = await self.authorize(actor, scope, key, release_id)
            experience = ServiceExperienceConfig.model_validate(release["experience"])
        except (SQLAlchemyError, PostgresError, OSError, TimeoutError, ValidationError):
            raise DomainError("TAB_DECISION_UNAVAILABLE", 503) from None
        return {
            "experience": experience.model_dump(mode="json"),
            "immutable": True,
            "revision": release["version"],
            "version": release["version"],
        }
