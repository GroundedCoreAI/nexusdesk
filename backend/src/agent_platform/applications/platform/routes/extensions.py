import inspect
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.platform.routes.common import (
    Input,
    logger,
    runtime,
)
from agent_platform.core_platform.extension_platform import (
    CapabilityContributionError,
    ExtensionRegistryError,
)
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    ExtensionAdmin,
    Principal,
    Reader,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
)
from agent_platform.core_platform.platform_services.persistence.store import audit as audit_record
from agent_platform.extension_contracts import CapabilityManifest

router = APIRouter(tags=["platform"])


class CapabilityConfigInput(Input):
    schema_version: str = Field(default="v1", min_length=1, max_length=100)
    config: dict[str, object] = Field(default_factory=dict)


class CapabilityConfigRollbackInput(Input):
    version: int = Field(ge=1)


def _ui_manifest_payload(manifest, user=None, extensions=None):
    def allowed(permissions, capability):
        if user is not None and any(not user.can(permission) for permission in permissions):
            return False
        return not (capability and extensions is not None and not extensions.is_enabled(capability))

    routes = tuple(
        route
        for route in manifest.routes
        if allowed(route.required_permissions, route.required_capability)
    )
    route_paths = {route.path for route in routes}
    navigation = tuple(
        item
        for item in manifest.navigation
        if item.path in route_paths and allowed(item.required_permissions, item.required_capability)
    )
    if user is not None and not navigation:
        return None
    return {
        "extensionId": manifest.extension_id,
        "version": manifest.version,
        "apiVersion": manifest.api_version,
        "requiresPlatform": manifest.requires_platform,
        "navigation": [
            {
                "id": item.id,
                "labelKey": item.label_key,
                "path": item.path,
                "icon": item.icon,
                "group": item.group,
                "requiredPermissions": list(item.required_permissions),
                "requiredCapability": item.required_capability,
                "order": item.order,
            }
            for item in navigation
        ],
        "routes": [
            {
                "id": route.id,
                "path": route.path,
                "feature": route.feature,
                "requiredPermissions": list(route.required_permissions),
                "requiredCapability": route.required_capability,
            }
            for route in routes
        ],
    }


async def _audit_extension_action(
    request: Request, user: Principal, action: str, resource: str, **details
):
    """Record platform lifecycle operations without persisting sensitive config values."""

    try:
        async with runtime(request).engine.begin() as conn:
            await audit_record(conn, user.tenant, user.actor, action, resource, **details)
    except SQLAlchemyError:
        # The lifecycle operation already completed in the process-local registry.
        # Keep the API response truthful while making the audit outage visible.
        logger.exception("failed to audit extension lifecycle operation: %s", action)


async def _run_extension_lifecycle_action(
    request: Request,
    capability_id: str,
    actor: str,
    operation: Callable[[], Awaitable[object]],
):
    """Serialize one capability mutation across API processes."""

    state = request.app.state.runtime.capability_state

    async def mutate():
        result = await operation()
        await state.persist(capability_id, actor)
        return result

    return await state.run_lifecycle_locked(capability_id, mutate)


@router.get("/extensions/ui")
async def ui_extension_manifests(request: Request, user: Reader):
    """Return UI contributions without exposing extension implementations."""

    return [
        payload
        for manifest in request.app.state.runtime.ui_extensions.list()
        if (
            payload := _ui_manifest_payload(
                manifest,
                user,
                request.app.state.runtime.extensions,
            )
        )
        is not None
    ]


@router.get("/extensions/capabilities")
async def capability_status(request: Request, user: Reader):
    """Return capability lifecycle and durable event-delivery health."""

    runtime_services = request.app.state.runtime
    events = runtime_services.events
    if hasattr(events, "delivery_status"):
        delivery = events.delivery_status(user.tenant)
    else:
        delivery = events.observability() if hasattr(events, "observability") else {}
    if inspect.isawaitable(delivery):
        delivery = await delivery
    return {
        "capabilities": runtime_services.extensions.observability(),
        "discovery": [
            {
                "file": result.path.name,
                "capability_id": result.capability_id,
                "status": result.status,
                "error": result.error,
            }
            for result in getattr(runtime_services, "extension_discovery", ())
        ],
        "events": delivery,
    }


@router.post("/extensions/capabilities/{capability_id}/enable")
async def enable_capability(capability_id: str, request: Request, user: ExtensionAdmin):
    try:
        result = await _run_extension_lifecycle_action(
            request,
            capability_id,
            user.actor,
            lambda: request.app.state.runtime.extensions.enable(capability_id),
        )
    except ExtensionRegistryError as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    await _audit_extension_action(
        request,
        user,
        "extension.enabled",
        capability_id,
        version=result.version,
        status=result.status,
    )
    request.app.state.runtime.contributions.attach_events(request.app.state.runtime.events)
    return result


@router.post("/extensions/capabilities/{capability_id}/disable")
async def disable_capability(capability_id: str, request: Request, user: ExtensionAdmin):
    try:
        result = await _run_extension_lifecycle_action(
            request,
            capability_id,
            user.actor,
            lambda: request.app.state.runtime.extensions.disable(capability_id),
        )
    except ExtensionRegistryError as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    await _audit_extension_action(
        request,
        user,
        "extension.disabled",
        capability_id,
        version=result.version,
        status=result.status,
    )
    request.app.state.runtime.contributions.detach_capability_events(capability_id)
    return result


@router.post("/extensions/capabilities/{capability_id}/retry")
async def retry_capability(capability_id: str, request: Request, user: ExtensionAdmin):
    try:
        result = await _run_extension_lifecycle_action(
            request,
            capability_id,
            user.actor,
            lambda: request.app.state.runtime.extensions.retry(capability_id),
        )
    except ExtensionRegistryError as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    request.app.state.runtime.contributions.attach_events(request.app.state.runtime.events)
    await _audit_extension_action(
        request,
        user,
        "extension.retried",
        capability_id,
        version=result.version,
        status=result.status,
    )
    return result


@router.post("/extensions/capabilities/{capability_id}/upgrade")
async def upgrade_capability(
    capability_id: str,
    body: CapabilityManifest,
    request: Request,
    user: ExtensionAdmin,
):
    try:

        async def upgrade():
            request.app.state.runtime.contributions.validate_manifest_change(capability_id, body)
            return await request.app.state.runtime.extensions.upgrade(capability_id, body)

        previous = request.app.state.runtime.extensions.get(capability_id)
        result = await _run_extension_lifecycle_action(
            request,
            capability_id,
            user.actor,
            upgrade,
        )
        request.app.state.runtime.contributions.attach_events(request.app.state.runtime.events)
    except (CapabilityContributionError, ExtensionRegistryError) as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    await _audit_extension_action(
        request,
        user,
        "extension.upgraded",
        capability_id,
        previous_version=previous.version if previous else None,
        version=result.version,
        status=result.status,
    )
    return result


@router.post("/extensions/capabilities/{capability_id}/rollback")
async def rollback_capability(capability_id: str, request: Request, user: ExtensionAdmin):
    try:

        async def rollback():
            target = request.app.state.runtime.extensions.rollback_manifest(capability_id)
            if target is not None:
                request.app.state.runtime.contributions.validate_manifest_change(
                    capability_id,
                    target,
                )
            return await request.app.state.runtime.extensions.rollback(capability_id)

        previous = request.app.state.runtime.extensions.get(capability_id)
        result = await _run_extension_lifecycle_action(
            request,
            capability_id,
            user.actor,
            rollback,
        )
        request.app.state.runtime.contributions.attach_events(request.app.state.runtime.events)
    except (CapabilityContributionError, ExtensionRegistryError) as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    await _audit_extension_action(
        request,
        user,
        "extension.rolled_back",
        capability_id,
        previous_version=previous.version if previous else None,
        version=result.version,
        status=result.status,
    )
    return result


@router.get("/extensions/capabilities/{capability_id}/config")
async def capability_config(capability_id: str, request: Request, user: ExtensionAdmin):
    try:
        config = await request.app.state.runtime.capability_config.current(capability_id)
    except ExtensionRegistryError as exc:
        raise DomainError("extension_config_conflict", 409) from exc
    if config is None:
        raise DomainError("extension_config_not_found", 404)
    return config


@router.get("/extensions/capabilities/{capability_id}/config/versions")
async def capability_config_versions(
    capability_id: str,
    request: Request,
    user: ExtensionAdmin,
):
    try:
        versions = await request.app.state.runtime.capability_config.versions(capability_id)
    except ExtensionRegistryError as exc:
        raise DomainError("extension_registry_conflict", 409) from exc
    return {"items": versions}


@router.post("/extensions/capabilities/{capability_id}/config")
async def configure_capability(
    capability_id: str,
    body: CapabilityConfigInput,
    request: Request,
    user: ExtensionAdmin,
):
    try:
        return await request.app.state.runtime.capability_config.configure(
            capability_id,
            body.config,
            user.tenant,
            user.actor,
            body.schema_version,
        )
    except ExtensionRegistryError as exc:
        raise DomainError("extension_config_conflict", 409) from exc


@router.post("/extensions/capabilities/{capability_id}/config/rollback")
async def rollback_capability_config(
    capability_id: str,
    body: CapabilityConfigRollbackInput,
    request: Request,
    user: ExtensionAdmin,
):
    try:
        return await request.app.state.runtime.capability_config.rollback_config(
            capability_id,
            body.version,
            user.tenant,
            user.actor,
        )
    except ExtensionRegistryError as exc:
        raise DomainError("extension_config_conflict", 409) from exc


@router.get("/extensions/events")
async def extension_events(
    request: Request,
    user: Admin,
    status: Literal["pending", "running", "done", "failed"] | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    events = request.app.state.runtime.events
    if not hasattr(events, "list_tasks"):
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    return await events.list_tasks(user.tenant, status, page, page_size)


@router.post("/extensions/events/{event_id}/retry")
async def retry_extension_event(event_id: UUID, request: Request, user: Admin):
    events = request.app.state.runtime.events
    if not hasattr(events, "retry_task"):
        raise DomainError("event_not_retryable", 409)
    return await events.retry_task(user.tenant, event_id)
