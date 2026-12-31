"""FastAPI application assembly shared by all business entrypoints."""

import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any
from uuid import uuid4

from asyncpg import PostgresError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from agent_platform import __version__
from agent_platform.applications.business_registry import BusinessRegistry
from agent_platform.applications.customer_service.authorization_audit_routes import (
    router as authorization_audit_router,
)
from agent_platform.applications.customer_service.authorization_console_routes import (
    router as authorization_console_router,
)
from agent_platform.applications.customer_service.menu_registry import valid_menu_identity
from agent_platform.applications.customer_service.menu_routes import menu_access
from agent_platform.applications.customer_service.menu_routes import router as menu_router
from agent_platform.applications.customer_service.organization_routes import (
    router as organization_router,
)
from agent_platform.applications.customer_service.role_console_routes import (
    router as role_console_router,
)
from agent_platform.applications.platform_runtime import delegation, team_dispatch
from agent_platform.applications.platform_runtime.api.attachment_routes import (
    router as attachment_router,
)
from agent_platform.applications.platform_runtime.api.avatar_routes import (
    router as avatar_router,
)
from agent_platform.applications.platform_runtime.api.execution_credentials import (
    router as execution_credential_router,
)
from agent_platform.applications.platform_runtime.api.routes import ingress as platform_ingress
from agent_platform.applications.platform_runtime.api.routes import router as platform_router
from agent_platform.applications.platform_runtime.api.system_settings import (
    router as settings_router,
)
from agent_platform.applications.platform_runtime.runtime_composition import runtime_services
from agent_platform.applications.platform_runtime.worker_heartbeat import serve_heartbeats
from agent_platform.applications.platform_runtime.worker_probe import (
    local_codex_defaults,
    serve_runtime_worker,
)
from agent_platform.applications.quickstart_assistants import provision_assistants
from agent_platform.applications.security_audit import (
    CATEGORY_FORGED_OR_INVALID_BODY,
    is_audited_path,
    record_request_rejection,
    sanitized_body_paths,
    sanitized_error_types,
)
from agent_platform.business_capabilities.attachments import ingestion as attachment_worker
from agent_platform.business_capabilities.knowledge.bootstrap import embedded_knowledge_worker
from agent_platform.business_capabilities.memory.bootstrap import embedded_memory_worker
from agent_platform.core_platform.agent_runtime.schemas import BusyError, CapacityError
from agent_platform.core_platform.authorization.emergency import (
    EmergencyAdapters,
    EmergencyGovernance,
)
from agent_platform.core_platform.platform_services.access_control.routes import (
    router as access_control_router,
)
from agent_platform.core_platform.platform_services.identity.local_routes import (
    router as local_auth_router,
)
from agent_platform.core_platform.platform_services.identity.local_routes import (
    web_router,
)
from agent_platform.core_platform.platform_services.identity.oidc import router as oidc_router
from agent_platform.core_platform.platform_services.identity.oidc_protocol import create_provider
from agent_platform.core_platform.platform_services.model_gateway.management_routes import (
    router as gateway_management_router,
)
from agent_platform.core_platform.platform_services.model_gateway.routes import (
    router as model_router,
)
from agent_platform.core_platform.platform_services.monitoring.routes import (
    router as notifications_router,
)
from agent_platform.core_platform.platform_services.persistence.audit_context import (
    AuditContextMiddleware,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    ScopeError,
    persisted_scope,
)
from agent_platform.core_platform.tool_gateway.routes import router as tool_workspace_router
from agent_platform.extension_contracts import BusinessScope

logger = logging.getLogger(__name__)


def _private_identity_path(path: str) -> bool:
    return (
        path == "/api/v1/me"
        or path.startswith(
            (
                "/api/v1/auth/local/",
                "/api/v1/auth/web/",
                "/api/v1/oidc/",
                "/api/v1/sso/",
                "/api/v1/open-platform/identity/",
                "/api/v1/members/",
                "/api/v1/authorization/workspace/menu",
                "/api/v1/sessions",
                "/api/v1/roles",
                "/api/v1/permissions",
                "/openapi/v1/chat/",
            )
        )
        or "/auth/local/" in path
        or "/open-platform/identity/" in path
    )


def _sanitized_validation_detail(exc: RequestValidationError) -> list[dict[str, Any]]:
    """Keep the existing 422 style but never echo submitted values.

    Pydantic's own rendering of a nested ``ValidationError`` (raised through a
    before-validator, e.g. the execution normalizer inside ``AgentConfig``)
    quotes ``input_value=...`` in the message body. The stable first line is
    kept verbatim; continuation lines are dropped, while ``type`` and ``loc``
    still locate the rejected field (03 §7.3 "无敏感回显").
    """
    detail = []
    for error in exc.errors():
        message = str(error.get("msg", "")).splitlines()
        detail.append(
            {
                "type": error.get("type"),
                "loc": list(error.get("loc", ())),
                "msg": message[0] if message else "",
            }
        )
    return detail


async def request_validation_handler(request: Request, exc: RequestValidationError):
    """422 face plus the R-13 forged-field security audit.

    03 §7.3: a 422 alone is not an audit. On the Run/Agent/preview management
    faces a rejection that concerns the request *body* (forged capability /
    policy / tenant fields, malformed config, a smuggled unknown key) writes
    one sanitized audit row: trusted subject, route template, request id,
    stable category, sanitized body field paths. Query/path-only rejections
    are ordinary client mistakes, not escalation attempts, so the hook is
    triggered by route **and** the stable body field path together. The
    exception's parsed values and the request body never leave this function.
    """
    detail = _sanitized_validation_detail(exc)
    authority_fields = {
        "principal",
        "principal_id",
        "actor_id",
        "user_id",
        "tenant_id",
        "business_id",
        "workspace_id",
        "scope",
        "authorization_binding",
        "authorization_mode",
        "assistant_version",
    }
    if getattr(request.scope.get("route"), "name", None) == "start_run" and any(
        entry["loc"][:1] == ["body"] and authority_fields.intersection(entry["loc"][1:])
        for entry in detail
    ):
        principal = getattr(request.state, "principal", None)
        if principal is not None:
            scope = persisted_scope(principal.tenant, request.state.business_scope)
            ledger = request.app.state.runtime.repository.authorization_ledger
            try:
                await ledger.record(
                    principal_id=principal.user_id,
                    tenant_id=scope.tenant_id,
                    business_id=scope.business_id,
                    workspace_id=scope.workspace_id,
                    resource="runtime:conversation",
                    action="SUBMIT",
                    correlation_id=uuid4(),
                    reason_code="IDENTITY_MISMATCH",
                )
            except DomainError as error:
                return JSONResponse(status_code=error.status, content={"detail": error.code})
        return JSONResponse(status_code=422, content={"detail": "IDENTITY_MISMATCH"})
    if is_audited_path(request.url.path):
        errors = [
            {"type": entry["type"], "loc": entry["loc"], "msg": entry["msg"]} for entry in detail
        ]
        body_paths = sanitized_body_paths(errors)
        if body_paths:
            await record_request_rejection(
                request,
                category=CATEGORY_FORGED_OR_INVALID_BODY,
                field_paths=body_paths,
                error_types=sanitized_error_types(errors),
            )
    return JSONResponse(status_code=422, content={"detail": detail})


def create_app(
    settings: Settings | None = None,
    *,
    business_registry: BusinessRegistry,
    title: str | None = None,
    emergency_adapters: EmergencyAdapters | None = None,
) -> FastAPI:
    """Create an application using one shared Runtime and registered businesses."""

    discover_local = settings is None
    settings = settings or Settings()

    @asynccontextmanager
    async def running_services(app: FastAPI):
        nonlocal settings
        if discover_local:
            settings = await local_codex_defaults(settings)
            app.state.settings = settings
        scope = settings.authorization_governance_scope
        async with runtime_services(
            settings,
            trusted_extension_binder=business_registry.bind_extensions,
            manage_execution=settings.embedded_worker,
        ) as services:
            app.state.runtime = services
            app.state.business_registry = business_registry
            app.state.scope_catalog = services.scope
            app.state.emergency_governance = (
                EmergencyGovernance(
                    services.repository.engine,
                    emergency_adapters.verifier,
                    emergency_adapters.boundaries,
                    enrolled_scope=scope,
                )
                if emergency_adapters is not None and scope is not None
                else None
            )
            try:
                await services.scope.ensure_registered(
                    settings.tenant_id,
                    business_registry.catalog(),
                )
            except (SQLAlchemyError, PostgresError, OSError, TimeoutError) as exc:
                logger.warning(
                    "Tenant business scope hydration unavailable during startup (%s)",
                    type(exc).__name__,
                )
            # Permission control is a requirement of running, so every business
            # slice applies the baseline it ships with before the first Run can
            # be claimed. A failure here is a broken deployment, not a degraded
            # mode: startup fails instead of serving Runs the authorization
            # layer would refuse.
            for registered in business_registry.all():
                if registered.provision_baseline is not None:
                    await registered.provision_baseline(services.repository.engine, settings)
            if any(item.business_id == "customer-service" for item in business_registry.all()):
                await provision_assistants(services, settings)
            application = services.groups.application
            business = services.groups.business
            task = (
                asyncio.create_task(
                    serve_runtime_worker(services.worker, services.groups.runtime.engine, settings)
                )
                if settings.embedded_worker
                else None
            )
            memory_worker = embedded_memory_worker(services.groups, settings)
            memory_task = asyncio.create_task(memory_worker.serve()) if memory_worker else None
            knowledge_worker = embedded_knowledge_worker(business, settings)
            knowledge_task = (
                asyncio.create_task(knowledge_worker.serve()) if knowledge_worker else None
            )
            attachment_task = asyncio.create_task(
                attachment_worker.serve(business.agents.engine, settings)
            )
            team_task = asyncio.create_task(team_dispatch.serve(business))
            delegation_task = asyncio.create_task(delegation.serve(business))
            webhook_task = asyncio.create_task(application.open_platform.webhooks.serve())
            monitor_task = asyncio.create_task(application.monitoring.serve())
            channel_task = (
                asyncio.create_task(business.channels.serve_deliveries())
                if settings.channel_worker_embedded
                else None
            )
            channel_inbound_task = (
                asyncio.create_task(business.channels.serve_inbound())
                if settings.channel_worker_embedded
                else None
            )
            heartbeat_task = asyncio.create_task(
                serve_heartbeats(
                    services.groups.runtime.engine,
                    {
                        name: running
                        for name, running in {
                            "runtime": task,
                            "memory": memory_task,
                            "knowledge": knowledge_task,
                            "webhook": webhook_task,
                            "channel_delivery": channel_task,
                            "channel_inbound": channel_inbound_task,
                        }.items()
                        if running is not None
                    },
                )
            )
            try:
                yield
            finally:
                application.open_platform.webhooks.stopping.set()
                attachment_task.cancel()
                team_task.cancel()
                delegation_task.cancel()
                await asyncio.gather(
                    attachment_task, team_task, delegation_task, return_exceptions=True
                )
                webhook_task.cancel()
                await asyncio.gather(webhook_task, return_exceptions=True)
                heartbeat_task.cancel()
                await asyncio.gather(heartbeat_task, return_exceptions=True)
                if monitor_task is not None:
                    application.monitoring.stop()
                    monitor_task.cancel()
                    await asyncio.gather(monitor_task, return_exceptions=True)
                if channel_task is not None:
                    channel_task.cancel()
                    await asyncio.gather(channel_task, return_exceptions=True)
                if channel_inbound_task is not None:
                    channel_inbound_task.cancel()
                    await asyncio.gather(channel_inbound_task, return_exceptions=True)
                await business.channels.stop()
                services.worker.stop()
                if memory_worker:
                    memory_worker.stop()
                if memory_task:
                    await memory_task
                if knowledge_worker:
                    knowledge_worker.stop()
                if knowledge_task:
                    await knowledge_task
                if task:
                    await task

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Runtime recovery and grant provisioning both require a live database.
        # Only expose requests after the complete startup sequence succeeds.
        app.state.database_unavailable = True
        async with AsyncExitStack() as stack:

            async def start() -> bool:
                try:
                    await stack.enter_async_context(running_services(app))
                except (ConnectionError, TimeoutError) as exc:
                    logger.warning(
                        "Startup deferred until database reconnects (%s)", type(exc).__name__
                    )
                    return False
                app.state.database_unavailable = False
                return True

            async def reconnect() -> None:
                while True:
                    await asyncio.sleep(5)
                    try:
                        if await start():
                            return
                    except Exception:
                        logger.exception("Runtime initialization failed during reconnection")
                        raise

            retry = None if await start() else asyncio.create_task(reconnect())
            try:
                yield
            finally:
                if retry is not None:
                    retry.cancel()
                    await asyncio.gather(retry, return_exceptions=True)

    app = FastAPI(title=title or settings.app_name, version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.business_registry = business_registry
    app.add_middleware(AuditContextMiddleware)

    @app.middleware("http")
    async def private_identity_responses(request: Request, call_next: Any):
        if getattr(request.app.state, "database_unavailable", False):
            return JSONResponse(status_code=503, content={"detail": "database_unavailable"})
        try:
            scope = BusinessScope(
                tenant_id=settings.tenant_id,
                business_id=business_registry.resolve_business_id(request.url.path),
                workspace_id=request.headers.get("X-Workspace-ID"),
            )
        except ValidationError:
            return JSONResponse(status_code=422, content={"detail": "invalid_business_scope"})
        catalog = getattr(request.app.state, "scope_catalog", None)
        # Authenticated requests validate the requested business scope after
        # the identity dependency has run.  This preserves the normal
        # authentication precedence: a session issued for another tenant must
        # fail with 401 instead of being masked by a 403 for the current
        # tenant's business catalog.  Anonymous/public requests still validate
        # at the application boundary.
        if (
            catalog is not None
            and scope.business_id is not None
            and not request.headers.get("Authorization")
        ):
            try:
                scope = await catalog.validate(scope)
            except ScopeError as exc:
                return JSONResponse(status_code=exc.status, content={"detail": exc.code})
            except (SQLAlchemyError, PostgresError, OSError, TimeoutError):
                return JSONResponse(status_code=503, content={"detail": "scope_unavailable"})
        request.state.business_scope = scope
        token = bind_scope(scope)
        try:
            response = await call_next(request)
        finally:
            reset_scope(token)
        if _private_identity_path(request.url.path):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/api/v1/businesses", tags=["platform"])
    async def list_businesses() -> list[dict[str, str]]:
        return business_registry.catalog()

    # These routers are platform-wide. They are mounted here, not by a
    # business, so a deployment that registers no business still serves the
    # platform surface exactly once. Business-owned routes are mounted by
    # BusinessRegistry below, which lets the group entrypoint add a second
    # business without copying Runtime lifecycle code.
    app.state.oidc = create_provider(settings)
    if app.state.oidc:
        app.include_router(oidc_router, prefix="/api/v1")
    app.include_router(web_router, prefix="/api/v1")
    app.include_router(local_auth_router, prefix="/api/v1")
    app.include_router(tool_workspace_router, prefix="/api/v1")
    app.include_router(access_control_router, prefix="/api/v1")
    app.state.console_menu_access = menu_access
    app.state.valid_console_menu_identity = valid_menu_identity
    app.include_router(menu_router, prefix="/api/v1")
    app.include_router(authorization_audit_router, prefix="/api/v1")
    app.include_router(organization_router, prefix="/api/v1")
    app.include_router(role_console_router, prefix="/api/v1")
    app.include_router(authorization_console_router, prefix="/api/v1")
    app.include_router(gateway_management_router, prefix="/api/v1")
    app.include_router(model_router, prefix="/api/v1")
    app.include_router(settings_router, prefix="/api/v1")
    app.include_router(attachment_router, prefix="/api/v1")
    app.include_router(avatar_router, prefix="/api/v1")
    app.include_router(platform_router, prefix="/api/v1")
    app.include_router(platform_ingress, prefix="/api/v1")
    app.include_router(notifications_router, prefix="/api/v1")
    app.include_router(execution_credential_router, prefix="/api/v1")
    business_registry.register_routes(app)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return await request_validation_handler(request, exc)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.exception(
            "database_error method=%s path=%s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse(status_code=503, content={"detail": "database_unavailable"})

    app.add_exception_handler(PostgresError, database_error)
    app.add_exception_handler(OSError, database_error)
    app.add_exception_handler(TimeoutError, database_error)

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        detail = getattr(exc, "detail", exc.code)
        return JSONResponse(status_code=exc.status, content={"detail": detail})

    @app.exception_handler(BusyError)
    async def busy_error(request: Request, exc: BusyError):
        return JSONResponse(status_code=409, content={"detail": "conversation_busy"})

    @app.exception_handler(CapacityError)
    async def capacity_error(request: Request, exc: CapacityError):
        return JSONResponse(
            status_code=429,
            content={"detail": "runtime_capacity_exceeded"},
            headers={"Retry-After": "2"},
        )

    return app


__all__ = ["create_app"]
