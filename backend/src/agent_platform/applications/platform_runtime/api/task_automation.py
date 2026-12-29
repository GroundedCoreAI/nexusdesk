"""Personal work plans shared by Workspace and Console."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.task_automation import guardrails, service
from agent_platform.business_capabilities.task_automation.schemas import (
    Approval,
    Plan,
    Replace,
    RunNow,
    Schedule,
    Transition,
)
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.identity.guards import (
    AuditRead,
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
    q: str = Query("", max_length=120),
    state: Literal["draft", "enabled", "paused", "finished", "archived"] | None = None,
    offset: int = Query(0, ge=0),
    size: int = Query(25, ge=1, le=100),
) -> list[dict]:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.listing(c, owner, offset, size, q.strip(), state)


@router.post("/preview")
async def preview(request: Request, user: TeamTaskSubmit, body: Schedule) -> dict:
    owner_context(request, user)
    return {"upcoming": body.upcoming(datetime.now(UTC)), "timezone": body.timezone}


@router.get("/metrics")
async def plan_metrics(request: Request, user: TeamTaskRead) -> dict:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        return await service.metrics(c, owner)


@router.get("/approvals")
async def pending_approvals(
    request: Request,
    user: TeamTaskSubmit,
    offset: int = Query(0, ge=0),
    size: int = Query(25, ge=1, le=100),
) -> list[dict]:
    _, owner = owner_context(request, user)
    if not user.can("approval.process"):
        raise DomainError("insufficient_permission", 403)
    async with business(request).agents.engine.connect() as c:
        return await service.approvals(c, owner, offset, size)


@router.get("/monitor")
async def monitor(request: Request, user: AuditRead) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    settings = runtime(request).settings
    async with business(request).agents.engine.connect() as c:
        data = await service.monitor(
            c, teams.scope_params(scope), settings.task_automation_executors
        )
    return dict(
        **data,
        automation=settings.task_automation_enabled,
        events_enabled=settings.task_automation_events_enabled,
        embedded=settings.embedded_worker,
        poll_seconds=settings.scheduler_poll_seconds,
    )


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
        previous = {}
        if pid:
            current = await service.get(c, owner, pid)
            service.check_revision(current, revision)
            previous = current["guardrails"]
        if previous and "guardrails" not in body.model_fields_set:
            raise DomainError("task_plan_guardrails_required", 409)
        if "each_run" in (
            previous.get("approval_mode"),
            body.guardrails.approval_mode,
        ) and not user.can("approval.process"):
            raise DomainError("insufficient_permission", 403)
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
            c,
            user.tenant,
            user.actor,
            "task_plan.saved",
            row["id"],
            revision=row["revision"],
            executor_id=row["executor_id"],
            executor_version=row["executor_version"],
            guardrails=row["guardrails"],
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
            if current["guardrails"].get("approval_mode") == "each_run" and not user.can(
                "approval.process"
            ):
                raise DomainError("insufficient_permission", 403)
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


@router.get("/{pid}/runs/{occurrence_id}")
async def invocation(pid: UUID, occurrence_id: UUID, request: Request, user: TeamTaskRead) -> dict:
    _, owner = owner_context(request, user)
    async with business(request).agents.engine.connect() as c:
        rows = await service.history(
            c, owner, pid, 0, 1, occurrence_id=occurrence_id, runtime_read=user.can("runtime.read")
        )
        if not rows:
            raise DomainError("task_plan_run_not_found", 404)
        return rows[0]


@router.get("/{pid}/usage")
async def usage(pid: UUID, request: Request, user: TeamTaskRead) -> dict:
    _, owner = owner_context(request, user)
    if not user.can("runtime.read"):
        raise DomainError("insufficient_permission", 403)
    async with business(request).agents.engine.connect() as c:
        totals = await guardrails.usage(c, await service.get(c, owner, pid))
        return {**totals, "tokens": int(totals["tokens"])}


@router.post("/{pid}/runs/{occurrence_id}/approval")
async def review(
    pid: UUID, occurrence_id: UUID, body: Approval, request: Request, user: TeamTaskSubmit
) -> dict:
    _, owner = owner_context(request, user)
    if not user.can("approval.process"):
        raise DomainError("insufficient_permission", 403)
    async with business(request).agents.engine.begin() as c:
        plan = await service.get(c, owner, pid, lock=True)
        return await service.review(c, plan, occurrence_id, body)


async def record_acceptance(
    request: Request, user: Principal, c: AsyncConnection, team: UUID, task: UUID
) -> None:
    settings = runtime(request).settings
    if settings.task_automation_enabled and settings.task_automation_events_enabled:
        identity = runtime_identity(request, user)
        if identity and user.can("team.task.read"):
            _, owner = owner_context(request, user)
            await service.accepted(c, owner, team, task)
