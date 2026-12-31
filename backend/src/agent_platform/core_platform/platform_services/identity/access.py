import hashlib
import hmac
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.extension_contracts import IdentityBindings

from .context import ExecutionContext
from .machine_profiles import machine_permissions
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
    if catalog is None or scope is None or scope.business_id is None:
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
    workspace_actions: frozenset[str] = frozenset()
    resolved_permissions: frozenset[str] | None = None

    @property
    def permissions(self) -> frozenset[str]:
        if self.resolved_permissions is not None:
            return self.resolved_permissions
        return permissions_for(self.role) | self.workspace_actions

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
    from .web_session import resolve_browser

    authorization = resolve_browser(request, authorization)
    settings = request.app.state.settings
    scope = getattr(request.state, "business_scope", None)
    business_id = scope.business_id if scope else None
    workspace_id = scope.workspace_id if scope else None
    desktop = ""
    if (authorization or "").startswith("Bearer ndat_"):
        from .oidc_store import access_source

        desktop = await access_source(request, authorization[7:])
        if not desktop:
            raise HTTPException(401, "invalid_desktop_session")
    if desktop == "local" or (authorization or "").startswith("Bearer local_"):
        from agent_platform.core_platform.platform_services.persistence.store import DomainError

        from .local_admin import LocalAdmin

        engine = identity_bindings(request).engine
        try:
            async with engine.begin() as c:
                session = await LocalAdmin(
                    engine, settings.tenant_id, settings.password_policy
                ).session(c, authorization[7:], scope=scope)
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
                resolved_permissions=session["permissions"],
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
    if desktop == "sso" or (authorization or "").startswith("Bearer ssow_"):
        from agent_platform.core_platform.platform_services.persistence.store import DomainError

        enterprise = identity_bindings(request).enterprise
        try:
            async with enterprise.engine.begin() as c:
                session = await enterprise.validate_session(c, token=authorization[7:], scope=scope)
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
                resolved_permissions=session["permissions"],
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
                resolved_permissions=machine_permissions("service_token", role),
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
                resolved_permissions=machine_permissions("service_credential", staff["role"]),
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


def require_permission(permission: str, *alternatives: str):
    def dependency(user: Annotated[Principal, Depends(principal)]):
        if not user.can(permission) and not any(user.can(code) for code in alternatives):
            raise HTTPException(403, "insufficient_permission")
        return user

    return dependency


ExtensionAdmin = Annotated[Principal, Depends(require_permission("extension.manage"))]
Authenticated = Annotated[Principal, Depends(principal)]
