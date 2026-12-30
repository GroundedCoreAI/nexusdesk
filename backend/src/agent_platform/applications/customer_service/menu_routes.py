"""Scoped menu catalog and authenticated viewer decisions."""

from fastapi import APIRouter, Request

from agent_platform.applications.customer_service.authorization_console_routes import (
    workspace_admin,
)
from agent_platform.applications.customer_service.menu_registry import menu_registry
from agent_platform.core_platform.authorization.menu_access import menu_decisions
from agent_platform.core_platform.platform_services.i18n import request_locale
from agent_platform.core_platform.platform_services.identity.access import Authenticated
from agent_platform.core_platform.platform_services.identity.guards import RoleManage
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope

router = APIRouter(prefix="/authorization/workspace", tags=["workspace-authorization"])


@router.get("/menus")
async def menus(request: Request, user: RoleManage) -> dict:
    async with workspace_admin(request, user) as (conn, scope):
        leaves = tuple(
            leaf
            for leaf in menu_registry(request.app.state.runtime, locale=request_locale(request))
            if leaf.enabled
        )
        return await menu_decisions(conn, scope, user, leaves)


@router.get("/menu-access")
async def menu_access(request: Request, user: Authenticated) -> dict:
    runtime = request.app.state.runtime
    scope = persisted_scope(user.tenant, request.state.business_scope)
    if scope != request.state.business_scope:
        await request.app.state.scope_catalog.validate(scope)
    async with runtime.repository.engine.connect() as conn:
        return await menu_decisions(
            conn, scope, user, menu_registry(runtime, locale=request_locale(request))
        )
