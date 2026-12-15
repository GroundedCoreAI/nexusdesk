from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel, Field, SecretStr

from agent_platform.core_platform.platform_services.identity.local_admin import LocalAdmin
from agent_platform.core_platform.platform_services.persistence.audit_context import client_ip
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

from .access import identity_bindings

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
    # The minimum is enforced by ``validate_password`` under the active policy
    # (6 for simple, 12 for complex). Keep the schema bound at 6 so the policy
    # error codes reach the client instead of a generic schema error.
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
        "password_min_length": 6 if settings.password_policy == "simple" else 12,
    }


@router.post("/login")
async def login(body: LoginInput, request: Request):
    return await service(request).login(
        body.username,
        body.password.get_secret_value(),
        client_ip(request.scope) or "unknown",
        request.headers.get("user-agent", ""),
    )


@router.post("/logout", status_code=204)
async def logout(request: Request, authorization: Annotated[str | None, Header()] = None):
    await service(request).logout(bearer(authorization))
    return Response(status_code=204)


@router.post("/password", status_code=204)
async def password(
    body: PasswordInput, request: Request, authorization: Annotated[str | None, Header()] = None
):
    await service(request).change_password(
        bearer(authorization),
        body.old_password.get_secret_value(),
        body.new_password.get_secret_value(),
    )
    return Response(status_code=204)
