"""Team membership and default employee dispatch metadata."""

from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.extension_contracts import BusinessScope

ShortText = Annotated[str, Field(max_length=128)]


class TeamInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TeamMemberInput(TeamInput):
    agent_id: UUID
    role: str = Field(min_length=1, max_length=128)
    responsibility: str = Field(default="", max_length=100)


class TeamSettings(TeamInput):
    icon: int = Field(default=0, ge=0, le=7)
    type: ShortText = ""
    duties: list[ShortText] = Field(default_factory=list, max_length=20)
    app_ids: list[Annotated[int, Field(ge=0, le=4)]] = Field(default_factory=list, max_length=5)
    scope: str = Field(default="", max_length=200)
    channels: list[ShortText] = Field(default_factory=list, max_length=20)
    sla: ShortText = ""


class TeamDraft(TeamInput):
    name: str = Field(min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=200)
    identifier: str | None = Field(
        default=None, max_length=50, pattern=r"^[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)*$"
    )
    settings: TeamSettings = Field(default_factory=TeamSettings)
    members: list[TeamMemberInput] = Field(min_length=1, max_length=10)
    owner_agent_id: UUID | None = None
    owner_user_id: UUID | None = None
    default_agent_id: UUID

    @model_validator(mode="after")
    def validate_membership(self) -> "TeamDraft":
        ids = {member.agent_id for member in self.members}
        if len(ids) != len(self.members):
            raise ValueError("Duplicate team member")
        if self.default_agent_id not in ids:
            raise ValueError("The default employee must be a team member")
        if self.owner_agent_id is not None and self.owner_agent_id not in ids:
            raise ValueError("The AI owner must be a team member")
        if (self.owner_agent_id is None) == (self.owner_user_id is None):
            raise ValueError("Choose exactly one team owner")
        return self


class TeamUpdate(TeamDraft):
    revision: int = Field(ge=1)


class TeamTaskInput(TeamInput):
    id: UUID
    content: str = Field(min_length=1, max_length=8000)


_SCOPE = "tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace"
_TASK_FIELDS = "t.id,t.content,t.agent_name,t.run_id,t.created_at,r.status,r.output"


def scope_params(scope: BusinessScope) -> dict[str, str]:
    scope = persisted_scope(scope.tenant_id, scope)
    return {
        "tenant": scope.tenant_id,
        "business": scope.business_id,
        "workspace": scope.workspace_id,
    }


async def list_teams(c: AsyncConnection, scope: BusinessScope) -> list[dict]:
    return await many(
        c,
        """SELECT t.*, (SELECT count(*) FROM ai_team_members m WHERE m.team_id=t.id) AS member_count,
           coalesce(a.name,u.name) AS owner_name
           FROM (SELECT * FROM ai_teams WHERE """
        + _SCOPE
        + """) t
           LEFT JOIN agents a ON a.id=t.owner_agent_id
           LEFT JOIN enterprise_users u ON u.id=t.owner_user_id
           ORDER BY t.created_at DESC,t.id""",
        **scope_params(scope),
    )


async def get_team(
    c: AsyncConnection, scope: BusinessScope, team_id: UUID, *, lock: bool = False
) -> dict:
    return required(
        await one(
            c,
            "SELECT * FROM ai_teams WHERE id=:id AND " + _SCOPE + (" FOR UPDATE" if lock else ""),
            id=team_id,
            **scope_params(scope),
        ),
        "ai_team_not_found",
    )


async def team_detail(c: AsyncConnection, scope: BusinessScope, team_id: UUID) -> dict:
    team = await get_team(c, scope, team_id)
    team["members"] = await many(
        c,
        """SELECT m.agent_id,m.role,m.responsibility,a.name,a.published_version,
                  a.archived,a.work_enabled
           FROM ai_team_members m JOIN agents a ON a.id=m.agent_id AND a.tenant_id=m.tenant_id
           WHERE m.team_id=:id ORDER BY m.position""",
        id=team_id,
    )
    owner = (
        await one(
            c,
            "SELECT name FROM enterprise_users WHERE tenant_id=:tenant AND id=:id",
            tenant=scope.tenant_id,
            id=team["owner_user_id"],
        )
        if team["owner_user_id"]
        else None
    )
    team["owner_name"] = (
        owner["name"]
        if owner
        else next(
            (
                member["name"]
                for member in team["members"]
                if member["agent_id"] == team["owner_agent_id"]
            ),
            None,
        )
    )
    return team


async def team_options(c: AsyncConnection, scope: BusinessScope) -> dict:
    agents = await many(
        c,
        """SELECT a.id,a.name,a.description,a.published_version,a.work_enabled,
                  p.job_title,p.job_description,p.employee_no
           FROM (SELECT * FROM agents WHERE """
        + _SCOPE
        + """) a
           LEFT JOIN agent_profiles p ON p.agent_id=a.id AND p.tenant_id=a.tenant_id
           WHERE NOT a.archived ORDER BY a.name,a.id""",
        **scope_params(scope),
    )
    owners = await many(
        c,
        "SELECT id,name FROM enterprise_users WHERE tenant_id=:tenant AND enabled ORDER BY name,id",
        tenant=scope.tenant_id,
    )
    return {"agents": agents, "owners": owners}


async def save_team(
    c: AsyncConnection,
    scope: BusinessScope,
    actor: str,
    body: TeamDraft,
    team_id: UUID | None = None,
) -> dict:
    scope_data = scope_params(scope)
    if team_id is not None:
        current = await get_team(c, scope, team_id, lock=True)
        if not isinstance(body, TeamUpdate) or current["revision"] != body.revision:
            raise DomainError("ai_team_revision_conflict", 409)
    ids = [member.agent_id for member in body.members]
    eligible = await many(
        c,
        "SELECT id,published_version,work_enabled FROM agents WHERE "
        + _SCOPE
        + " AND id=ANY(CAST(:ids AS uuid[])) AND NOT archived ORDER BY id FOR SHARE",
        ids=ids,
        **scope_data,
    )
    if len(eligible) != len(ids):
        raise DomainError("ai_team_member_unavailable", 422)
    default = next(agent for agent in eligible if agent["id"] == body.default_agent_id)
    if not default["published_version"] or not default["work_enabled"]:
        raise DomainError("ai_team_executor_unavailable", 409)
    if body.owner_user_id and not await one(
        c,
        "SELECT id FROM enterprise_users WHERE tenant_id=:tenant AND id=:id AND enabled FOR SHARE",
        tenant=scope.tenant_id,
        id=body.owner_user_id,
    ):
        raise DomainError("ai_team_owner_unavailable", 422)
    fields = {
        "name": body.name,
        "description": body.description,
        "identifier": body.identifier,
        "settings": body.settings.model_dump_json(),
        "default": body.default_agent_id,
        "ai": body.owner_agent_id,
        "human": body.owner_user_id,
    }
    updating = team_id is not None
    team_id = team_id or uuid4()
    try:
        if updating:
            await execute(
                c,
                """UPDATE ai_teams SET name=:name,description=:description,identifier=:identifier,
                   settings=CAST(:settings AS jsonb),default_agent_id=:default,
                   owner_agent_id=:ai,owner_user_id=:human,revision=revision+1 WHERE id=:id""",
                id=team_id,
                **fields,
            )
            await execute(
                c,
                "DELETE FROM ai_team_members WHERE team_id=:id AND NOT (agent_id=ANY(CAST(:ids AS uuid[])))",
                id=team_id,
                ids=ids,
            )
        else:
            await execute(
                c,
                """INSERT INTO ai_teams
                   (id,tenant_id,business_id,workspace_id,created_by,name,description,identifier,
                    settings,default_agent_id,owner_agent_id,owner_user_id)
                   VALUES (:id,:tenant,:business,:workspace,:actor,:name,:description,:identifier,
                           CAST(:settings AS jsonb),:default,:ai,:human)""",
                id=team_id,
                actor=actor,
                **scope_data,
                **fields,
            )
        for position, member in enumerate(body.members):
            await execute(
                c,
                """INSERT INTO ai_team_members (tenant_id,team_id,agent_id,role,responsibility,position)
                   VALUES (:tenant,:id,:agent_id,:role,:responsibility,:position)
                   ON CONFLICT (team_id,agent_id) DO UPDATE SET role=EXCLUDED.role,
                     responsibility=EXCLUDED.responsibility,position=EXCLUDED.position""",
                tenant=scope.tenant_id,
                id=team_id,
                position=position,
                **member.model_dump(),
            )
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise DomainError("ai_team_identifier_exists", 409) from exc
        raise
    await audit(
        c, scope.tenant_id, actor, "ai_team.updated" if updating else "ai_team.created", team_id
    )
    return await team_detail(c, scope, team_id)


async def team_tasks(c: AsyncConnection, team_id: UUID, actor: str) -> list[dict]:
    return await many(
        c,
        "SELECT " + _TASK_FIELDS + " FROM ai_team_tasks t LEFT JOIN runtime_runs r ON r.id=t.run_id"
        " WHERE t.team_id=:team AND t.created_by=:actor ORDER BY t.created_at DESC,t.id LIMIT 100",
        team=team_id,
        actor=actor,
    )


async def get_task(c: AsyncConnection, team_id: UUID, task_id: UUID, actor: str) -> dict | None:
    return await one(
        c,
        "SELECT " + _TASK_FIELDS + " FROM ai_team_tasks t LEFT JOIN runtime_runs r ON r.id=t.run_id"
        " WHERE t.team_id=:team AND t.id=:id AND t.created_by=:actor",
        team=team_id,
        id=task_id,
        actor=actor,
    )
