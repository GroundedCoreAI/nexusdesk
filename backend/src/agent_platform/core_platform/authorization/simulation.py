"""Compare two immutable observations of the live exact Tool grant rules."""

import json
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.authorization.governance import (
    accept_discovery,
    audit_operation,
    require_operator,
)
from agent_platform.core_platform.authorization.repository import (
    GrantRepository,
    grant_effects_allow,
)
from agent_platform.core_platform.authorization.resources import resolve_query_resource
from agent_platform.core_platform.authorization.shadow import (
    ShadowClassification,
    classify_candidate,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)
from agent_platform.extension_contracts import BusinessScope

_UNAVAILABLE = "SIMULATION_NOT_AVAILABLE"
_TARGET = ("principal_id", "resource_id", "resource_version", "resource_type", "action")


class SimulationTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    principal_id: UUID
    resource_id: Literal["tool:customer.ticket.lookup"] = "tool:customer.ticket.lookup"
    resource_version: Literal["v1"] = "v1"
    resource_type: Literal["TOOL"] = "TOOL"
    action: Literal["INVOKE"] = "INVOKE"


class SimulationRevision(BaseModel):
    id: UUID
    revision: int


class SimulatedDecision(SimulationRevision):
    allowed: bool
    reason: Literal["GRANT_ALLOW", "GRANT_DENY", "RESOURCE_DISABLED"]


class SimulationComparison(BaseModel):
    baseline: SimulatedDecision
    candidate: SimulatedDecision
    comparison: ShadowClassification
    reason_changed: bool


def _decision(row: dict) -> SimulatedDecision:
    enabled = row["resource_enabled"]
    allowed = enabled and grant_effects_allow(row["effects"])
    if not enabled:
        reason = "RESOURCE_DISABLED"
    else:
        reason = "GRANT_ALLOW" if allowed else "GRANT_DENY"
    return SimulatedDecision(id=row["id"], revision=row["revision"], allowed=allowed, reason=reason)


class GrantSimulation:
    def __init__(self, engine: AsyncEngine, repository: GrantRepository) -> None:
        self.engine = engine
        self.repository = repository

    async def capture(
        self, scope: BusinessScope, actor: Principal, target: SimulationTarget
    ) -> SimulationRevision:
        result = None
        identifier = uuid4()
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, "simulation.run", _UNAVAILABLE)
                await accept_discovery(conn, scope, user)
                # Resolve the reviewed registry entry and the current human identity.
                # Only effective grant state is read. This path has no transport.
                resolve_query_resource(target.resource_id, target.resource_version)
                subject = await one(
                    conn,
                    "SELECT projected_role(id,:business_id,:workspace_id) AS role FROM enterprise_users WHERE id=:id AND tenant_id=:tenant_id AND enabled",
                    id=target.principal_id,
                    **scope.model_dump(),
                )
                if subject and subject["role"] in {"viewer", "operator", "admin", "custom"}:
                    identity = RunIdentity(
                        **scope.model_dump(),
                        principal_id=str(target.principal_id),
                        role=subject["role"],
                    )
                    result = await self.repository.evaluate_exact(
                        identity,
                        target.resource_id,
                        target.resource_version,
                        "TOOL",
                        "INVOKE",
                        conn,
                    )
                if result is not None and result.role is not None:
                    await execute(
                        conn,
                        """INSERT INTO authorization_simulation_snapshots
                            (id,tenant_id,business_id,workspace_id,principal_id,resource_id,
                             resource_version,resource_type,action,revision,effects,resource_enabled)
                            VALUES (:id,:tenant_id,:business_id,:workspace_id,:principal_id,:resource_id,
                                :resource_version,:resource_type,:action,:revision,
                                CAST(:effects AS jsonb),:resource_enabled)""",
                        **scope.model_dump(),
                        **target.model_dump(),
                        id=identifier,
                        revision=result.revision,
                        effects=json.dumps(result.effects),
                        resource_enabled=result.resource_enabled,
                    )
                await audit_operation(
                    conn,
                    scope,
                    user,
                    "authorization.simulation.capture",
                    identifier,
                    "accepted" if result is not None and result.role is not None else "unavailable",
                )
        except SQLAlchemyError:
            raise DomainError("SIMULATION_STORE_UNAVAILABLE", 503) from None
        if result is None or result.role is None:
            raise DomainError(_UNAVAILABLE, 404)
        return SimulationRevision(id=identifier, revision=result.revision)

    async def compare(
        self, scope: BusinessScope, actor: Principal, baseline_id: UUID, candidate_id: UUID
    ) -> SimulationComparison:
        comparison = None
        try:
            async with self.engine.begin() as conn:
                user = await require_operator(conn, scope, actor, "simulation.run", _UNAVAILABLE)
                await accept_discovery(conn, scope, user)
                rows = await many(
                    conn,
                    """SELECT * FROM authorization_simulation_snapshots WHERE tenant_id=:tenant_id
                        AND business_id=:business_id AND workspace_id=:workspace_id
                        AND id IN (:baseline,:candidate)""",
                    **scope.model_dump(),
                    baseline=baseline_id,
                    candidate=candidate_id,
                )
                by_id = {row["id"]: row for row in rows}
                first, second = by_id.get(baseline_id), by_id.get(candidate_id)
                if first and second and all(first[key] == second[key] for key in _TARGET):
                    baseline, candidate = _decision(first), _decision(second)
                    comparison = SimulationComparison(
                        baseline=baseline,
                        candidate=candidate,
                        reason_changed=baseline.reason != candidate.reason,
                        comparison=classify_candidate(
                            baseline_allowed=baseline.allowed, candidate_allowed=candidate.allowed
                        ),
                    )
                await audit_operation(
                    conn,
                    scope,
                    user,
                    "authorization.simulation.compare",
                    uuid4(),
                    "unavailable" if comparison is None else "accepted",
                )
        except SQLAlchemyError:
            raise DomainError("SIMULATION_STORE_UNAVAILABLE", 503) from None
        if comparison is None:
            raise DomainError(_UNAVAILABLE, 404)
        return comparison
