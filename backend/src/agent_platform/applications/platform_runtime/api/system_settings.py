"""Tenant administration of non-secret operational defaults."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from agent_platform.core_platform.platform_services.identity.guards import (
    SettingsManage,
    SettingsRead,
)
from agent_platform.core_platform.platform_services.persistence.store import many
from agent_platform.core_platform.platform_services.platform_settings.managed import (
    MODELS,
    change,
    defaults,
    read_group,
    visible_overrides,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope

router = APIRouter(prefix="/system/settings")


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=0)


class Update(Version):
    values: dict[str, object]


class Rollback(Version):
    target: int = Field(gt=0)


@router.get("")
async def groups(user: SettingsManage):
    return list(MODELS)


@router.get("/preferences")
async def preferences(request: Request, user: SettingsRead):
    async with request.app.state.runtime.repository.engine.connect() as conn:
        return await read_group(
            conn,
            request.app.state.settings,
            "general",
            persisted_scope(user.tenant, request.state.business_scope),
        )


@router.get("/{group}")
async def get_group(request: Request, group: str, user: SettingsManage):
    async with request.app.state.runtime.repository.engine.connect() as conn:
        return await read_group(
            conn,
            request.app.state.settings,
            group,
            persisted_scope(user.tenant, request.state.business_scope),
        )


@router.get("/{group}/revisions")
async def history(request: Request, group: str, user: SettingsManage):
    settings = request.app.state.settings
    defaults(settings, group)
    async with request.app.state.runtime.repository.engine.connect() as conn:
        rows = await many(
            conn,
            """SELECT version,actor,operation,created_at,overrides
            FROM system_setting_revisions WHERE tenant_id=:t AND group_key=:g
            ORDER BY version DESC LIMIT 100""",
            t=settings.tenant_id,
            g=group,
        )
        scope = persisted_scope(user.tenant, request.state.business_scope)
        return [
            {**row, "overrides": visible_overrides(group, row["overrides"], scope)} for row in rows
        ]


async def write(request, group, user, body, operation):
    state = request.app.state
    return await change(
        state.runtime.repository.engine,
        state.settings,
        group,
        user.user_id or user.actor,
        body.version,
        operation,
        getattr(body, "values", {}),
        getattr(body, "target", None),
        scope=persisted_scope(user.tenant, request.state.business_scope),
    )


@router.put("/{group}")
async def update(request: Request, group: str, body: Update, user: SettingsManage):
    return await write(request, group, user, body, "update")


@router.post("/{group}/reset")
async def reset(request: Request, group: str, body: Version, user: SettingsManage):
    return await write(request, group, user, body, "reset")


@router.post("/{group}/rollback")
async def rollback(request: Request, group: str, body: Rollback, user: SettingsManage):
    return await write(request, group, user, body, "rollback")
