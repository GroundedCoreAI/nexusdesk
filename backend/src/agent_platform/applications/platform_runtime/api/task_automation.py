"""Personal work plans shared by Workspace and Console."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.task_automation import service
from agent_platform.business_capabilities.task_automation.schemas import (
    Plan,
    Replace,
    RunNow,
    Schedule,
    Transition,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.guards import (
    TeamTaskRead,
    TeamTaskSubmit,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError, audit
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.extension_contracts import BusinessScope

from .. import automation_targets
from .authorization import runtime_identity
from .deps import business, runtime

router = APIRouter(prefix="/task-plans", tags=["task-plans"])


def owner_context(request: Request, user: Principal) -> tuple[BusinessScope, dict]:
    if not runtime(request).settings.task_automation_enabled:
        raise DomainError("task_automation_disabled", 404)
    scope = persisted_scope(user.tenant, request.state.business_scope)
    identity = runtime_identity(request, user)
    if not identity or not user.can("team.task.read"):
        raise DomainError("task_plan_owner_required", 403)
    return scope, dict(
        **teams.scope_params(scope), owner=UUID(identity.principal_id), actor=user.actor
    )


@router.get("")
async def plans(
    request: Request,
    user: TeamTaskRead,
    offset: int = Query(0, ge=0),
    size: int = Query(25, ge=1, le=100),
) -> list[dict]:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.listing(c, owner, offset, size)


@router.post("/preview")
async def preview(request: Request, user: TeamTaskSubmit, body: Schedule) -> dict:
    owner_context(request, user)
    return {"upcoming": body.upcoming(datetime.now(UTC)), "timezone": body.timezone}


@router.get("/metrics")
async def plan_metrics(request: Request, user: TeamTaskRead) -> dict:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.metrics(c, owner)


@router.get("/{pid}")
async def detail(pid: UUID, request: Request, user: TeamTaskRead) -> dict:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.get(c, owner, pid)


def _employee_access(user: Principal, policy: str) -> None:
    if not all(user.can(action) for action in automation_targets.employee_actions(policy)):
        raise DomainError("task_plan_permission_revoked", 403)


async def _save(
    request: Request,
    user: Principal,
    body: Plan,
    pid: UUID | None = None,
    revision: int | None = None,
) -> dict:
    scope, owner = owner_context(request, user)
    services = business(request)
    async with services.agents.engine.begin() as c:
        team = await teams.get_team(c, scope, body.team_id, lock=True) if body.team_id else None
        if not team:
            _employee_access(user, body.session_policy)
        aid = team["default_agent_id"] if team else body.agent_id
        people = await automation_targets.resolve(
            services, c, scope, team, aid, {step.agent_id for step in body.assignments}, draft=True
        )
        row = await service.save(
            c,
            owner,
            body,
            team,
            people[aid]["published_version"],
            pid,
            revision,
            contributors=people,
        )
        await audit(
            c, user.tenant, user.actor, "task_plan.saved", row["id"], revision=row["revision"]
        )
        return row


@router.post("", status_code=201)
async def create(request: Request, user: TeamTaskSubmit, body: Plan) -> dict:
    return await _save(request, user, body)


@router.put("/{pid}")
async def replace(pid: UUID, request: Request, user: TeamTaskSubmit, body: Replace) -> dict:
    return await _save(request, user, body.plan, pid, body.revision)


@router.post("/{pid}/state")
async def change(pid: UUID, request: Request, user: TeamTaskSubmit, body: Transition) -> dict:
    scope, owner = owner_context(request, user)
    services = business(request)
    async with services.agents.engine.begin() as c:
        if body.action == "enable":
            current = await service.get(c, owner, pid)
            service.check_revision(current, body.revision)
            team = None
            if current["team_id"]:
                team = await teams.get_team(c, scope, current["team_id"], lock=True)
            else:
                _employee_access(user, current["session_policy"])
            await automation_targets.verify(
                services, runtime(request).settings, c, scope, team, current
            )
        row = await service.transition(c, await service.get(c, owner, pid, lock=True), body)
        await audit(
            c, user.tenant, user.actor, "task_plan." + body.action, pid, revision=row["revision"]
        )
        return row


@router.post("/{pid}/runs", status_code=202)
async def run_now(pid: UUID, request: Request, user: TeamTaskSubmit, body: RunNow) -> dict:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.begin() as c:
        plan = await service.get(c, owner, pid, lock=True)
        if plan["agent_id"]:
            _employee_access(user, plan["session_policy"])
        return await service.run_now(c, plan, body)


@router.get("/{pid}/runs")
async def runs(
    pid: UUID,
    request: Request,
    user: TeamTaskRead,
    offset: int = Query(0, ge=0),
    size: int = Query(25, ge=1, le=100),
) -> list[dict]:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.history(c, owner, pid, offset, size)


async def record_acceptance(
    request: Request, user: Principal, c: AsyncConnection, team: UUID, task: UUID
) -> None:
    settings = runtime(request).settings
    if settings.task_automation_enabled and settings.task_automation_events_enabled:
        identity = runtime_identity(request, user)
        if identity and user.can("team.task.read"):
            _, owner = owner_context(request, user)
            await service.accepted(c, owner, team, task)
