import hashlib
import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.extension_contracts import IdentityBindings

from .context import ExecutionContext
from .permissions import permissions_for


def identity_bindings(request: Request) -> IdentityBindings:
    return request.app.state.runtime.identity


async def _validate_business_scope(request: Request) -> None:
    """Validate an authenticated request's business/workspace scope.

    The application middleware intentionally defers this check when an
    Authorization header is present so invalid credentials are reported as
    authentication failures first.  Once the principal is authenticated, the
    scope is checked before the principal is exposed to route handlers.
    """

    scope = getattr(request.state, "business_scope", None)
    catalog = getattr(request.app.state, "scope_catalog", None)
    if scope is None:
        return
    if scope.business_id is None:
        # A workspace is only meaningful inside a business. Without one there
        # is nothing to validate, so fail closed instead of skipping silently.
        if scope.workspace_id:
            raise HTTPException(status_code=403, detail="business_scope_required")
        return
    if catalog is None:
        return
    await catalog.validate(scope)


@dataclass(frozen=True)
class Principal:
    tenant: str
    role: str
    actor: str
    user_id: str | None = None
    auth_source: str = "service"
    session_id: str | None = None
    business_id: str | None = None
    workspace_id: str | None = None
    # Human-readable label for the account (enterprise_users.name /
    # staff_accounts.name). None for machine principals such as service tokens,
    # which have no user record behind them.
    display_name: str | None = None

    @property
    def permissions(self) -> frozenset[str]:
        return permissions_for(self.role)

    def can(self, permission: str) -> bool:
        return permission in self.permissions

    def execution_context(self) -> ExecutionContext:
        return ExecutionContext(
            self.tenant,
            self.actor,
            frozenset({self.role}),
            business_id=self.business_id,
            workspace_id=self.workspace_id,
        )


async def principal(request: Request, authorization: Annotated[str | None, Header()] = None):
    settings = request.app.state.settings
    scope = getattr(request.state, "business_scope", None)
    business_id = scope.business_id if scope else None
    workspace_id = scope.workspace_id if scope else None
    if (authorization or "").startswith("Bearer local_"):
        from agent_platform.core_platform.platform_services.persistence.store import DomainError

        from .local_admin import LocalAdmin

        engine = identity_bindings(request).engine
        try:
            async with engine.begin() as c:
                session = await LocalAdmin(engine, settings.tenant_id).session(c, authorization[7:])
                await execute(
                    c,
                    """UPDATE local_admin_sessions SET last_seen_at=now()
                    WHERE id=:id AND last_seen_at<now()-interval '1 minute'""",
                    id=session["session_id"],
                )
                await execute(
                    c,
                    """UPDATE enterprise_users SET last_active_at=now()
                    WHERE id=:u AND (last_active_at IS NULL
                    OR last_active_at<now()-interval '1 minute')""",
                    u=session["user_id"],
                )
            if session["must_change_password"] and settings.require_password_change:
                raise DomainError("default_password_change_required", 403)
            principal_value = Principal(
                settings.tenant_id,
                session["role"],
                "enterprise:" + str(session["user_id"]),
                user_id=str(session["user_id"]),
                auth_source="local",
                session_id=str(session["session_id"]),
                business_id=business_id,
                workspace_id=workspace_id,
                display_name=session["name"],
            )
            await _validate_business_scope(request)
            # R-13: expose the resolved trusted principal to application-level
            # error handlers (the 422 forged-field audit reads tenant/actor
            # from here — never from request input). Dependencies have already
            # run by the time a body-validation error is raised, so any row
            # written for a rejected request describes an authenticated face.
            request.state.principal = principal_value
            return principal_value
        except DomainError as exc:
            raise HTTPException(exc.status, exc.code) from None
    if (authorization or "").startswith("Bearer ssow_"):
        from agent_platform.core_platform.platform_services.persistence.store import DomainError

        enterprise = identity_bindings(request).enterprise
        try:
            async with enterprise.engine.begin() as c:
                session = await enterprise.validate_session(c, token=authorization[7:])
                await execute(
                    c,
                    """UPDATE enterprise_sessions SET last_seen_at=now()
                    WHERE id=:id AND last_seen_at<now()-interval '1 minute'""",
                    id=session["id"],
                )
                await execute(
                    c,
                    """UPDATE enterprise_users SET last_active_at=now()
                    WHERE id=:u AND (last_active_at IS NULL
                    OR last_active_at<now()-interval '1 minute')""",
                    u=session["user_id"],
                )
            if session["app_id"]:
                raise DomainError("invalid_enterprise_session", 401)
            principal_value = Principal(
                settings.tenant_id,
                session["role"],
                "enterprise:" + str(session["user_id"]),
                user_id=str(session["user_id"]),
                auth_source="sso",
                business_id=business_id,
                workspace_id=workspace_id,
                session_id=str(session["id"]),
                display_name=session["name"],
            )
            await _validate_business_scope(request)
            # R-13: expose the resolved trusted principal to application-level
            # error handlers (the 422 forged-field audit reads tenant/actor
            # from here — never from request input). Dependencies have already
            # run by the time a body-validation error is raised, so any row
            # written for a rejected request describes an authenticated face.
            request.state.principal = principal_value
            return principal_value
        except DomainError as exc:
            raise HTTPException(exc.status, exc.code) from None
    for role, token in [
        ("admin", settings.api_token),
        ("operator", settings.operator_api_token),
        ("viewer", settings.viewer_api_token),
    ]:
        if token and hmac.compare_digest(
            (authorization or "").encode(), ("Bearer " + token.get_secret_value()).encode()
        ):
            principal_value = Principal(
                settings.tenant_id,
                role,
                role,
                auth_source="service_token",
                business_id=business_id,
                workspace_id=workspace_id,
            )
            await _validate_business_scope(request)
            # R-13: expose the resolved trusted principal to application-level
            # error handlers (the 422 forged-field audit reads tenant/actor
            # from here — never from request input). Dependencies have already
            # run by the time a body-validation error is raised, so any row
            # written for a rejected request describes an authenticated face.
            request.state.principal = principal_value
            return principal_value
    if (authorization or "").startswith("Bearer staff_"):
        digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
        async with identity_bindings(request).engine.connect() as c:
            staff = await one(
                c,
                "SELECT id,name,role FROM staff_accounts WHERE tenant_id=:t AND token_hash=:hash AND enabled",
                t=settings.tenant_id,
                hash=digest,
            )
        if staff:
            principal_value = Principal(
                settings.tenant_id,
                staff["role"],
                "staff:" + str(staff["id"]),
                auth_source="service_credential",
                business_id=business_id,
                workspace_id=workspace_id,
                display_name=staff["name"],
            )
            await _validate_business_scope(request)
            # R-13: expose the resolved trusted principal to application-level
            # error handlers (the 422 forged-field audit reads tenant/actor
            # from here — never from request input). Dependencies have already
            # run by the time a body-validation error is raised, so any row
            # written for a rejected request describes an authenticated face.
            request.state.principal = principal_value
            return principal_value
        raise HTTPException(401, "invalid_api_token")
    if not settings.api_token and settings.environment == "development" and not authorization:
        async with identity_bindings(request).engine.connect() as c:
            initialized = await one(
                c,
                "SELECT user_id FROM local_admin_credentials WHERE tenant_id=:t",
                t=settings.tenant_id,
            )
        if not initialized:
            principal_value = Principal(
                settings.tenant_id,
                "admin",
                "local-development",
                auth_source="development",
                business_id=business_id,
                workspace_id=workspace_id,
            )
            await _validate_business_scope(request)
            # R-13: expose the resolved trusted principal to application-level
            # error handlers (the 422 forged-field audit reads tenant/actor
            # from here — never from request input). Dependencies have already
            # run by the time a body-validation error is raised, so any row
            # written for a rejected request describes an authenticated face.
            request.state.principal = principal_value
            return principal_value
    raise HTTPException(401, "invalid_api_token")


def require(*roles):
    def dependency(user: Annotated[Principal, Depends(principal)]):
        if user.role not in roles:
            raise HTTPException(403, "insufficient_role")
        return user

    return dependency


def require_permission(permission: str):
    def dependency(user: Annotated[Principal, Depends(principal)]):
        if not user.can(permission):
            raise HTTPException(403, "insufficient_permission")
        return user

    return dependency


Admin = Annotated[Principal, Depends(require("admin"))]
ExtensionAdmin = Annotated[Principal, Depends(require_permission("extension.manage"))]
Operator = Annotated[Principal, Depends(require("admin", "operator"))]
Reader = Annotated[Principal, Depends(principal)]
