from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel, Field, SecretStr

from agent_platform.core_platform.platform_services.identity.local_admin import (
    LocalAdmin,
    password_min_length,
)
from agent_platform.core_platform.platform_services.persistence.audit_context import client_ip
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

from .access import identity_bindings
from .web_session import (
    browser_token,
    check_browser,
    clear_browser_session,
    proof,
    resolve_browser,
    set_browser_session,
)

web_router = APIRouter(prefix="/auth/web", tags=["web-auth"])

router = APIRouter(prefix="/auth/local", tags=["local-admin"])


def service(request):
    bindings = identity_bindings(request)
    settings = request.app.state.settings
    return LocalAdmin(bindings.engine, settings.tenant_id, settings.password_policy)


def bearer(value):
    if not value or not value.startswith("Bearer local_"):
        raise DomainError("invalid_local_session", 401)
    return value[7:]


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


class PasswordInput(BaseModel):
    old_password: SecretStr = Field(min_length=1, max_length=128)
    # The service enforces the higher minimum for complex policies.
    new_password: SecretStr = Field(min_length=6, max_length=128)


@router.get("/status")
async def status(request: Request):
    settings = request.app.state.settings
    local = service(request)
    async with local.engine.connect() as c:
        initialized = bool(
            await one(
                c, "SELECT user_id FROM local_admin_credentials WHERE tenant_id=:t", t=local.tenant
            )
        )
    return {
        "initialized": initialized,
        "development_access": not initialized
        and not settings.api_token
        and settings.environment == "development",
        "password_policy": settings.password_policy,
        "password_min_length": password_min_length(settings.password_policy),
    }


@router.post("/login")
async def login(body: LoginInput, request: Request):
    return await service(request).login(
        body.username,
        body.password.get_secret_value(),
        client_ip(request.scope) or "unknown",
        request.headers.get("user-agent", ""),
    )


@web_router.post("/login")
async def web_login(body: LoginInput, request: Request, response: Response) -> dict[str, str]:
    check_browser(request)
    session = await login(body, request)
    token = session["access_token"]
    set_browser_session(request, response, token)
    return {"proof": proof(token)}


@web_router.get("/session")
async def web_session(request: Request, response: Response) -> dict[str, str]:
    """Bootstrap only. /me validates expiry, revocation and workspace permissions."""
    check_browser(request)
    response.headers["Cache-Control"] = "no-store"
    token = browser_token(request)
    return {"proof": proof(token) if token else ""}


def ended(request: Request, authorization: str | None) -> Response:
    response = Response(status_code=204)
    if (authorization or "").startswith("Bearer web_"):
        clear_browser_session(request, response)
    return response


@router.post("/logout", status_code=204)
async def logout(request: Request, authorization: Annotated[str | None, Header()] = None):
    await service(request).logout(bearer(resolve_browser(request, authorization)))
    return ended(request, authorization)


@router.post("/password", status_code=204)
async def password(
    body: PasswordInput, request: Request, authorization: Annotated[str | None, Header()] = None
):
    await service(request).change_password(
        bearer(resolve_browser(request, authorization)),
        body.old_password.get_secret_value(),
        body.new_password.get_secret_value(),
    )
    return ended(request, authorization)
