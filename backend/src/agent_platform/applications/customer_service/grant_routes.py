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
        approved_calculator=request.app.state.runtime.groups.business.skill_sandbox.approved_actor,
        resolve_metric=metric.resolve_grant,
        resolve_access=tab.resolve_grant,
        resolve_menu=lambda key: any(
            leaf.resource_id == key and leaf.enabled
            for leaf in menu_registry(request.app.state.runtime)
        ),
        # A configured directory scope is what makes the deployment run a
        # protected knowledge runtime; no separate switch gates the pilot scope.
        tool_pilot_scope=settings.knowledge_directory_scope.scope
        if settings.knowledge_directory_scope is not None
        else None,
    )


@router.post("", status_code=201)
async def create_grant(
    grant: GrantInput, request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, UUID]:
    scope, actor, repository = await _context(request, authorization)
    return {"id": await repository.create(scope, actor, grant)}


def reviewed_grant_inputs() -> list[GrantInput]:
    """The reviewed permission baseline packaged with this business application."""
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
    return grants


async def provision_reviewed_grants(engine, settings) -> list[UUID]:
    """Apply the packaged reviewed baseline to the deployment scope."""
    repository = GrantRepository(
        engine,
        tool_pilot_scope=settings.knowledge_directory_scope.scope
        if settings.knowledge_directory_scope is not None
        else None,
    )
    scope = persisted_scope(settings.tenant_id, settings.authorization_governance_scope)
    return await repository.provision_reviewed(scope, tuple(reviewed_grant_inputs()))


@router.post("/seed", status_code=201)
async def seed_grants(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, list[UUID]]:
    scope, actor, repository = await _context(request, authorization)
    return {"ids": await repository.create_many(scope, actor, tuple(reviewed_grant_inputs()))}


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
