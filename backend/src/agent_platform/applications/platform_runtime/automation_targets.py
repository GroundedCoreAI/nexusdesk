"""Scoped executor resolution for plan editing, activation and delivery."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.task_automation.guardrails import check_resources
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.extension_contracts import BusinessScope

from . import team_dispatch
from .service_groups import BusinessCapabilityServices


def employee_actions(policy: str) -> set[str]:
    actions = {"runtime.run", "conversation.write"}
    if policy != "new_session":
        actions.add("conversation.read")
    return actions


async def resolve(
    services: BusinessCapabilityServices,
    c: AsyncConnection,
    scope: BusinessScope,
    team: dict | None,
    executor: UUID,
    contributors: set[UUID],
    *,
    draft: bool = False,
) -> dict[UUID, dict]:
    if team:
        if executor != team["default_agent_id"]:
            raise DomainError("ai_team_executor_changed", 409)
        if contributors or not draft:
            return await team_dispatch.participants(
                services, c, scope, team, contributors | {executor}
            )
    people = await teams.executors(c, scope, [executor], lock=True, include_protocol=True)
    person = people.get(executor)
    if not person:
        raise DomainError("ai_team_executor_unavailable", 409)
    # Workspace employees may use ReAct. Team members require a verified Codex lane.
    if (
        not team
        and person["protocol"] == "react"
        and person["work_enabled"]
        and not person["archived"]
        and person["published_version"]
    ):
        return people
    if not draft:
        await team_dispatch.diagnose(services, c, scope, people)
    if not person["executor_eligible"]:
        raise DomainError(person["executor_block_reason"] or "ai_team_executor_unavailable", 409)
    return people


async def verify(
    services: BusinessCapabilityServices,
    settings: Settings,
    c: AsyncConnection,
    scope: BusinessScope,
    team: dict | None,
    plan: dict,
) -> dict:
    if team and team["revision"] != plan["team_revision"]:
        raise DomainError("ai_team_executor_changed", 409)
    if plan["schedule"]["kind"] == "accepted" and not settings.task_automation_events_enabled:
        raise DomainError("task_plan_event_disabled", 403)
    pins = {UUID(step["agent_id"]): step["version"] for step in plan["assignments"]}
    executor = plan["executor_id"]
    people = await resolve(services, c, scope, team, executor, set(pins))
    pins[executor] = plan["executor_version"]
    for aid, version in pins.items():
        if people[aid]["published_version"] != version:
            raise DomainError("ai_team_executor_changed", 409)
        if settings.task_automation_executors.get(str(aid)) != version:
            raise DomainError("task_plan_executor_denied", 403)
    policy = plan["guardrails"]
    if any(key.startswith("allowed_") for key in policy):
        versions = await many(
            c,
            """SELECT a.id,v.config FROM agents a JOIN agent_versions v
             ON v.agent_id=a.id AND v.version=a.published_version
             WHERE a.id=ANY(CAST(:ids AS uuid[])) AND a.tenant_id=:tenant
             AND a.business_id=:business AND a.workspace_id=:workspace""",
            ids=list(pins),
            **teams.scope_params(scope),
        )
        if len(versions) != len(pins):
            raise DomainError("ai_team_executor_unavailable", 409)
        for version in versions:
            check_resources(policy, version["config"])
    return people[executor]
