"""Identity endpoints that describe the authenticated principal."""

from fastapi import APIRouter

from agent_platform.core_platform.platform_services.identity.access import Reader

router = APIRouter(tags=["platform"])


@router.get("/me")
async def me(user: Reader):
    return {
        "tenant": user.tenant,
        "role": user.role,
        "actor": user.actor,
        "name": user.display_name,
        "user_id": user.user_id,
        "auth_source": user.auth_source,
        "session_id": user.session_id,
        "business_id": user.business_id,
        "workspace_id": user.workspace_id,
        "permissions": sorted(user.permissions),
    }


__all__ = ["router"]
