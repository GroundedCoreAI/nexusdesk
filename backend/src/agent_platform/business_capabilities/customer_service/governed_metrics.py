"""Governed access to the isolated sealed Run-count fixture."""

from collections.abc import Mapping
from datetime import date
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
from agent_platform.core_platform.platform_services.persistence.store import DomainError, audit, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope

from .metrics import RunCountSnapshot, RunStatusCounts

_RESOURCE = "metric:runtime.run_count"
_VERSION = "v1"


class GovernedRunCount:
    def __init__(self, engine: AsyncEngine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings

    def _approved_day(self, scope: BusinessScope) -> date:
        day = self.settings.metric_run_count_day
        if (
            scope != self.settings.metric_run_count_scope
            or scope.business_id is None
            or scope.workspace_id is None
            or day is None
        ):
            raise DomainError("METRIC_QUERY_INVALID", 422)
        return day

    async def _load(
        self, connection: AsyncConnection, scope: BusinessScope, day: date
    ) -> RunCountSnapshot:
        row = await one(
            connection,
            """SELECT counts FROM sealed_run_count_snapshots
               WHERE tenant_id=:tenant_id AND business_id=:business_id
                 AND workspace_id=:workspace_id AND day=:day""",
            **scope.model_dump(),
            day=day,
        )
        if row is None:
            raise DomainError("METRIC_NOT_READY", 404)
        try:
            return RunCountSnapshot(scope=scope, day=day, counts=row["counts"])
        except ValidationError:
            raise DomainError("METRIC_DECISION_UNAVAILABLE", 503) from None

    async def resolve_grant(
        self, connection: AsyncConnection, scope: BusinessScope, resource: str, version: str
    ) -> None:
        if resource != _RESOURCE or version != _VERSION:
            raise DomainError("METRIC_QUERY_INVALID", 422)
        await self._load(connection, scope, self._approved_day(scope))

    async def seal(self, actor: Principal, scope: BusinessScope, counts: RunStatusCounts) -> date:
        day = self._approved_day(scope)
        identity = identity_for(actor, scope)
        if identity is None or identity.role != "admin":
            raise DomainError("ADMIN_REQUIRED", 403)
        async with self.engine.begin() as connection:
            row = await one(
                connection,
                """INSERT INTO sealed_run_count_snapshots
                     (tenant_id,business_id,workspace_id,day,counts)
                   SELECT :tenant_id,:business_id,:workspace_id,:day,CAST(:counts AS jsonb)
                   FROM enterprise_users
                   WHERE tenant_id=:tenant_id AND id=:user_id AND enabled AND role='admin'
                   ON CONFLICT (tenant_id,business_id,workspace_id,day) DO NOTHING
                   RETURNING day""",
                **scope.model_dump(),
                day=day,
                counts=counts.model_dump_json(),
                user_id=UUID(identity.principal_id),
            )
            if row is None:
                raise DomainError("METRIC_SNAPSHOT_NOT_WRITTEN", 409)
            await audit(
                connection,
                scope.tenant_id,
                actor.actor,
                "metric.snapshot.sealed",
                _RESOURCE,
                day=day.isoformat(),
                resource_version=_VERSION,
            )
        return day

    async def query(
        self, actor: Principal, scope: BusinessScope, raw: Mapping[str, object]
    ) -> dict[str, object]:
        day = self._approved_day(scope)
        identity = identity_for(actor, scope)
        if identity is None:
            raise DomainError("METRIC_GRANT_DENY", 403)
        grant = None
        result = {}
        error = None
        try:
            async with self.engine.connect() as connection:
                grant = await GrantRepository(self.engine).evaluate_metric(
                    identity, _RESOURCE, _VERSION, connection
                )
                if (
                    grant.scope
                    != (
                        identity.principal_id,
                        scope.tenant_id,
                        scope.business_id,
                        scope.workspace_id,
                    )
                    or "observability.read" not in permissions_for(grant.role)
                    or not grant.allowed
                ):
                    raise DomainError("METRIC_GRANT_DENY", 403)
                if raw.get("day") != day.isoformat():
                    raise DomainError("METRIC_QUERY_INVALID", 422)
                snapshot = await self._load(connection, scope, day)
                result = snapshot.query(scope, {**raw, "day": day})
        except DomainError as exc:
            error = exc
        except (SQLAlchemyError, PostgresError, OSError, TimeoutError):
            error = DomainError("METRIC_DECISION_UNAVAILABLE", 503)
        await DecisionLedger(self.engine, "enforce").record(
            principal_id=identity.principal_id,
            tenant_id=scope.tenant_id,
            business_id=scope.business_id,
            workspace_id=scope.workspace_id,
            resource=_RESOURCE,
            correlation_id=uuid4(),
            action="QUERY",
            reason_code=error.code if error else "AUTHORIZED",
            allowed=error is None,
            policy_version="authorization-phase-3-metric",
            grant_comparison={
                "resource_type": "METRIC",
                "resource_version": _VERSION,
                "matched_grant_ids": [str(item) for item in grant.matched_grant_ids]
                if grant
                else [],
                "authorization_revision": grant.revision if grant else None,
            },
        )
        if error:
            raise error
        return result
