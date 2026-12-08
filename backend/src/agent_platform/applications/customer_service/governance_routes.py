"""Internal workbench entry points for scoped authorization governance."""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.business_capabilities.knowledge.acl_governance import (
    KnowledgeBatchStore,
    KnowledgeOperation,
)
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.business_capabilities.knowledge.routes import acl_directory
from agent_platform.core_platform.authorization.bulk_governance import (
    BatchInput,
    BatchPreview,
    BatchResult,
    BulkGovernance,
    GrantBatchStore,
    GrantOperation,
)
from agent_platform.core_platform.authorization.emergency import (
    EmergencyGovernance,
    EmergencyIntent,
)
from agent_platform.core_platform.authorization.explorer import (
    DecisionExplorer,
    DecisionPage,
    ExplorerQuery,
)
from agent_platform.core_platform.authorization.governance import (
    GovernanceOperation,
    audit_operation,
    require_operator,
)
from agent_platform.core_platform.authorization.governance_alerts import (
    GovernanceAlert,
    GovernanceAlerts,
)
from agent_platform.core_platform.authorization.simulation import (
    GrantSimulation,
    SimulationComparison,
    SimulationRevision,
    SimulationTarget,
)
from agent_platform.core_platform.platform_services.identity.access import Principal, principal
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import ScopeError
from agent_platform.extension_contracts import BusinessScope

from .grant_routes import grant_repository

router = APIRouter(prefix="/authorization/governance", tags=["authorization-governance"])
Authorization = Annotated[str | None, Header()]
ReplayKey = Annotated[UUID, Header(alias="Idempotency-Key")]
GrantBatchInput = BatchInput[GrantOperation]
KnowledgeBatchInput = BatchInput[KnowledgeOperation]


class ExportQuery(ExplorerQuery):
    output: Literal["json", "csv"] = "json"


class SimulationPair(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_id: UUID
    candidate_id: UUID


class Capabilities(BaseModel):
    workspace_id: str
    read: bool
    export: bool
    preview: bool
    commit: bool


class DelegationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expires_at: AwareDatetime


async def _human(request: Request, authorization: str | None, unavailable: str) -> Principal:
    try:
        return await principal(request, authorization)
    except HTTPException as exc:
        if exc.status_code not in (401, 403):
            raise
        raise DomainError(unavailable, 404) from None
    except ScopeError:
        raise DomainError(unavailable, 404) from None


async def governance_context(
    request: Request,
    authorization: str | None,
    lane: Literal["explorer", "bulk", "simulation", "emergency"],
    unavailable: str,
    *,
    allow_shadow: bool = False,
) -> tuple[BusinessScope, Principal, AsyncEngine]:
    settings = request.app.state.settings
    scope = request.state.business_scope
    mode = getattr(settings, f"authorization_{lane}_mode")
    if mode == "off" or (mode == "shadow" and not allow_shadow):
        raise DomainError(unavailable, 404)
    if scope is None or scope != settings.authorization_governance_scope:
        raise DomainError(unavailable, 404)
    actor = await _human(request, authorization, unavailable)
    return scope, actor, request.app.state.runtime.repository.engine


@router.get("/capabilities")
async def governance_capabilities(
    request: Request,
    response: Response,
    authorization: Authorization = None,
) -> Capabilities:
    settings = request.app.state.settings
    scope = settings.authorization_governance_scope
    current = request.state.business_scope
    unavailable = "GOVERNANCE_NOT_AVAILABLE"
    if (
        scope is None
        or scope.workspace_id is None
        or current.business_id != scope.business_id
        or current.workspace_id not in (None, scope.workspace_id)
        or (
            settings.authorization_explorer_mode != "enforce"
            and settings.authorization_bulk_mode == "off"
        )
    ):
        raise DomainError(unavailable, 404)
    actor = await _human(request, authorization, unavailable)
    engine = request.app.state.runtime.repository.engine
    operations: dict[str, tuple[bool, GovernanceOperation]] = {
        "read": (settings.authorization_explorer_mode == "enforce", "explorer.read"),
        "export": (settings.authorization_explorer_mode == "enforce", "explorer.export"),
        "preview": (settings.authorization_bulk_mode != "off", "batch.preview"),
        "commit": (settings.authorization_bulk_mode == "enforce", "batch.commit"),
    }
    permissions = dict.fromkeys(operations, False)
    async with engine.begin() as conn:
        for permission, (enabled, operation) in operations.items():
            if enabled:
                try:
                    await require_operator(conn, scope, actor, operation, unavailable)
                except DomainError:
                    continue
                permissions[permission] = True
    if not any(permissions.values()):
        raise DomainError(unavailable, 404)
    response.headers["Cache-Control"] = "no-store"
    return Capabilities(workspace_id=scope.workspace_id, **permissions)


@router.get("/decisions")
async def decisions(
    request: Request,
    response: Response,
    query: Annotated[ExplorerQuery, Query()],
    authorization: Authorization = None,
) -> DecisionPage:
    scope, actor, engine = await governance_context(
        request, authorization, "explorer", "AUDIT_NOT_AVAILABLE"
    )
    response.headers["Cache-Control"] = "no-store"
    return await DecisionExplorer(engine).page(scope, actor, query)


@router.get("/decisions/export")
async def export_decisions(
    request: Request,
    query: Annotated[ExportQuery, Query()],
    authorization: Authorization = None,
) -> Response:
    scope, actor, engine = await governance_context(
        request, authorization, "explorer", "AUDIT_NOT_AVAILABLE"
    )
    output = query.output
    body = await DecisionExplorer(engine).export(scope, actor, query, output)
    return Response(
        body,
        media_type="application/json" if output == "json" else "text/csv",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="authorization-decisions.{output}"',
        },
    )


@router.post("/grants/batches/preview")
async def preview_grants(
    request: Request,
    batch: GrantBatchInput,
    authorization: Authorization = None,
) -> BatchPreview:
    scope, actor, engine = await governance_context(
        request, authorization, "bulk", "BATCH_NOT_AVAILABLE", allow_shadow=True
    )
    store = GrantBatchStore(grant_repository(request))
    return await BulkGovernance(engine, store).preview(
        scope,
        actor,
        batch,
        commit_eligible=request.app.state.settings.authorization_bulk_mode == "enforce",
    )


@router.post("/grants/batches/{preview_id}/commit")
async def commit_grants(
    preview_id: UUID,
    request: Request,
    batch: GrantBatchInput,
    replay_key: ReplayKey,
    authorization: Authorization = None,
) -> BatchResult:
    scope, actor, engine = await governance_context(
        request, authorization, "bulk", "BATCH_NOT_AVAILABLE"
    )
    store = GrantBatchStore(grant_repository(request))
    return await BulkGovernance(engine, store).commit(scope, actor, batch, preview_id, replay_key)


@router.post("/knowledge/batches/preview")
async def preview_knowledge(
    request: Request,
    batch: KnowledgeBatchInput,
    authorization: Authorization = None,
) -> BatchPreview:
    scope, actor, engine = await governance_context(
        request, authorization, "bulk", "BATCH_NOT_AVAILABLE", allow_shadow=True
    )
    store = KnowledgeBatchStore(AclRepository(engine, acl_directory(request)))
    return await BulkGovernance(engine, store).preview(
        scope,
        actor,
        batch,
        commit_eligible=request.app.state.settings.authorization_bulk_mode == "enforce",
    )


@router.post("/knowledge/batches/{preview_id}/commit")
async def commit_knowledge(
    preview_id: UUID,
    request: Request,
    batch: KnowledgeBatchInput,
    replay_key: ReplayKey,
    authorization: Authorization = None,
) -> BatchResult:
    scope, actor, engine = await governance_context(
        request, authorization, "bulk", "BATCH_NOT_AVAILABLE"
    )
    store = KnowledgeBatchStore(AclRepository(engine, acl_directory(request)))
    return await BulkGovernance(engine, store).commit(scope, actor, batch, preview_id, replay_key)


@router.post("/simulation/revisions")
async def capture_revision(
    request: Request,
    target: SimulationTarget,
    response: Response,
    authorization: Authorization = None,
) -> SimulationRevision:
    scope, actor, engine = await governance_context(
        request, authorization, "simulation", "SIMULATION_NOT_AVAILABLE"
    )
    response.headers["Cache-Control"] = "no-store"
    return await GrantSimulation(engine, grant_repository(request)).capture(scope, actor, target)


@router.post("/simulation/compare")
async def compare_revisions(
    request: Request,
    pair: SimulationPair,
    response: Response,
    authorization: Authorization = None,
) -> SimulationComparison:
    scope, actor, engine = await governance_context(
        request, authorization, "simulation", "SIMULATION_NOT_AVAILABLE"
    )
    response.headers["Cache-Control"] = "no-store"
    return await GrantSimulation(engine, grant_repository(request)).compare(
        scope, actor, pair.baseline_id, pair.candidate_id
    )


@router.get("/alerts")
async def governance_alerts(
    request: Request,
    response: Response,
    authorization: Authorization = None,
) -> list[GovernanceAlert]:
    scope, actor, engine = await governance_context(
        request, authorization, "explorer", "AUDIT_NOT_AVAILABLE"
    )
    response.headers["Cache-Control"] = "no-store"
    return await GovernanceAlerts(engine).list(scope, actor)


@router.put("/delegations/{delegate}/{operation}", status_code=204)
async def set_delegation(
    request: Request,
    delegate: UUID,
    operation: GovernanceOperation,
    change: DelegationInput,
    authorization: Authorization = None,
) -> Response:
    await _write_delegation(request, authorization, delegate, operation, change)
    return Response(status_code=204)


@router.delete("/delegations/{delegate}/{operation}", status_code=204)
async def remove_delegation(
    request: Request,
    delegate: UUID,
    operation: GovernanceOperation,
    authorization: Authorization = None,
) -> Response:
    await _write_delegation(request, authorization, delegate, operation, None)
    return Response(status_code=204)


async def _write_delegation(
    request: Request,
    authorization: str | None,
    delegate: UUID,
    operation: GovernanceOperation,
    change: DelegationInput | None,
) -> None:
    unavailable = "GOVERNANCE_NOT_AVAILABLE"
    scope, actor, engine = await governance_context(request, authorization, "bulk", unavailable)
    async with engine.begin() as conn:
        user = await require_operator(
            conn, scope, actor, "batch.commit", unavailable, admin_only=True
        )
        if delegate == user:
            raise DomainError(unavailable, 404)
        args = dict(scope.model_dump(), delegate=delegate, operation=operation)
        if change:
            row = await one(
                conn,
                """INSERT INTO authorization_governance_delegations
                    (tenant_id,business_id,workspace_id,user_id,operation,expires_at)
                    SELECT :tenant_id,:business_id,:workspace_id,id,:operation,:expiry
                    FROM enterprise_users WHERE tenant_id=:tenant_id AND id=:delegate AND enabled
                        AND role<>'admin' AND CAST(:expiry AS timestamptz)>clock_timestamp()
                    ON CONFLICT (tenant_id,business_id,workspace_id,user_id,operation)
                    DO UPDATE SET expires_at=EXCLUDED.expires_at,revoked_at=NULL
                    RETURNING user_id""",
                **args,
                expiry=change.expires_at,
            )
            if row is None:
                raise DomainError(unavailable, 404)
        else:
            await execute(
                conn,
                """UPDATE authorization_governance_delegations SET revoked_at=clock_timestamp()
                    WHERE tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
                    AND user_id=:delegate AND operation=:operation AND revoked_at IS NULL""",
                **args,
            )
        await audit_operation(
            conn, scope, user, "authorization.delegation.change", uuid4(), "accepted"
        )


async def _emergency_context(
    request: Request, authorization: str | None
) -> tuple[BusinessScope, Principal, EmergencyGovernance]:
    scope, actor, _ = await governance_context(
        request, authorization, "emergency", "EMERGENCY_APPROVAL_REQUIRED"
    )
    service = getattr(request.app.state, "emergency_governance", None)
    if not isinstance(service, EmergencyGovernance):
        raise DomainError("EMERGENCY_APPROVAL_REQUIRED", 404)
    return scope, actor, service


class EmergencyReference(BaseModel):
    id: UUID


class EmergencyExpiry(BaseModel):
    expires_at: AwareDatetime


@router.post("/emergency/requests", status_code=201)
async def request_emergency(
    request: Request,
    intent: EmergencyIntent,
    authorization: Authorization = None,
) -> EmergencyReference:
    scope, actor, service = await _emergency_context(request, authorization)
    return EmergencyReference(id=await service.request(scope, actor, intent))


@router.post("/emergency/requests/{identifier}/approve")
async def approve_emergency(
    identifier: UUID,
    request: Request,
    authorization: Authorization = None,
) -> EmergencyExpiry:
    scope, actor, service = await _emergency_context(request, authorization)
    return EmergencyExpiry(expires_at=await service.approve(scope, actor, identifier))


@router.post("/emergency/requests/{identifier}/revoke", status_code=204)
async def revoke_emergency(
    identifier: UUID,
    request: Request,
    authorization: Authorization = None,
) -> Response:
    scope, actor, service = await _emergency_context(request, authorization)
    await service.revoke(scope, actor, identifier)
    return Response(status_code=204)


@router.post("/emergency/requests/{identifier}/review", status_code=204)
async def review_emergency(
    identifier: UUID,
    request: Request,
    authorization: Authorization = None,
) -> Response:
    scope, actor, service = await _emergency_context(request, authorization)
    await service.review(scope, actor, identifier)
    return Response(status_code=204)
