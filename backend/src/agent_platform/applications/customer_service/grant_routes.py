"""Authenticated management endpoints for query grants."""

from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Annotated
from uuid import UUID

import yaml
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

from agent_platform.applications.customer_service.menu_registry import menu_registry
from agent_platform.business_capabilities.customer_service.governed_metrics import GovernedRunCount
from agent_platform.business_capabilities.customer_service.service_apps.tab_authorization import (
    PublishedExperienceAuthorization,
)
from agent_platform.business_capabilities.skill_library.query_authorization import (
    SkillQueryAuthorization,
)
from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
from agent_platform.core_platform.platform_services.identity.access import Principal, principal
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.extension_contracts import BusinessScope

router = APIRouter(prefix="/authorization/grants", tags=["authorization"])

# This artifact ships with the application. Neither path nor content is supplied by callers.
with Path(__file__).with_name("authorization_allowlist.yaml").open(encoding="utf-8") as manifest:
    _REVIEWED_RESOURCES = yaml.safe_load(manifest)["resources"]


async def _context(
    request: Request, authorization: str | None
) -> tuple[BusinessScope, Principal | None, GrantRepository]:
    try:
        actor = await principal(request, authorization)
    except HTTPException as exc:
        if exc.status_code not in (401, 403):
            raise
        actor = None
    scope = persisted_scope(request.app.state.settings.tenant_id, request.state.business_scope)
    if actor is not None and scope != request.state.business_scope:
        # An implicit default workspace was not checked by the identity dependency.
        await request.app.state.scope_catalog.validate(scope)
    return scope, actor, grant_repository(request)


def grant_repository(request: Request) -> GrantRepository:
    engine = request.app.state.runtime.repository.engine
    settings = request.app.state.settings
    skill = SkillQueryAuthorization(engine, settings)
    metric = GovernedRunCount(engine, settings)
    tab = PublishedExperienceAuthorization(engine, settings)
    return GrantRepository(
        engine,
        resolve_skill=skill.resolve_grant,
        resolve_metric=metric.resolve_grant,
        resolve_access=tab.resolve_grant,
        resolve_menu=lambda key: any(
            leaf.resource_id == key and leaf.enabled
            for leaf in menu_registry(request.app.state.runtime)
        ),
        tool_pilot_scope=settings.knowledge_directory_scope.scope
        if settings.knowledge_runtime_enabled and settings.knowledge_directory_scope
        else None,
    )


@router.post("", status_code=201)
async def create_grant(
    grant: GrantInput, request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, UUID]:
    scope, actor, repository = await _context(request, authorization)
    return {"id": await repository.create(scope, actor, grant)}


@router.post("/seed", status_code=201)
async def seed_grants(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, list[UUID]]:
    scope, actor, repository = await _context(request, authorization)
    grants: list[GrantInput] = []
    for item in _REVIEWED_RESOURCES:
        if (
            item["review_status"] != "approved"
            or not item["approved_by"]
            or not isinstance(item["effective_date"], date)
            or item["action"] != "INVOKE"
        ):
            continue
        for role in item["roles"]:
            grants.append(
                GrantInput(
                    subject_type="ROLE",
                    subject_id=role,
                    resource_id=item["key"],
                    resource_version=item["tool_version"],
                    effect=item["effect"],
                    effective_at=datetime.combine(item["effective_date"], time.min, UTC),
                    reason="REVIEWED_SEED",
                ),
            )
    return {"ids": await repository.create_many(scope, actor, tuple(grants))}


@router.put("/readiness", status_code=204)
async def prepare_readiness(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> Response:
    scope, actor, repository = await _context(request, authorization)
    settings = request.app.state.settings
    if settings.authorization_mode != "shadow" or settings.authorization_readiness_id is None:
        raise DomainError("ENFORCE_NOT_READY", 409)
    await repository.change_readiness(scope, actor, settings.authorization_readiness_id)
    return Response(status_code=204)


@router.delete("/readiness", status_code=204)
async def clear_readiness(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> Response:
    scope, actor, repository = await _context(request, authorization)
    await repository.change_readiness(scope, actor, None)
    return Response(status_code=204)


class TicketQueryAvailability(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


@router.put("/ticket-query", status_code=204)
async def set_ticket_query_availability(
    change: TicketQueryAvailability,
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Response:
    scope, actor, repository = await _context(request, authorization)
    await repository.set_ticket_query_enabled(scope, actor, change.enabled)
    return Response(status_code=204)


@router.delete("/{grant_id}", status_code=204)
async def revoke_grant(
    grant_id: UUID, request: Request, authorization: Annotated[str | None, Header()] = None
) -> Response:
    scope, actor, repository = await _context(request, authorization)
    await repository.revoke(scope, actor, grant_id)
    return Response(status_code=204)
