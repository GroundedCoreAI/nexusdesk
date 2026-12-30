"""Platform-runtime HTTP surface.

These endpoints operate on the service groups assembled by
``applications.platform_runtime`` (engine, gateway, extensions, agents,
conversations, knowledge, channels, memory). They are mounted at the shared
platform prefix, not under any single business prefix.
"""

import inspect
import io
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import Annotated, Literal, get_args, get_origin
from urllib.parse import quote
from uuid import UUID

import annotated_types
from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from jsonschema import Draft202012Validator
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.platform_runtime import team_dispatch
from agent_platform.applications.platform_runtime.api.authorization import (
    runtime_identity,
    verify_observation,
)
from agent_platform.applications.platform_runtime.api.deps import (
    application,
    business,
    runtime,
    tool_services,
)
from agent_platform.applications.platform_runtime.api.schemas import (
    ArchiveInput,
    CapabilityConfigInput,
    CapabilityConfigRollbackInput,
    ChannelApplicationVersionInput,
    ChannelInput,
    ChannelUpdateInput,
    ChunkPreview,
    CodexCatalogueEntryOutput,
    DraftUpdate,
    EnabledInput,
    ExecutionConfigFlagsOutput,
    ExecutionPreviewConfigSchema,
    ExecutionPreviewFieldSchema,
    ExecutionPreviewInput,
    ExecutionPreviewOutput,
    KnowledgeBaseCreateInput,
    RevisionInput,
    ToolDraftInput,
    ToolSimulation,
    VersionInput,
)
from agent_platform.applications.platform_runtime.team_health import (
    _adapter_registered,
    codex_unavailable_reason,
)
from agent_platform.applications.platform_runtime.worker_probe import (
    has_verified_runtime_worker,
    runtime_worker_probes,
    validation_workers_ready,
)
from agent_platform.applications.security_audit import (
    CATEGORY_AGENT_SCOPE_NOT_FOUND,
    record_request_rejection,
)
from agent_platform.business_capabilities.agent_config import avatars, teams
from agent_platform.business_capabilities.agent_config.catalog import config_schema
from agent_platform.business_capabilities.agent_config.service import (
    AgentDraft,
    AgentProfilePatch,
    AgentProfileSuggest,
)
from agent_platform.business_capabilities.channel.service import IncomingMessage
from agent_platform.business_capabilities.evaluation.scoring import ProfileRef, ScoringOptions
from agent_platform.business_capabilities.evaluation.service import EvaluationCase
from agent_platform.business_capabilities.knowledge.chunking import chunk_document
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.agent_execution.capability.resolver import (
    CapabilityResolutionRequest,
    PolicySourceUnavailableError,
)
from agent_platform.core_platform.agent_execution.contracts.capabilities import (
    NO_EXECUTION_RESTRICTIONS,
    effective_capability_views,
)
from agent_platform.core_platform.agent_execution.contracts.errors import (
    ConfigurationError,
    ExecutionErrorCode,
)
from agent_platform.core_platform.extension_platform import (
    CapabilityContributionError,
    ExtensionRegistryError,
)
from agent_platform.core_platform.platform_services.codex_version_catalogue import (
    get_catalogue,
)
from agent_platform.core_platform.platform_services.i18n import request_locale, resolve_locale
from agent_platform.core_platform.platform_services.identity.access import (
    Authenticated,
    ExtensionAdmin,
    Principal,
)
from agent_platform.core_platform.platform_services.identity.guards import (
    AgentManage,
    AgentPublish,
    AgentRead,
    AuditRead,
    ChannelManage,
    ChannelRead,
    EvaluationManage,
    EvaluationRead,
    EvaluationRun,
    ExecutionAudit,
    ExecutionManage,
    ExtensionManage,
    KnowledgeBrowse,
    KnowledgeManage,
    ObservabilityRead,
    PlatformRead,
    SandboxAudit,
    TeamManage,
    TeamRead,
    TeamTaskRead,
    TeamTaskSubmit,
    ToolManage,
    ToolRead,
)
from agent_platform.core_platform.platform_services.identity.memberships import eligible_workspaces
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
)
from agent_platform.core_platform.platform_services.persistence.store import audit as audit_record
from agent_platform.core_platform.platform_services.platform_messages import platform_text
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resolve_scope,
    scope_predicate,
)
from agent_platform.core_platform.tool_gateway.catalog import build_catalog
from agent_platform.core_platform.tool_gateway.service import ToolInput
from agent_platform.extension_contracts import CapabilityManifest

router = APIRouter(tags=["platform"])
ingress = APIRouter(tags=["channel-ingress"])
logger = logging.getLogger(__name__)

EVALUATION_WORKBOOK_BYTES = 5_000_000

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_GOV_MAX_FILTER_CHARS = 200

_GOV_FENCING_REASONS = frozenset(
    {"owner_mismatch", "stale_epoch", "lease_lost", "run_terminal", "run_missing"}
)

_GOV_FENCING_OPERATIONS = frozenset(
    {
        "snapshot",
        "append",
        "finish",
        "heartbeat",
        "usage",
        "tool_replay",
        "process",
        "workdir",
        "resource_release",
    }
)

_GOV_CLEANUP_CATEGORIES = frozenset({"failed", "unconfirmed_cancel"})

_GOV_USAGE_KINDS = frozenset({"chain", "duplicate"})

_GOV_PARSER_CATEGORIES = frozenset(
    {"malformed", "unknown_schema", "unknown_type", "size_limit", "critical_terminal"}
)

_GOV_CREDENTIAL_ACTIONS = frozenset(
    {"created", "rotated", "revoked", "grant_issued", "grant_denied", "grant_used"}
)


def _ui_manifest_payload(
    manifest, user=None, extensions=None, *, menu_identity=None, locale="zh-CN"
):
    if extensions is not None and not extensions.is_enabled(manifest.extension_id):
        return None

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
        if item.path in route_paths
        and (menu_identity is None or menu_identity(manifest.extension_id, item.id, item.path))
        and allowed(item.required_permissions, item.required_capability)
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
                "labelKey": platform_text.text(item.id, locale)
                if (manifest.extension_id, item.id)
                in {
                    ("customer-service", "tickets"),
                    ("knowledge", "knowledge"),
                    ("approval", "approvals"),
                }
                else item.label_key,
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


@router.get("/me")
async def me(request: Request, user: Authenticated) -> dict:
    human = user.auth_source in {"local", "sso"} and user.user_id
    workspaces = []
    if human:
        async with request.app.state.runtime.identity.engine.connect() as conn:
            workspaces = await eligible_workspaces(conn, user.tenant, UUID(user.user_id))
    return {
        "eligible_workspaces": workspaces,
        "menu_access": (
            {"items": []}
            if human and not user.workspace_id and not user.can("platform.admin")
            else await request.app.state.console_menu_access(request, user)
        ),
        "tenant": user.tenant,
        "role": user.role,
        "can_operate": user.can("platform.operate"),
        "actor": user.actor,
        "name": user.display_name,
        "user_id": user.user_id,
        "auth_source": user.auth_source,
        "session_id": user.session_id,
        "business_id": user.business_id,
        "workspace_id": user.workspace_id,
        "permissions": sorted(user.permissions),
    }


@router.get("/extensions/ui")
async def ui_extension_manifests(request: Request, user: Authenticated):
    """Return UI contributions without exposing extension implementations."""

    return [
        payload
        for manifest in request.app.state.runtime.ui_extensions.list()
        if (
            payload := _ui_manifest_payload(
                manifest,
                user,
                request.app.state.runtime.extensions,
                menu_identity=request.app.state.valid_console_menu_identity,
                locale=request_locale(request),
            )
        )
        is not None
    ]


@router.get("/extensions/capabilities")
async def capability_status(request: Request, user: PlatformRead):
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
    user: ExtensionManage,
    status: Literal["pending", "running", "done", "failed"] | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    events = request.app.state.runtime.events
    if not hasattr(events, "list_tasks"):
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    return await events.list_tasks(user.tenant, status, page, page_size)


@router.post("/extensions/events/{event_id}/retry")
async def retry_extension_event(event_id: UUID, request: Request, user: ExtensionManage):
    events = request.app.state.runtime.events
    if not hasattr(events, "retry_task"):
        raise DomainError("event_not_retryable", 409)
    return await events.retry_task(user.tenant, event_id)


@router.get("/agents")
async def agents(
    request: Request,
    user: AgentRead,
    q: str = Query(default="", max_length=100),
    include_archived: bool = False,
):
    rows = await business(request).agents.list(user.tenant, q, include_archived)
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        await avatars.attach(connection, scope, "agent", rows)
    return rows


@router.get("/agents/counts")
async def agent_counts(request: Request, user: AgentRead, customer_only: bool = False):
    return await business(request).conversations.counts_by_agent(
        user.tenant,
        scope=request.state.business_scope,
        customer_only=customer_only,
        run_identity=runtime_identity(request, user),
    )


@router.get("/agents/catalog")
async def agent_catalog(
    request: Request,
    user: AgentRead,
    q: str = Query(default="", max_length=100),
    include_archived: bool = False,
    status: Literal["all", "published", "unpublished"] = "all",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    industry: Annotated[list[str] | None, Query(max_length=20)] = None,
    tag: Annotated[list[str] | None, Query(max_length=10)] = None,
    examples_only: bool = False,
    mine_only: bool = False,
    department_id: UUID | None = None,
    team_id: UUID | None = None,
    archived_only: bool = False,
):
    result = await business(request).agents.catalog(
        user.tenant,
        q,
        include_archived or archived_only,
        status,
        page,
        page_size,
        industry,
        tag,
        examples_only,
        created_by=user.actor if mine_only else None,
        department_id=department_id,
        team_id=team_id,
        archived_only=archived_only,
    )
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        await avatars.attach(connection, scope, "agent", result["items"])
    return result


@router.get("/agents/catalog/filters")
async def agent_catalog_filters(request: Request, user: AgentRead) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        departments = await many(
            connection,
            """SELECT DISTINCT d.id,d.external_id AS name,d.namespace FROM directory_nodes d
               JOIN agent_profiles p ON p.tenant_id=d.tenant_id
                 AND p.department_id=d.id AND p.department_namespace=d.namespace
               JOIN agents a ON a.id=p.agent_id AND a.tenant_id=p.tenant_id
               WHERE a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace
               ORDER BY d.external_id,d.namespace,d.id""",
            **teams.scope_params(scope),
        )
        items = await teams.list_teams(connection, scope)
    return {
        "departments": departments,
        "teams": [{"id": team["id"], "name": team["name"]} for team in items],
    }


@router.get("/agents/execution-workers")
async def execution_workers(request: Request, user: ExecutionManage):
    return await runtime_worker_probes(runtime(request).engine, user.tenant)


async def _codex_worker_verified(
    request: Request,
    settings: Settings,
    tenant: str,
    *,
    adapter_registered: bool,
) -> bool:
    """Ask the probe rows, but only once the static layers already agree.

    Skip the query whenever the answer is already "no": a deployment without
    the tenant allowlist or the registration cannot be rescued by a live
    worker, and those are the common cases.
    """

    if not (adapter_registered and tenant in settings.codex_trusted_tenants):
        return False
    return await has_verified_runtime_worker(runtime(request).engine, tenant)


@router.get("/agents/execution-adapters")
async def execution_adapters(request: Request, user: ExecutionManage):
    registry = business(request).agents.adapter_registry
    settings = runtime(request).settings
    descriptors = list(registry.descriptors())
    registered = {
        (item.engine_id, item.protocol_id, item.adapter_version): _adapter_registered(
            registry, item.engine_id, item.protocol_id, item.adapter_version
        )
        for item in descriptors
    }
    worker_verified = await _codex_worker_verified(
        request,
        settings,
        user.tenant,
        adapter_registered=registered.get(("codex", "cli_exec", "v1"), False),
    )
    entries = []
    for descriptor in descriptors:
        identity = (descriptor.engine_id, descriptor.protocol_id, descriptor.adapter_version)
        available = registered[identity]
        if available and descriptor.engine_id == "codex":
            # Same decision the form uses, so the panel and the picker can never
            # disagree about the same deployment.
            available = (
                codex_unavailable_reason(
                    settings,
                    user.tenant,
                    adapter_registered=True,
                    worker_verified=worker_verified,
                )
                is None
            )
        if available and descriptor.protocol_id == "app_server":
            available = await validation_workers_ready(
                runtime(request).engine, settings, user.tenant
            )
        entries.append(
            {
                "engine_id": descriptor.engine_id,
                "protocol_id": descriptor.protocol_id,
                "adapter_version": descriptor.adapter_version,
                "available": available,
            }
        )
    return entries


@router.get("/agents/config-schema")
async def agent_config_schema(request: Request, user: AgentRead):
    """Field catalog for the agent config form.

    The console used to restate every label, default and bound locally; those
    copies drifted from ``AgentConfig`` (the wizard shipped three default tools
    while the model shipped none). This endpoint projects the model instead, so
    a new field reaches the form without a second edit.

    Execution availability is evaluated for the authenticated tenant, and it
    includes whether a worker able to run the CLI is alive right now: the API
    owns no Runtime Host, so the probe rows are the only honest source for that.
    """
    settings = runtime(request).settings
    registered = _adapter_registered(
        business(request).agents.adapter_registry, "codex", "cli_exec", "v1"
    )
    reason = codex_unavailable_reason(
        settings,
        user.tenant,
        adapter_registered=registered,
        worker_verified=await _codex_worker_verified(
            request, settings, user.tenant, adapter_registered=registered
        ),
    )
    return {
        **config_schema(),
        "knowledge_runtime_scoped": settings.knowledge_directory_scope is not None
        and settings.knowledge_directory_scope.scope
        == persisted_scope(user.tenant, request.state.business_scope),
        "codex": {
            "unavailable_reason": reason,
            "allowed_versions": ["0.177.0"] if reason is None else [],
            "persistent_sessions": False,
            **(
                {"app_server": True}
                if reason is None
                and await validation_workers_ready(runtime(request).engine, settings, user.tenant)
                and _adapter_registered(
                    business(request).agents.adapter_registry, "codex", "app_server", "v1"
                )
                else {}
            ),
        },
    }


@router.get("/agents/tool-catalog")
async def agent_tool_catalog(request: Request, user: AgentRead):
    """Connector-shaped view of every capability an Agent can bind.

    The console's picker consumed ``/tools``, which is a flat name list: it could
    not tell a platform builtin from an external system, had no reason to show
    for a row it had already filtered out, and rendered the raw ``source`` enum
    (``builtin``/``configuration``) in a Chinese UI. Grouping by connector and
    returning ``blocked_reason`` codes puts the truth one call away, and keeps
    the wording in the console where the locales live.
    """
    return await build_catalog(tool_services(request).tools, user.tenant)


@router.get("/agents/memory-config-caps")
async def agent_memory_config_caps(request: Request, user: AgentRead):
    """Platform-side memory capability caps for the agent config form (C-6).

    Returns the platform ceilings the form uses to warn about numeric
    truncation, plus the one deployment-level business policy left in this
    family (blacklist handoff). Memory read/write/summary are decided by the
    Agent alone now, so there is no "platform disabled" hint to render. These
    are tenant-agnostic deployment settings; authentication is still required,
    and no tenant-scoped data is exposed.
    """
    s = runtime(request).settings
    return {
        "memory_inject_max_items": s.memory_inject_max_items,
        # The agent-facing ceiling (D2), not the store's second-line clamp
        # memory_search_limit_max: the form warns against the value the
        # effective config actually truncates to.
        "memory_search_limit": s.memory_search_limit,
        "memory_blacklist_auto_handoff": s.memory_blacklist_auto_handoff,
    }


@router.get("/agents/execution-config-flags", response_model=ExecutionConfigFlagsOutput)
async def agent_execution_config_flags(request: Request, user: AgentRead):
    """Non-secret execution metadata for the agent config form (issue #162).

    The allowlist is projected verbatim (empty still means deny-all); the
    catalogue comes from a local, TTL-cached snapshot and never triggers a
    network call on the request path. Neither field grants execution permission:
    the server remains the authorization boundary, and both only let the form
    render an accurate version dropdown instead of a free-text box.

    Zero side effects by contract: this handler touches nothing but ``settings``
    and the local catalogue — no capability caches, probes, adapters, factories,
    runs, snapshots, warmers or audit writes — and it never answers an
    ``execution_*`` domain error. The values are non-secret, tenant-agnostic
    deployment configuration (same disclosure level as ``memory_inject_max_items``
    in memory-config-caps).
    """
    s = runtime(request).settings
    return ExecutionConfigFlagsOutput(
        allowed_codex_versions=list(s.codex_allowed_versions),
        codex_version_catalogue=[
            CodexCatalogueEntryOutput(
                version=entry.version,
                source=entry.source,
                verified=entry.verified,
            )
            for entry in get_catalogue()
        ],
    )


_PREVIEW_SCHEMA_TYPES: dict[type, str] = {
    int: "integer",
    float: "number",
    str: "string",
    bool: "boolean",
    UUID: "uuid",
}


def _preview_config_field_specs(
    model: type[BaseModel],
) -> list[ExecutionPreviewFieldSchema]:
    """Project one Registry ``config_schema`` class into public field specs."""
    specs: list[ExecutionPreviewFieldSchema] = []
    for name, field in model.model_fields.items():
        annotation = field.annotation
        nullable = False
        base = annotation
        if get_origin(annotation) is not None or type(None) in get_args(annotation):
            args = [arg for arg in get_args(annotation) if arg is not type(None)]
            nullable = len(args) != len(get_args(annotation)) or type(None) in get_args(annotation)
            base = args[0] if len(args) == 1 else type(None)
        type_name = _PREVIEW_SCHEMA_TYPES.get(base, "object")
        minimum: int | None = None
        maximum: int | None = None
        for constraint in field.metadata:
            if isinstance(constraint, annotated_types.Ge):
                minimum = int(constraint.ge)
            elif isinstance(constraint, annotated_types.Le):
                maximum = int(constraint.le)
        specs.append(
            ExecutionPreviewFieldSchema(
                name=name,
                type=type_name,
                required=field.is_required(),
                nullable=nullable,
                minimum=minimum,
                maximum=maximum,
            )
        )
    return specs


@router.post("/agents/execution-preview", response_model=ExecutionPreviewOutput)
async def agent_execution_preview(request: Request, body: ExecutionPreviewInput, user: AgentRead):
    """Read-only Effective preview for a draft or saved Agent (03 §7.1-§7.3).

    Contract summary, all of it enforced below:

    * tenant/actor/business/workspace come only from the authenticated context
      (``user`` + the middleware-bound ``business_scope``); the request body
      cannot name any of them because its schema forbids them (FR-5, P3-UT-12);
    * the resolution runs through the very ``CapabilityResolver`` instance the
      T7-wired Run path owns (``app.state.runtime.execution_subsystem``,
      08 R-12/P3-IT-11): one cache, one revision observation, no preview-side
      authorization that a later Run could reuse — every Run re-resolves;
    * the synchronous hot path reads the caches only: ``resolve()`` never
      awaits a remote probe itself, a cold entry previews as unavailable with
      a stable reason code, and the deduplicated background refresh is the
      resolver's own (§4.2);
    * no factory/Adapter is instantiated, no ``adapter.start``, no
      Run/Conversation/snapshot write, no audit of a *successful* preview —
      the only audit this face writes is a denied ``agent_id`` lookup, which
      records the attempt, never the foreign row's data (P3-IT-05);
    * an unassembled subsystem answers the configuration code instead of
      probing, so no port is ever reached in a broken assembly (§7.3).
    """
    subsystem = getattr(request.app.state.runtime, "execution_subsystem", None)
    if subsystem is None:
        # Unassembled is a deployment defect and must fail closed with the
        # configuration code, never degrade to an unprobed "everything
        # unavailable" preview (03 §7.3).
        raise DomainError("execution_configuration_invalid", 409)

    try:
        execution = body.config.execution_config()
    except (ValidationError, TypeError, ValueError):
        # The same normalizer serves draft/publish/preview/Run (T3, FR-1); a
        # canonical form that does not add up reuses the existing service-side
        # mapping instead of inventing a preview-only table (03 §7.3, R-30).
        raise DomainError("execution_configuration_invalid", 409) from None

    selector = (
        execution.engine.engine_id,
        execution.engine.protocol_id,
        execution.engine.adapter_version,
    )
    try:
        descriptor = subsystem.registry.metadata(*selector)
    except ConfigurationError as exc:
        if exc.error.code is ExecutionErrorCode.INVALID_REQUEST:
            raise DomainError("execution_configuration_invalid", 409) from None
        raise DomainError("execution_engine_unavailable", 409) from None

    agent_id = body.agent_id
    published_version: int | None = None
    if agent_id is not None:
        try:
            # Same tenant + business/workspace scope as every Agent read: a
            # foreign row answers with the existing ``agent_not_found`` 404 and
            # never a field-hiding 200, so existence does not leak (§7.1).
            row = await business(request).agents.get(user.tenant, agent_id)
        except DomainError as exc:
            if exc.status == 404:
                # R-13: the escalation *attempt* is audited (03 §7.3), with the
                # trusted subject, the route template and the body path only —
                # the foreign agent id value and row are never recorded.
                await record_request_rejection(
                    request,
                    category=CATEGORY_AGENT_SCOPE_NOT_FOUND,
                    field_paths=["body.agent_id"],
                )
            raise
        published_version = row.get("published_version")

    scope = getattr(request.state, "business_scope", None)
    resolution_request = CapabilityResolutionRequest(
        engine_id=execution.engine.engine_id,
        protocol_id=execution.engine.protocol_id,
        adapter_version=execution.engine.adapter_version,
        tenant_id=user.tenant,
        business_scope=scope.business_id if scope is not None else None,
        workspace_id=scope.workspace_id if scope is not None else None,
        agent_id=agent_id,
        agent_published_version=published_version,
        disabled_capabilities=execution.disabled_capabilities,
        # Server-computed constant, never client input (R-17).
        execution_restriction_digest=NO_EXECUTION_RESTRICTIONS,
    )
    try:
        resolution = await subsystem.resolver.resolve(resolution_request)
    except PolicySourceUnavailableError:
        # R-17: a policy-revision source that cannot be observed maps to the
        # stable policy code; defaulting to 0 is forbidden on this face too.
        raise DomainError("execution_policy_unavailable", 409) from None

    return ExecutionPreviewOutput(
        engine=execution.engine,
        config_schema=ExecutionPreviewConfigSchema(
            schema_version=descriptor.config_schema_version,
            fields=_preview_config_field_specs(descriptor.config_schema),
        ),
        # R-21: the unique Effective projection, nothing else.
        capabilities=list(effective_capability_views(resolution.effective)),
    )


@router.get("/ai-teams")
async def list_ai_teams(request: Request, user: TeamRead) -> list[dict]:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        rows = await teams.list_teams(connection, scope)
        people = await teams.executors(connection, scope, [row["default_agent_id"] for row in rows])
        await team_dispatch.diagnose(business(request), connection, scope, people)
        for row in rows:
            teams.summarize(row, people)
        await avatars.attach(connection, scope, "team", rows)
    for row in rows:
        row["mine"] = bool(user.user_id and str(row["owner_user_id"]) == user.user_id)
    return rows


@router.get("/ai-teams/options")
async def ai_team_options(request: Request, user: TeamManage) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        options = await teams.team_options(connection, scope)
        await team_dispatch.diagnose(
            business(request),
            connection,
            scope,
            {person["id"]: person for person in options["agents"]},
        )
        await avatars.attach(connection, scope, "agent", options["agents"])
        return options


@router.post("/ai-teams", status_code=201)
async def create_ai_team(body: teams.TeamDraft, request: Request, user: TeamManage) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.begin() as connection:
        return await teams.save_team(connection, scope, user.actor, body)


@router.get("/ai-teams/{team_id}")
async def get_ai_team(team_id: UUID, request: Request, user: TeamRead) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        detail = await teams.team_detail(connection, scope, team_id)
        people = {member["agent_id"]: member for member in detail["members"]}
        await team_dispatch.diagnose(business(request), connection, scope, people)
        teams.summarize(detail, people)
        await avatars.attach(connection, scope, "team", [detail])
        await avatars.attach(connection, scope, "agent", detail["members"], key="agent_id")
        return detail


@router.put("/ai-teams/{team_id}")
async def save_ai_team(
    team_id: UUID, body: teams.TeamUpdate, request: Request, user: TeamManage
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.begin() as connection:
        return await teams.save_team(connection, scope, user.actor, body, team_id)


@router.get("/ai-teams/{team_id}/tasks")
async def list_ai_team_tasks(team_id: UUID, request: Request, user: TeamTaskRead) -> list[dict]:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        await teams.get_team(connection, scope, team_id)
        return await teams.team_tasks(connection, team_id, user.actor)


@router.post("/ai-teams/{team_id}/tasks", status_code=202)
async def submit_ai_team_task(
    team_id: UUID, body: teams.TeamTaskInput, request: Request, user: TeamTaskSubmit
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    identity = runtime_identity(request, user)
    services = business(request)
    async with services.agents.engine.begin() as connection:
        # Match the existing admission lock order before resolving the default member.
        await execute(connection, "SELECT pg_advisory_xact_lock(71432019)")
        team = await teams.get_team(connection, scope, team_id, lock=True)
        return await team_dispatch.submit(
            services, connection, scope, user.actor, identity, team, body
        )


@router.get("/team-tasks")
async def team_task_page(
    request: Request,
    user: TeamTaskRead,
    team: UUID | None = None,
    employee: str = Query("", max_length=128),
    status: str = Query("", max_length=32),
    start: datetime | None = None,
    end: datetime | None = None,
    page: int = Query(1, ge=1, le=1000000),
    size: int = Query(20, ge=1, le=100),
    managed: bool = False,
    q: str = Query("", max_length=128),
    delivery: str = Query("", max_length=32),
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as c:
        return await teams.task_page(
            c,
            scope,
            user.actor,
            user.user_id,
            team=team,
            employee=employee.strip(),
            status=status,
            start=start,
            end=end,
            page=page,
            size=size,
            managed=managed,
            q=q.strip(),
            delivery=delivery,
        )


@router.get("/ai-teams/{team_id}/tasks/{task_id}")
async def team_task_detail(
    team_id: UUID, task_id: UUID, request: Request, user: TeamTaskRead
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as c:
        return await teams.task_detail(c, scope, team_id, task_id, user.actor)


class TeamControl(teams.TeamInput):
    action: Literal["cancel", "retry", "rerun", "approve", "accept", "return", "revise"]
    note: str = Field(default="", max_length=500)
    content: str | None = Field(default=None, min_length=1, max_length=8000)
    id: UUID


@router.post("/ai-teams/{team_id}/tasks/{task_id}/control")
async def control_team_task(
    team_id: UUID, task_id: UUID, body: TeamControl, request: Request, user: Authenticated
) -> dict:
    review = body.action in ("approve", "accept", "return")
    if not user.can("team.task.review" if review else "team.task.control"):
        raise HTTPException(403, "insufficient_permission")
    scope = persisted_scope(user.tenant, request.state.business_scope)
    services = business(request)
    async with services.agents.engine.begin() as c:
        await execute(c, "SELECT pg_advisory_xact_lock(71432019)")
        team = await teams.get_team(c, scope, team_id, lock=True)
        previous = await teams.get_task(c, team_id, task_id, user.actor)
        if not previous:
            raise DomainError("ai_team_task_not_found", 404)
        if review:
            return await teams.record_decision(
                c, team_id, user.actor, previous, body.action, body.id, body.note
            )
        if body.action == "revise":
            if previous["delivery"] == "revised" and previous["revised_id"] == body.id:
                saved = await teams.get_task(c, team_id, body.id, user.actor)
                if saved and saved["content"] == body.content:
                    return saved
                raise DomainError("ai_team_task_conflict", 409)
            if previous["delivery"] != "returned" or not body.content or body.id == task_id:
                raise DomainError("workspace_review_conflict", 409)
        if body.action == "cancel":
            await team_dispatch.stop(
                services,
                c,
                scope,
                {"team_id": team_id, "id": task_id, "created_by": user.actor},
                "cancelled",
            )
            return await teams.task_detail(c, scope, team_id, task_id, user.actor)
        if previous.get("failure") == "cancellation_unconfirmed":
            raise DomainError("cancellation_unconfirmed", 409)
        if previous["status"] not in ("failed", "cancelled", "timed_out", "completed") or (
            body.action == "retry" and previous["status"] == "completed"
        ):
            raise DomainError("ai_team_task_conflict", 409)
        if body.action == "retry" and previous["executor_id"] != team["default_agent_id"]:
            raise DomainError("ai_team_executor_changed", 409)
        draft = teams.TeamTaskInput(
            id=body.id,
            content=body.content if body.action == "revise" else previous["content"],
            materials=previous["materials"],
            attachment_ids=previous.get("attachment_ids", []),
            timeout_minutes=previous["timeout_minutes"],
            mode=previous["mode"],
            assignments=[
                teams.Assignment(agent_id=item["agent_id"], instruction=item["instruction"])
                for item in previous["steps"][:-1]
            ],
        )
        saved = await team_dispatch.submit(
            services,
            c,
            scope,
            user.actor,
            runtime_identity(request, user),
            team,
            draft,
            previous=previous,
            operation=body.action,
        )
        if body.action == "revise":
            await teams.record_decision(c, team_id, user.actor, previous, body.action, body.id, "")
        return saved


@router.get("/agents/{aid}")
async def agent_detail(aid: UUID, request: Request, user: AgentRead):
    row = await business(request).agents.get(user.tenant, aid)
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        await avatars.attach(connection, scope, "agent", [row])
    return row


ACTIVITY_MAX_DAYS = 90
# Day buckets are cut in the operator's timezone, not the server's: a run at
# 23:30 local time belongs to the day the operator saw it happen, and the trend
# labels would otherwise drift a day away from the wall clock.
#
# A fixed +08:00 offset rather than `ZoneInfo("Asia/Shanghai")`: the zone has
# had no DST since 1991, and a fixed offset needs no tzdata, which minimal
# container images and Windows interpreters do not always ship. The SQL side
# uses the IANA name, which PostgreSQL always carries, and the two agree.
ACTIVITY_TIMEZONE = timezone(timedelta(hours=8), "Asia/Shanghai")


def _activity_window(days: int, start: str | None, end: str | None) -> tuple[datetime, datetime]:
    """Resolve the analytics window as a half-open ``[start, end)`` range.

    ``days`` counts back from today; an explicit ``start``/``end`` pair (both
    ``YYYY-MM-DD``, inclusive) overrides it. The end is exclusive so the last
    day is covered whole and the previous window abuts this one exactly.
    """
    today = datetime.now(ACTIVITY_TIMEZONE).date()
    if start or end:
        try:
            first = date.fromisoformat(start) if start else today
            last = date.fromisoformat(end) if end else today
        except ValueError:
            raise HTTPException(400, "invalid_time_range") from None
        if first > last or last > today:
            raise HTTPException(400, "invalid_time_range")
        if (last - first).days + 1 > ACTIVITY_MAX_DAYS:
            raise HTTPException(400, "invalid_time_range")
    else:
        first = today - timedelta(days=days - 1)
        last = today
    window_start = datetime.combine(first, time.min, tzinfo=ACTIVITY_TIMEZONE)
    window_end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=ACTIVITY_TIMEZONE)
    return window_start, window_end


def _activity_summary(row: dict | None) -> dict:
    """Shape one window's aggregate into the payload the console renders.

    ``total`` counts finished runs only (``completed + failed``); queued,
    running and cancelled runs have no outcome to report and are excluded
    upstream. Rates are ``None`` rather than 0 when nothing finished, so the
    console can tell "no traffic" apart from "everything failed".
    """
    row = row or {}
    completed = int(row.get("completed") or 0)
    failed = int(row.get("failed") or 0)
    total = completed + failed
    avg_duration = row.get("avg_duration")
    return {
        "total": total,
        "completed": completed,
        "failed": failed,
        "avg_duration": float(avg_duration) if avg_duration is not None else None,
        "success_rate": completed / total if total else None,
        "error_rate": failed / total if total else None,
    }


def _activity_deltas(current: dict, previous: dict) -> dict:
    """Period-over-period change, each metric against its own previous value.

    Counts and durations move as relative percentages; the two rates move in
    percentage points, because a rate that goes 96.0% -> 96.2% changed by 0.2
    points, not by 0.2%. A metric with no previous baseline reports ``None``,
    which the console renders as "no comparison" instead of a fake +100%.
    """

    def relative(now: float | None, before: float | None) -> float | None:
        if now is None or not before:
            return None
        return (now - before) / before * 100

    def points(now: float | None, before: float | None) -> float | None:
        if now is None or before is None:
            return None
        return (now - before) * 100

    return {
        "total": relative(current["total"], previous["total"]),
        "avg_duration": relative(current["avg_duration"], previous["avg_duration"]),
        "success_rate": points(current["success_rate"], previous["success_rate"]),
        "error_rate": points(current["error_rate"], previous["error_rate"]),
    }


def _activity_trend(rows: list[dict], window_start: datetime, window_end: datetime) -> list[dict]:
    """Dense daily series: every day in the window appears, gaps filled with 0.

    A sparse series would let the chart skip quiet days and silently compress
    the x axis, so the days are enumerated here rather than trusted from SQL.
    """
    by_day = {row["day"]: row for row in rows}
    days = (window_end - window_start).days
    trend = []
    for offset in range(days):
        day = (window_start + timedelta(days=offset)).date().isoformat()
        row = by_day.get(day) or {}
        completed = int(row.get("completed") or 0)
        failed = int(row.get("failed") or 0)
        trend.append(
            {"day": day, "total": completed + failed, "completed": completed, "failed": failed}
        )
    return trend


@router.get("/agents/{aid}/activity")
async def agent_activity(
    aid: UUID,
    request: Request,
    user: AgentRead,
    days: int = Query(default=7, ge=1, le=ACTIVITY_MAX_DAYS),
    start: str | None = None,
    end: str | None = None,
    status: Literal["all", "failed"] = "all",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    identity = runtime_identity(request, user)
    agents = business(request).agents
    await agents.get(user.tenant, aid)
    window_start, window_end = _activity_window(days, start, end)
    span = window_end - window_start
    params = {
        **teams.scope_params(scope),
        "agent": str(aid),
        "owner": identity.principal_id if identity else None,
        "bound_workspace": identity.workspace_id if identity else None,
    }
    # The window CTE is shared by every query so the summary, the trend and the
    # list always read the same time range and the same authorization rule.
    activity_cte = """WITH activity AS (
                 SELECT r.id,r.status,r.error_code,r.created_at,c.source,
                   extract(epoch FROM r.finished_at - r.started_at)::float8 AS duration
                 FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
                 WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
                   AND r.config->'agent'->>'id'=:agent
                   AND r.created_at >= :window_start AND r.created_at < :window_end
                   AND ((c.authorization_owner_id IS NULL AND c.source <> 'playground')
                        OR (c.authorization_owner_id=:owner AND c.workspace_id=:bound_workspace))
               )"""
    # Only finished runs count: a queued or running run has no outcome yet, and
    # a cancelled one was abandoned rather than answered, so neither belongs in
    # "how did this employee do". Playground stays excluded throughout.
    summary_sql = (
        activity_cte
        + """
               SELECT count(*) FILTER (WHERE source <> 'playground' AND status='completed') AS completed,
                 count(*) FILTER (WHERE source <> 'playground' AND status='failed') AS failed,
                 avg(duration) FILTER (WHERE source <> 'playground'
                   AND status IN ('completed','failed')) AS avg_duration
               FROM activity"""
    )
    async with agents.engine.connect() as connection:
        # Summary deliberately ignores `status` and paging: it answers "how did
        # this employee do over the whole window", not "what is on this page".
        summary = await one(
            connection, summary_sql, **params, window_start=window_start, window_end=window_end
        )
        previous = await one(
            connection,
            summary_sql,
            **params,
            window_start=window_start - span,
            window_end=window_start,
        )
        trend_rows = await many(
            connection,
            activity_cte
            + """
               SELECT to_char(date_trunc('day', created_at AT TIME ZONE 'Asia/Shanghai'), 'YYYY-MM-DD') AS day,
                 count(*) FILTER (WHERE source <> 'playground' AND status='completed') AS completed,
                 count(*) FILTER (WHERE source <> 'playground' AND status='failed') AS failed
               FROM activity GROUP BY 1""",
            **params,
            window_start=window_start,
            window_end=window_end,
        )
        rows = await many(
            connection,
            activity_cte
            + """
               SELECT id,status,error_code,created_at,source,duration
               FROM activity
               WHERE :only_failed = false OR status='failed'
               ORDER BY created_at DESC,id LIMIT :limit OFFSET :offset""",
            **params,
            window_start=window_start,
            window_end=window_end,
            only_failed=status == "failed",
            limit=page_size,
            offset=(page - 1) * page,
        )
        # Counted separately: a window count travels with the rows, so an
        # out-of-range page would report "0 total" instead of the real number.
        counted = await one(
            connection,
            activity_cte
            + """
               SELECT count(*) AS total FROM activity
               WHERE :only_failed = false OR status='failed'""",
            **params,
            window_start=window_start,
            window_end=window_end,
            only_failed=status == "failed",
        )
    current_summary = _activity_summary(summary)
    previous_summary = _activity_summary(previous)
    return {
        "summary": current_summary,
        "previous": previous_summary,
        "deltas": _activity_deltas(current_summary, previous_summary),
        "trend": _activity_trend(trend_rows, window_start, window_end),
        "window": {
            "start": window_start.date().isoformat(),
            "end": (window_end - timedelta(days=1)).date().isoformat(),
            "days": (window_end - window_start).days,
        },
        "total": counted["total"] if counted else 0,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                key: row[key]
                for key in ("id", "status", "error_code", "created_at", "source", "duration")
            }
            for row in rows
        ],
    }


@router.get("/agents/profile/options")
async def new_agent_profile_options(request: Request, user: AgentManage) -> dict[str, object]:
    return await business(request).agents.profile_options(user.tenant)


@router.post("/agents/suggest-profile")
async def suggest_agent_profile(
    body: AgentProfileSuggest, request: Request, user: AgentManage
) -> dict[str, str]:
    """Draft a whole employee profile from the operator's one-line brief.

    Nothing is persisted: the wizard pre-fills its form from the answer and the
    operator may still edit every field before creating the employee.
    """
    return await business(request).agents.suggest_profile(
        user.tenant,
        runtime(request).gateway,
        body.brief,
    )


@router.patch("/agents/{aid}/profile")
async def update_agent_profile(
    aid: UUID, body: AgentProfilePatch, request: Request, user: AgentManage
) -> dict[str, object]:
    return await business(request).agents.update_profile(user.tenant, user.actor, aid, body)


@router.patch("/agents/{aid}/work-status")
async def update_agent_work_status(
    aid: UUID, body: EnabledInput, request: Request, user: AgentManage
) -> dict[str, bool]:
    return await business(request).agents.set_work_enabled(
        user.tenant, user.actor, aid, body.enabled
    )


@router.get("/agents/{aid}/conversations/counts")
async def agent_conversation_counts(aid: UUID, request: Request, user: AgentRead):
    return await business(request).conversations.agent_counts(
        user.tenant, str(aid), scope=request.state.business_scope
    )


@router.get("/agents/{aid}/conversations")
async def agent_conversations(
    aid: UUID,
    request: Request,
    user: AgentRead,
    source: Literal["all", "business", "playground"] = "all",
    q: str = Query(default="", max_length=128),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: Literal["all", "failed"] = "all",
):
    return await business(request).conversations.agent_records(
        user.tenant,
        aid,
        source,
        q,
        page,
        page_size,
        status,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.delete("/agents/{aid}")
async def delete_agent(aid: UUID, request: Request, user: AgentManage, revision: int = Query(ge=1)):
    return await business(request).agents.delete(user.tenant, user.actor, aid, revision)


@router.patch("/agents/{aid}/archive")
async def archive_agent(aid: UUID, body: ArchiveInput, request: Request, user: AgentPublish):
    return await business(request).agents.archive(
        user.tenant, user.actor, aid, body.archived, body.revision
    )


@router.get("/agents/{aid}/diff")
async def agent_diff(aid: UUID, request: Request, user: AgentRead, version: int = Query(ge=1)):
    return await business(request).agents.diff(user.tenant, aid, version)


@router.post("/agents", status_code=201)
async def create_agent(body: AgentDraft, request: Request, user: AgentManage):
    return await business(request).agents.create(user.tenant, user.actor, body)


@router.put("/agents/{aid}")
async def update_agent(aid: UUID, body: DraftUpdate, request: Request, user: AgentManage):
    return await business(request).agents.update(user.tenant, user.actor, aid, body, body.revision)


@router.get("/agents/{aid}/versions")
async def versions(aid: UUID, request: Request, user: AgentRead):
    return await business(request).agents.versions(user.tenant, aid)


@router.post("/agents/{aid}/publish")
async def publish(aid: UUID, body: RevisionInput, request: Request, user: AgentPublish):
    settings = runtime(request).settings
    reason = (
        "persistent_session_disabled"
        if user.tenant in settings.codex_trusted_tenants
        else "tenant_not_allowed"
    )
    return await business(request).agents.publish(
        user.tenant,
        user.actor,
        aid,
        body.revision,
        persistent_cli_unavailable_reason=reason,
        app_server_ready=await validation_workers_ready(
            runtime(request).engine, settings, user.tenant
        ),
    )


@router.post("/agents/{aid}/rollback")
async def rollback(aid: UUID, body: VersionInput, request: Request, user: AgentPublish):
    return await business(request).agents.rollback(
        user.tenant,
        user.actor,
        aid,
        body.version,
        app_server_ready=await validation_workers_ready(
            runtime(request).engine, runtime(request).settings, user.tenant
        ),
    )


@router.get("/tools")
async def tools(request: Request, user: ToolRead):
    return await tool_services(request).tools.list(user.tenant)


@router.post("/tools", status_code=201)
async def create_tool(body: ToolInput, request: Request, user: ToolManage):
    return await tool_services(request).tools.create(user.tenant, user.actor, body)


@router.patch("/tools/{tid}")
async def enable_tool(tid: UUID, body: EnabledInput, request: Request, user: ToolManage):
    return await tool_services(request).tools.toggle(user.tenant, user.actor, tid, body.enabled)


@router.put("/tools/{tid}")
async def update_tool(tid: UUID, body: ToolDraftInput, request: Request, user: ToolManage):
    spec = ToolInput.model_validate(body.model_dump(exclude={"revision"}))
    return await tool_services(request).tools.update(
        user.tenant, user.actor, tid, spec, body.revision
    )


@router.get("/tools/{tid}/versions")
async def tool_versions(tid: UUID, request: Request, user: ToolRead):
    return await tool_services(request).tools.versions(user.tenant, tid)


@router.post("/tools/{tid}/publish")
async def publish_tool(tid: UUID, body: RevisionInput, request: Request, user: ToolManage):
    return await tool_services(request).tools.publish(user.tenant, user.actor, tid, body.revision)


@router.post("/tool-simulations")
async def simulate_tool(body: ToolSimulation, user: ToolManage):
    if not Draft202012Validator(body.definition.parameters).is_valid(body.arguments):
        raise DomainError("invalid_arguments")
    if body.definition.response_schema is not None and not Draft202012Validator(
        body.definition.response_schema
    ).is_valid(body.response):
        raise DomainError("invalid_output_schema")
    return {
        "ok": True,
        "data": body.response,
        "execution_status": "succeeded",
        "simulation": True,
        "upstream_called": False,
    }


@router.get("/tool-calls")
async def tool_calls(request: Request, user: ToolRead, before: UUID | None = None):
    async with runtime(request).engine.connect() as c:
        return await many(
            c,
            "SELECT * FROM tool_calls WHERE tenant_id=:t AND (CAST(:before AS uuid) IS NULL OR (created_at,id) < (SELECT created_at,id FROM tool_calls WHERE id=:before AND tenant_id=:t)) ORDER BY created_at DESC,id DESC LIMIT 100",
            t=user.tenant,
            before=before,
        )


@router.get("/knowledge-bases")
async def bases(request: Request, user: KnowledgeBrowse):
    return await business(request).knowledge.bases(user.tenant)


@router.post("/knowledge-bases", status_code=201)
async def create_base(body: KnowledgeBaseCreateInput, request: Request, user: KnowledgeManage):
    if (body.mode != "keyword") != (body.embedding is not None):
        raise DomainError("embedding_profile_required", 422)
    if body.embedding:
        catalog = business(request).knowledge_workspace.gateway.catalog
        snapshot = await catalog.resolve(user.tenant, body.embedding.id, body.embedding.version)
        if snapshot["spec"]["operation"] != "embed":
            raise DomainError("invalid_knowledge_model_operation", 422)
    return await business(request).knowledge.create_base(
        user.tenant,
        user.actor,
        body.name,
        spec={"description": body.description, "business": body.business, "category": body.type},
        chunking=body.chunking,
        embedding=body.embedding.model_dump(mode="json") if body.embedding else None,
        mode=body.mode,
    )


@router.get("/knowledge-bases/{kid}/documents")
async def documents(kid: UUID, request: Request, user: KnowledgeBrowse):
    return await business(request).knowledge.documents(user.tenant, kid)


@router.post("/knowledge/chunk-preview")
async def chunk_preview(body: ChunkPreview, user: KnowledgeManage):
    return {"chunks": chunk_document(body.content, body.policy), "policy": body.policy.model_dump()}


@router.post("/knowledge-bases/{kid}/uploads", status_code=202)
async def knowledge_upload(
    kid: UUID,
    request: Request,
    user: KnowledgeManage,
    filename: str = Query(min_length=1, max_length=255),
):
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > runtime(request).settings.knowledge_upload_bytes:
            raise DomainError("document_size_exceeded", 413)
    return await business(request).ingestion.create(
        user.tenant, user.actor, kid, filename, bytes(content)
    )


@router.get("/knowledge-bases/{kid}/jobs")
async def knowledge_jobs(kid: UUID, request: Request, user: KnowledgeBrowse):
    return await business(request).ingestion.list(user.tenant, kid)


@router.post("/knowledge-jobs/{jid}/cancel")
async def cancel_knowledge(jid: UUID, request: Request, user: KnowledgeManage):
    return await business(request).ingestion.cancel(user.tenant, user.actor, jid)


@router.post("/knowledge-jobs/{jid}/retry")
async def retry_knowledge(jid: UUID, request: Request, user: KnowledgeManage):
    return await business(request).ingestion.retry(user.tenant, user.actor, jid)


@router.get("/knowledge-jobs/{jid}/pages")
async def knowledge_pages(jid: UUID, request: Request, user: KnowledgeBrowse):
    return await business(request).ingestion.pages(user.tenant, jid)


@router.post("/knowledge-bases/{kid}/vector-index")
async def build_vector_index(kid: UUID, body: ProfileRef, request: Request, user: KnowledgeManage):
    groups = business(request)
    async with groups.knowledge_workspace.engine.connect() as connection:
        base = await groups.knowledge_workspace.base(connection, user.tenant, kid)
    if base["settings"].get("embedding") != body.model_dump(mode="json"):
        raise DomainError("knowledge_embedding_locked", 409)
    return await groups.vector_index.build(user.tenant, user.actor, kid, body)


@router.get("/knowledge-bases/{kid}/vector-search")
async def vector_search(
    kid: UUID, request: Request, user: KnowledgeBrowse, q: str = Query(min_length=1, max_length=500)
):
    return await business(request).vector_index.search(user.tenant, kid, q)


@router.post("/knowledge-bases/{kid}/documents", status_code=201)
async def create_document(kid: UUID, body: DocumentInput, request: Request, user: KnowledgeManage):
    return await business(request).knowledge.save_document(user.tenant, user.actor, kid, body)


@router.put("/knowledge-bases/{kid}/documents/{did}")
async def update_document(
    kid: UUID,
    did: UUID,
    body: DocumentInput,
    request: Request,
    user: KnowledgeManage,
    version: Annotated[int, Query(ge=1)],
):
    return await business(request).knowledge.save_document(
        user.tenant, user.actor, kid, body, did, version
    )


@router.patch("/documents/{did}")
async def enable_document(did: UUID, body: EnabledInput, request: Request, user: KnowledgeManage):
    return await business(request).knowledge.toggle(user.tenant, user.actor, did, body.enabled)


@router.get("/knowledge/search")
async def search(
    request: Request,
    user: KnowledgeBrowse,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    kb: UUID | None = None,
):
    return await business(request).knowledge.search(user.tenant, q, [kb] if kb else None)


@router.get("/channels")
async def channels(request: Request, user: ChannelRead):
    return await business(request).channels.list(user.tenant)


@router.get("/channels/providers")
async def channel_providers(request: Request, user: ChannelRead):
    return business(request).channels.providers(request_locale(request))


@router.post("/channels", status_code=201)
async def channel(body: ChannelInput, request: Request, user: ChannelManage):
    return await business(request).channels.create(
        user.tenant,
        user.actor,
        body.name,
        body.application_id,
        body.application_version,
        body.signing_secret_ref,
        provider=body.provider,
        config=body.config,
        credentials=body.credentials,
    )


@router.put("/channels/{cid}/application-version")
async def switch_channel_application_version(
    cid: UUID,
    body: ChannelApplicationVersionInput,
    request: Request,
    user: ChannelManage,
):
    return await business(request).channels.switch_application_version(
        user.tenant,
        user.actor,
        cid,
        body.application_version,
    )


@router.post("/channels/{cid}/config")
async def configure_channel(
    cid: UUID, body: ChannelUpdateInput, request: Request, user: ChannelManage
):
    return await business(request).channels.update(
        user.tenant,
        user.actor,
        cid,
        config=body.config,
        credentials=body.credentials,
    )


@router.patch("/channels/{cid}")
async def toggle_channel(cid: UUID, body: EnabledInput, request: Request, user: ChannelManage):
    return await business(request).channels.toggle(user.tenant, user.actor, cid, body.enabled)


@router.delete("/channels/{cid}", status_code=204)
async def delete_channel(cid: UUID, request: Request, user: ChannelManage):
    await business(request).channels.delete(user.tenant, user.actor, cid)


@router.post("/channels/{cid}/rotate-token")
async def rotate_channel(cid: UUID, request: Request, user: ChannelManage):
    return await business(request).channels.rotate(user.tenant, user.actor, cid)


@router.get("/channels/{cid}/deliveries")
async def channel_deliveries(
    cid: UUID,
    request: Request,
    user: ChannelRead,
    page: int = Query(default=1, ge=1),
):
    return await business(request).channels.deliveries(user.tenant, cid, page)


@router.post("/channels/{cid}/deliveries/{did}/retry")
async def retry_channel_delivery(cid: UUID, did: UUID, request: Request, user: ChannelManage):
    return await business(request).channels.retry_delivery(user.tenant, user.actor, cid, did)


@ingress.post("/ingress/channels/{cid}/messages", status_code=202)
async def ingest(
    cid: UUID,
    body: IncomingMessage,
    request: Request,
    x_channel_token: Annotated[str, Header()],
    x_channel_timestamp: Annotated[str | None, Header()] = None,
    x_channel_signature: Annotated[str | None, Header()] = None,
):
    await business(request).channels.verify_signature(
        cid, await request.body(), x_channel_timestamp, x_channel_signature
    )
    return await business(request).channels.ingest(cid, x_channel_token, body)


@ingress.get("/ingress/channels/{cid}/replies")
async def channel_replies(
    cid: UUID,
    request: Request,
    x_channel_token: Annotated[str, Header()],
    session_id: Annotated[str, Query(min_length=1, max_length=128)],
    after: Annotated[int, Query(ge=0)] = 0,
):
    return await business(request).channels.replies(cid, x_channel_token, session_id, after)


@ingress.api_route(
    "/ingress/channels/{cid}/webhook/{provider}",
    methods=["GET", "POST"],
    status_code=200,
)
async def channel_webhook(cid: UUID, provider: str, request: Request):
    result = await business(request).channels.webhook(
        cid,
        provider,
        await request.body(),
        dict(request.query_params),
        dict(request.headers),
    )
    if result.ack is not None:
        return JSONResponse(result.ack)
    if result.challenge is not None:
        if provider == "feishu":
            return JSONResponse({"challenge": str(result.challenge)})
        return PlainTextResponse(str(result.challenge))
    if provider in {"wecom", "wecom_kf", "slack"}:
        return PlainTextResponse("")
    if provider == "dingtalk":
        return JSONResponse({"success": True})
    if provider == "feishu":
        return JSONResponse({"code": 0, "msg": "success"})
    return JSONResponse({"ok": True})


@router.get("/enterprise/overview")
async def enterprise_overview(request: Request, user: ObservabilityRead) -> dict:
    from .enterprise_dashboard import dashboard

    return await dashboard(request, user)


@router.get("/observability/summary")
async def summary(request: Request, user: ObservabilityRead):
    return await application(request).observability.summary(
        user.tenant, scope=request.state.business_scope
    )


@router.get("/observability/gateways")
async def gateway_metrics(request: Request, user: ObservabilityRead):
    return await application(request).observability.gateways(user.tenant)


@router.get("/observability/memory")
async def memory_metrics(
    request: Request,
    user: ObservabilityRead,
    window_hours: Annotated[int, Query(ge=1, le=168)] = 24,
):
    # Phase 4 (FR-7): extraction volume, injection hit rate, pending backlog,
    # governance/decay counters, reinforcement and memory_search telemetry.
    # Phase 7 Task 3: window_hours scopes the new health sections (tasks,
    # search modes/quality, agents, injection); Phase 4 sections keep their
    # fixed windows either way.
    return await application(request).observability.memory_summary(user.tenant, window_hours)


@router.get("/observability/memory/alerts")
async def memory_alerts(
    request: Request,
    user: ObservabilityRead,
    window_hours: Annotated[int, Query(ge=1, le=168)] = 24,
):
    # Phase 7 Task 3: recent memory.alert.* firings (Task 2 audit rows),
    # newest first, capped server-side at the latest 200 rows.
    return await application(request).observability.memory_alerts(user.tenant, window_hours)


@router.get("/observability/sandbox/{rid}")
async def sandbox_operations(rid: UUID, request: Request, user: SandboxAudit) -> JSONResponse:
    identity = runtime_identity(request, user)
    if identity is None:
        raise DomainError("IDENTITY_REQUIRED", 403)
    result = await application(request).observability.sandbox_summary(rid, identity)
    if result is None:
        raise DomainError("not_found", 404)
    return JSONResponse(result, headers={"Cache-Control": "private, no-store"})


@router.get("/observability/runs/{rid}/detail")
async def run_detail(rid: UUID, request: Request, user: ObservabilityRead) -> dict:
    run = await request.app.state.runtime.repository.get(
        rid, user.tenant, request.state.business_scope
    )
    if run is None:
        raise DomainError("not_found", 404)
    await verify_observation(request, user, run)
    return await application(request).observability.run_detail(user.tenant, run)


@router.get("/observability/runs/{rid}/steps")
async def run_steps(
    rid: UUID,
    request: Request,
    user: ObservabilityRead,
    after: Annotated[int, Query(ge=0, le=9223372036854775807)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    watermark: Annotated[int | None, Query(ge=0, le=9223372036854775807)] = None,
) -> dict:
    run = await request.app.state.runtime.repository.get(
        rid, user.tenant, request.state.business_scope
    )
    if run is None:
        raise DomainError("not_found", 404)
    await verify_observation(request, user, run)
    return await application(request).observability.run_steps(run, after, limit, watermark)


@router.get("/observability/runs/{rid}/trace")
async def unified_trace(rid: UUID, request: Request, user: ObservabilityRead):
    repository = request.app.state.runtime.repository
    run = await repository.get(rid, user.tenant, request.state.business_scope)
    if run is None:
        raise DomainError("not_found", 404)
    await verify_observation(request, user, run)
    if user.user_id and run["config"].get("service_actor"):
        # The owner trace includes raw configuration and tool records.
        detail = await application(request).observability.run_detail(user.tenant, run)
        return {
            "id": rid,
            "status": detail["status"],
            "service_actor": detail["service_actor"],
            "model_calls": detail["models"],
            "tool_calls": detail["tools"],
        }
    return await application(request).observability.trace(
        user.tenant, rid, scope=request.state.business_scope
    )


@router.get("/observability/runs")
async def runs(
    request: Request,
    user: ObservabilityRead,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
):
    return await application(request).observability.runs(
        user.tenant,
        page,
        page_size,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
        audit_services=user.can("audit.read"),
    )


@router.get("/audit")
async def audit(
    request: Request,
    user: AuditRead,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    action_type: Annotated[str | None, Query(max_length=160)] = None,
):
    return await application(request).observability.audit(
        user.tenant,
        page,
        page_size,
        action_type,
        scope=request.state.business_scope,
    )


@router.get("/agents/{aid}/evaluation-cases")
async def cases(aid: UUID, request: Request, user: EvaluationRead):
    return await application(request).evaluation.cases(user.tenant, aid)


@router.post("/agents/{aid}/evaluation-cases", status_code=201)
async def create_case(aid: UUID, body: EvaluationCase, request: Request, user: EvaluationManage):
    return await application(request).evaluation.create(user.tenant, user.actor, aid, body)


@router.get("/agents/{aid}/evaluation-cases/template")
async def evaluation_case_template(
    aid: UUID,
    request: Request,
    user: EvaluationRead,
    locale: str | None = Query(None, max_length=35),
):
    content, filename = await application(request).evaluation.template(
        user.tenant, aid, locale=resolve_locale(locale, request.headers.get("accept-language"))
    )
    return StreamingResponse(
        io.BytesIO(content),
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Content-Length": str(len(content)),
        },
    )


@router.post("/agents/{aid}/evaluation-cases/import")
async def import_evaluation_cases(
    aid: UUID, request: Request, user: EvaluationManage, filename: str = Query("", max_length=255)
):
    content = bytearray()
    async for chunk in request.stream():
        content.extend(chunk)
        if len(content) > EVALUATION_WORKBOOK_BYTES:
            raise DomainError("workbook_size_exceeded", 413)
    return await application(request).evaluation.import_workbook(
        user.tenant, user.actor, aid, bytes(content), filename
    )


@router.patch("/agents/{aid}/evaluation-cases/{cid}")
async def update_case(
    aid: UUID, cid: UUID, body: EvaluationCase, request: Request, user: EvaluationManage
):
    return await application(request).evaluation.update(user.tenant, user.actor, aid, cid, body)


@router.delete("/agents/{aid}/evaluation-cases/{cid}")
async def delete_case(aid: UUID, cid: UUID, request: Request, user: EvaluationManage):
    return await application(request).evaluation.delete(user.tenant, user.actor, aid, cid)


@router.post("/agents/{aid}/evaluation-cases/{cid}/run")
async def run_case(
    aid: UUID,
    cid: UUID,
    request: Request,
    user: EvaluationRun,
    body: ScoringOptions | None = None,
):
    return await application(request).evaluation.run_case(user.tenant, user.actor, aid, cid, body)


@router.get("/agents/{aid}/evaluation-reports")
async def reports(
    aid: UUID,
    request: Request,
    user: EvaluationRead,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    agent_version: int | None = None,
):
    return await application(request).evaluation.reports(
        user.tenant, aid, page, page_size, agent_version
    )


@router.get("/agents/{aid}/evaluation-trend")
async def evaluation_trend(
    aid: UUID,
    request: Request,
    user: EvaluationRead,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.trend(user.tenant, aid, limit)


@router.post("/agents/{aid}/evaluate")
async def evaluate(
    aid: UUID, request: Request, user: EvaluationRun, body: ScoringOptions | None = None
):
    return await application(request).evaluation.run(user.tenant, user.actor, aid, body)


@router.get("/evaluation/overview")
async def evaluation_overview(
    request: Request,
    user: EvaluationRead,
    report_limit: Annotated[int, Query(ge=1, le=1000)] = 500,
):
    """Cross-agent quality board; replaces the per-agent picker that duplicated
    the agent-scoped evaluation tab."""
    return await application(request).evaluation.overview(user.tenant, report_limit)


@router.get("/evaluation/reviews")
async def evaluation_reviews(
    request: Request,
    user: EvaluationRead,
    status: Literal["needs_review", "error", "failed", "passed", "all"] = "needs_review",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.reviews(user.tenant, status, page, page_size)


@router.get("/evaluation/regressions")
async def evaluation_regressions(
    request: Request,
    user: EvaluationRead,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.regressions(user.tenant, page, page_size)


@router.get("/policy")
async def effective_policy(request: Request, user: ObservabilityRead):
    settings = request.app.state.settings
    return {
        key: getattr(settings, key)
        for key in [
            "model_backend",
            "model_name",
            "max_model_rounds",
            "max_tool_calls",
            "worker_concurrency",
            "tool_allowed_hosts",
        ]
    }


def _gov_pagination(page: str | None, page_size: str | None) -> tuple[int, int, int]:
    def parse(raw: str | None, default: int, maximum: int | None) -> int:
        if raw is None or raw == "":
            return default
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise HTTPException(400, "invalid_pagination") from None
        if value < 1 or (maximum is not None and value > maximum):
            raise HTTPException(400, "invalid_pagination")
        return value

    number = parse(page, 1, None)
    size = parse(page_size, 20, 100)
    return number, size, (number - 1) * size


def _gov_time(raw: str | None):
    if raw is None or raw == "":
        return None
    if len(raw) > 64:
        raise HTTPException(400, "invalid_time_range")
    try:
        value = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        raise HTTPException(400, "invalid_time_range") from None
    # A timestamp without an explicit offset is interpreted as UTC (noqa: FURB162).
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _gov_choice(raw: str | None, allowed: frozenset[str], default: str | None = None):
    if raw is None or raw == "":
        return default
    if raw not in allowed:
        raise HTTPException(400, "invalid_filter")
    return raw


def _gov_text(raw: str | None) -> str | None:
    if raw is None or raw == "":
        return None
    if len(raw) > _GOV_MAX_FILTER_CHARS:
        raise HTTPException(400, "invalid_filter")
    return raw


def _gov_uuid(raw: str | None) -> UUID | None:
    if raw is None or raw == "":
        return None
    try:
        return UUID(str(raw))
    except (TypeError, ValueError):
        raise HTTPException(400, "invalid_filter") from None


def _gov_tenant_clause(
    user_tenant: str, requested: str | None, alias: str = "", *, allow_null: bool = False
) -> tuple[str, dict[str, object]]:
    """Tenant predicate; a request for another tenant fails closed to no rows."""
    if requested and requested != user_tenant:
        return "1=0", {}
    column = f"{alias}.tenant_id" if alias else "tenant_id"
    expression = f"{column}=:gov_tenant"
    if allow_null:
        expression = f"({alias}.id IS NULL OR {expression})" if alias else expression
    return expression, {"gov_tenant": user_tenant}


def _gov_scope_clause(request: Request, user_tenant: str, alias: str = "r"):
    """Trusted business/workspace scope for a LEFT JOIN runtime_runs alias."""
    scope = resolve_scope(user_tenant, getattr(request.state, "business_scope", None))
    clause, params = scope_predicate(scope, alias)
    return f"({alias}.id IS NULL OR {clause})", params


def _gov_extra_scope_clause(business: str | None, workspace: str | None, alias: str = "r"):
    parts: list[str] = []
    params: dict[str, object] = {}
    if business:
        parts.append(f"{alias}.business_id=:gov_business")
        params["gov_business"] = business
    if workspace:
        parts.append(f"{alias}.workspace_id=:gov_workspace")
        params["gov_workspace"] = workspace
    return (" AND ".join(parts) if parts else "1=1"), params


def _gov_scope_view(business_id: object, workspace_id: object):
    if business_id is None and workspace_id is None:
        return None
    return {"business_id": business_id, "workspace_id": workspace_id}


def _gov_db_error(exc: Exception) -> HTTPException:
    logger.warning("execution governance query failed: %s", type(exc).__name__)
    return HTTPException(400, "governance_query_failed")


@router.get("/observability/execution/fencing-denials")
async def governance_fencing_denials(
    request: Request,
    user: ExecutionAudit,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    reason: Annotated[str | None, Query(max_length=64)] = None,
    operation: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    number, size, offset = _gov_pagination(page, page_size)
    start, end = _gov_time(from_), _gov_time(to)
    reason_v = _gov_choice(reason, _GOV_FENCING_REASONS)
    operation_v = _gov_choice(operation, _GOV_FENCING_OPERATIONS)
    business_v, workspace_v = _gov_text(business_scope), _gov_text(workspace)
    clauses, params = ["1=1"], {}
    if start is not None:
        clauses.append("d.created_at>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("d.created_at<=:gov_to")
        params["gov_to"] = end
    if reason_v:
        clauses.append("d.reason=:gov_reason")
        params["gov_reason"] = reason_v
    if operation_v:
        clauses.append("d.operation=:gov_operation")
        params["gov_operation"] = operation_v
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "r", allow_null=True)
    clauses.append(tenant_sql)
    params.update(tenant_params)
    scope_sql, scope_params = _gov_scope_clause(request, user.tenant)
    clauses.append(scope_sql)
    params.update(scope_params)
    extra_sql, extra_params = _gov_extra_scope_clause(business_v, workspace_v)
    if extra_sql != "1=1":
        clauses.append(extra_sql)
        params.update(extra_params)
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM execution_fencing_denials d LEFT JOIN runtime_runs r ON r.id=d.run_id "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text("SELECT count(*)" + join + where), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT d.run_id,d.operation,d.reason,d.stale_owner,
                             d.stale_lease_epoch,d.current_owner,d.current_lease_epoch,
                             d.created_at,r.tenant_id,r.business_id,r.workspace_id"""
                            + join
                            + where
                            + " ORDER BY d.created_at DESC,d.run_id LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = [
        {
            "run_id": str(row["run_id"]),
            "operation": row["operation"],
            "reason": row["reason"],
            "stale_owner": str(row["stale_owner"]) if row["stale_owner"] else None,
            "stale_lease_epoch": row["stale_lease_epoch"],
            "current_owner": str(row["current_owner"]) if row["current_owner"] else None,
            "current_lease_epoch": row["current_lease_epoch"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "tenant_id": row["tenant_id"],
            "scope": _gov_scope_view(row["business_id"], row["workspace_id"]),
            "deployment_level": row["tenant_id"] is None,
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": number, "page_size": size}


@router.get("/observability/execution/cleanup-failures")
async def governance_cleanup_failures(
    request: Request,
    user: ExecutionAudit,
    category: Annotated[str | None, Query(max_length=64)] = None,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    number, size, offset = _gov_pagination(page, page_size)
    category_v = _gov_choice(category, _GOV_CLEANUP_CATEGORIES)
    start, end = _gov_time(from_), _gov_time(to)
    business_v, workspace_v = _gov_text(business_scope), _gov_text(workspace)
    clauses: list[str] = []
    params: dict[str, object] = {}
    if category_v is None:
        clauses.append(
            "(r.cleanup_status='failed' OR (r.cancel_requested_at IS NOT NULL"
            " AND r.cancel_confirmed_at IS NULL))"
        )
    elif category_v == "failed":
        clauses.append("r.cleanup_status='failed'")
    else:
        clauses.append("r.cancel_requested_at IS NOT NULL AND r.cancel_confirmed_at IS NULL")
    if start is not None:
        clauses.append("r.cleanup_updated_at>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("r.cleanup_updated_at<=:gov_to")
        params["gov_to"] = end
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "r")
    clauses.append(tenant_sql)
    params.update(tenant_params)
    scope_sql, scope_params = _gov_scope_clause(request, user.tenant)
    clauses.append(scope_sql)
    params.update(scope_params)
    extra_sql, extra_params = _gov_extra_scope_clause(business_v, workspace_v)
    if extra_sql != "1=1":
        clauses.append(extra_sql)
        params.update(extra_params)
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM runtime_runs r "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text("SELECT count(*)" + join + where), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT r.id,r.cleanup_status,r.cleanup_updated_at,
                             r.cancel_requested_at,r.cancel_confirmed_at,
                             r.tenant_id,r.business_id,r.workspace_id"""
                            + join
                            + where
                            + " ORDER BY r.cleanup_updated_at DESC NULLS LAST,r.id"
                            " LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = []
    for row in rows:
        category_value = "failed" if row["cleanup_status"] == "failed" else "unconfirmed_cancel"
        items.append(
            {
                "run_id": str(row["id"]),
                "category": category_value,
                "cleanup_status": row["cleanup_status"],
                "cleanup_updated_at": (
                    row["cleanup_updated_at"].isoformat() if row["cleanup_updated_at"] else None
                ),
                "cancel_requested_at": (
                    row["cancel_requested_at"].isoformat() if row["cancel_requested_at"] else None
                ),
                "cancel_confirmed_at": (
                    row["cancel_confirmed_at"].isoformat() if row["cancel_confirmed_at"] else None
                ),
                "tenant_id": row["tenant_id"],
                "scope": _gov_scope_view(row["business_id"], row["workspace_id"]),
            }
        )
    return {"items": items, "total": total, "page": number, "page_size": size}


@router.get("/observability/execution/outbox")
async def governance_outbox(
    request: Request,
    user: ExecutionAudit,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    """Read-only Outbox metrics. No dispatch/reconcile/publish side effect."""
    number, size, offset = _gov_pagination(page, page_size)
    business_v, workspace_v = _gov_text(business_scope), _gov_text(workspace)
    clauses, params = [], {}
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "r")
    clauses.append(tenant_sql)
    params.update(tenant_params)
    scope_sql, scope_params = _gov_scope_clause(request, user.tenant)
    clauses.append(scope_sql)
    params.update(scope_params)
    extra_sql, extra_params = _gov_extra_scope_clause(business_v, workspace_v)
    if extra_sql != "1=1":
        clauses.append(extra_sql)
        params.update(extra_params)
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM runtime_event_outbox o JOIN runtime_runs r ON r.id=o.run_id "
    try:
        async with runtime(request).engine.connect() as conn:
            pending = int(
                await conn.scalar(
                    text("SELECT count(*)" + join + where + " AND o.status='pending'"), params
                )
                or 0
            )
            oldest = await conn.scalar(
                text("SELECT MIN(o.available_at)" + join + where + " AND o.status='pending'"),
                params,
            )
            stall = await conn.scalar(
                text(
                    "SELECT EXTRACT(EPOCH FROM (now()-MIN(o.available_at)))"
                    + join
                    + where
                    + " AND o.status='pending'"
                ),
                params,
            )
            published_24h = int(
                await conn.scalar(
                    text(
                        "SELECT count(*)"
                        + join
                        + where
                        + " AND o.status='published'"
                        + " AND o.published_at>=now()-interval '24 hours'"
                    ),
                    params,
                )
                or 0
            )
            error_where = where + " AND o.status='pending' AND o.last_error IS NOT NULL"
            total = int(
                await conn.scalar(text("SELECT count(*)" + join + error_where), params) or 0
            )
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT o.run_id,o.seq,o.attempts,o.available_at,o.last_error"""
                            + join
                            + error_where
                            + " ORDER BY o.available_at,o.run_id,o.seq"
                            " LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    last_errors = [
        {
            "run_id": str(row["run_id"]),
            "seq": row["seq"],
            "attempts": row["attempts"],
            "available_at": row["available_at"].isoformat() if row["available_at"] else None,
            "last_error": str(row["last_error"] or "")[:_GOV_MAX_FILTER_CHARS],
        }
        for row in rows
    ]
    return {
        "pending_count": pending,
        "oldest_available_at": oldest.isoformat() if oldest else None,
        "stall_seconds": float(stall) if stall is not None else None,
        "last_errors": last_errors,
        "published_24h": published_24h,
        "total": total,
        "page": number,
        "page_size": size,
    }


@router.get("/observability/execution/usage-conflicts")
async def governance_usage_conflicts(
    request: Request,
    user: ExecutionAudit,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    run_id: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    kind: Annotated[str | None, Query(max_length=32)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    """Supersession links and duplicate-source evidence; never re-aggregates usage."""
    number, size, offset = _gov_pagination(page, page_size)
    start, end = _gov_time(from_), _gov_time(to)
    run_v = _gov_uuid(run_id)
    kind_v = _gov_choice(kind, _GOV_USAGE_KINDS)
    # tenant_id/business_scope/workspace are accepted for contract symmetry;
    # this table carries tenant_id only, so scope filtering is tenant-based.
    clauses, params = [], {}
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "u")
    clauses.append(tenant_sql)
    params.update(tenant_params)
    if start is not None:
        clauses.append("u.created_at>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("u.created_at<=:gov_to")
        params["gov_to"] = end
    if run_v is not None:
        clauses.append("u.run_id=:gov_run")
        params["gov_run"] = run_v
    base_where = " WHERE " + " AND ".join(clauses)
    chain_select = (
        "SELECT u.id,u.run_id,u.tenant_id,u.source,u.source_event_id,u.supersedes_id,"
        "u.usage,u.cost,u.is_estimate,u.created_at,'chain' AS kind"
        " FROM runtime_usage_ledger u" + base_where + " AND u.supersedes_id IS NOT NULL"
    )
    dup_select = (
        "SELECT u.id,u.run_id,u.tenant_id,u.source,u.source_event_id,u.supersedes_id,"
        "u.usage,u.cost,u.is_estimate,u.created_at,'duplicate' AS kind"
        " FROM runtime_usage_ledger u"
        + base_where
        + " AND EXISTS (SELECT 1 FROM runtime_usage_ledger v"
        " WHERE v.run_id=u.run_id AND v.source=u.source AND v.id<>u.id)"
    )
    if kind_v == "chain":
        combined = chain_select
    elif kind_v == "duplicate":
        combined = dup_select
    else:
        combined = chain_select + " UNION ALL " + dup_select
    cte = " WITH gov_all AS (" + combined + ") "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text(cte + "SELECT count(*) FROM gov_all"), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            cte
                            + """SELECT id,run_id,tenant_id,source,source_event_id,
                               supersedes_id,usage,cost,is_estimate,created_at,kind
                               FROM gov_all ORDER BY created_at DESC,id
                               LIMIT :gov_limit OFFSET :gov_offset"""
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = [
        {
            "run_id": str(row["run_id"]),
            "tenant_id": row["tenant_id"],
            "source": row["source"],
            "source_event_id": row["source_event_id"],
            "supersedes_id": str(row["supersedes_id"]) if row["supersedes_id"] else None,
            "usage": row["usage"],
            "cost": str(row["cost"]) if row["cost"] is not None else None,
            "is_estimate": row["is_estimate"],
            "kind": row["kind"],
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": number, "page_size": size}


@router.get("/observability/execution/replay-gaps")
async def governance_replay_gaps(
    request: Request,
    user: ExecutionAudit,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    run_id: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    number, size, offset = _gov_pagination(page, page_size)
    start, end = _gov_time(from_), _gov_time(to)
    run_v = _gov_uuid(run_id)
    business_v, workspace_v = _gov_text(business_scope), _gov_text(workspace)
    clauses, params = [], {}
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "g")
    clauses.append(tenant_sql)
    params.update(tenant_params)
    scope_sql, scope_params = _gov_scope_clause(request, user.tenant)
    clauses.append(scope_sql)
    params.update(scope_params)
    extra_sql, extra_params = _gov_extra_scope_clause(business_v, workspace_v)
    if extra_sql != "1=1":
        clauses.append(extra_sql)
        params.update(extra_params)
    if start is not None:
        clauses.append("g.created_at>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("g.created_at<=:gov_to")
        params["gov_to"] = end
    if run_v is not None:
        clauses.append("g.run_id=:gov_run")
        params["gov_run"] = run_v
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM execution_replay_gap_events g LEFT JOIN runtime_runs r ON r.id=g.run_id "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text("SELECT count(*)" + join + where), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT g.id,g.run_id,g.requested_cursor_seq,
                             g.retention_floor_seq,g.reason_code,g.created_at,
                             g.tenant_id,r.business_id,r.workspace_id"""
                            + join
                            + where
                            + " ORDER BY g.created_at DESC,g.id"
                            " LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = [
        {
            "id": str(row["id"]),
            "run_id": str(row["run_id"]),
            "requested_cursor_seq": row["requested_cursor_seq"],
            "retention_floor_seq": row["retention_floor_seq"],
            "reason_code": row["reason_code"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "tenant_id": row["tenant_id"],
            "scope": _gov_scope_view(row["business_id"], row["workspace_id"]),
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": number, "page_size": size}


@router.get("/observability/execution/parser-diagnostics")
async def governance_parser_diagnostics(
    request: Request,
    user: ExecutionAudit,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    business_scope: Annotated[str | None, Query(max_length=128)] = None,
    workspace: Annotated[str | None, Query(max_length=128)] = None,
    bucket: Annotated[str | None, Query(max_length=16)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    """Classified counts only. Raw samples and Secrets are never selected."""
    number, size, offset = _gov_pagination(page, page_size)
    start, end = _gov_time(from_), _gov_time(to)
    category_v = _gov_choice(category, _GOV_PARSER_CATEGORIES)
    business_v, workspace_v = _gov_text(business_scope), _gov_text(workspace)
    if _gov_text(bucket) not in (None, "hour", "day"):
        raise HTTPException(400, "invalid_filter")
    clauses, params = [], {}
    if tenant_id and tenant_id != user.tenant:
        clauses.append("1=0")
    else:
        # A missing tenant means deployment-level; it is visible to any admin.
        clauses.append("(d.tenant_id IS NULL OR d.tenant_id=:gov_tenant)")
        params["gov_tenant"] = user.tenant
    scope_sql, scope_params = _gov_scope_clause(request, user.tenant)
    clauses.append(scope_sql)
    params.update(scope_params)
    extra_sql, extra_params = _gov_extra_scope_clause(business_v, workspace_v)
    if extra_sql != "1=1":
        clauses.append(extra_sql)
        params.update(extra_params)
    if start is not None:
        clauses.append("d.bucket_start>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("d.bucket_start<=:gov_to")
        params["gov_to"] = end
    if category_v:
        clauses.append("d.category=:gov_category")
        params["gov_category"] = category_v
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM execution_parser_diagnostics d LEFT JOIN runtime_runs r ON r.id=d.run_id "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text("SELECT count(*)" + join + where), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT d.bucket_start,d.category,d.reason_code,d.count,
                             d.tenant_id,d.run_id"""
                            + join
                            + where
                            + " ORDER BY d.bucket_start DESC,d.category,d.id"
                            " LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = [
        {
            "bucket_start": (row["bucket_start"].isoformat() if row["bucket_start"] else None),
            "category": row["category"],
            "reason_code": str(row["reason_code"] or "")[:_GOV_MAX_FILTER_CHARS],
            "count": row["count"],
            "tenant_id": row["tenant_id"],
            "run_id": str(row["run_id"]) if row["run_id"] else None,
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": number, "page_size": size}


@router.get("/observability/execution/credential-audit")
async def governance_credential_audit(
    request: Request,
    user: ExecutionAudit,
    action: Annotated[str | None, Query(max_length=64)] = None,
    from_: Annotated[str | None, Query(alias="from", max_length=64)] = None,
    to: Annotated[str | None, Query(max_length=64)] = None,
    tenant_id: Annotated[str | None, Query(max_length=128)] = None,
    page: Annotated[str | None, Query(max_length=16)] = None,
    page_size: Annotated[str | None, Query(max_length=16)] = None,
):
    """Secret-free credential audit. Tenant-only filtering (no business scope)."""
    number, size, offset = _gov_pagination(page, page_size)
    action_v = _gov_choice(action, _GOV_CREDENTIAL_ACTIONS)
    start, end = _gov_time(from_), _gov_time(to)
    clauses, params = [], {}
    tenant_sql, tenant_params = _gov_tenant_clause(user.tenant, tenant_id, "a")
    clauses.append(tenant_sql)
    params.update(tenant_params)
    if action_v:
        clauses.append("a.action=:gov_action")
        params["gov_action"] = action_v
    if start is not None:
        clauses.append("a.created_at>=:gov_from")
        params["gov_from"] = start
    if end is not None:
        clauses.append("a.created_at<=:gov_to")
        params["gov_to"] = end
    where = " WHERE " + " AND ".join(clauses)
    join = " FROM execution_credential_audit a "
    try:
        async with runtime(request).engine.connect() as conn:
            total = int(await conn.scalar(text("SELECT count(*)" + join + where), params) or 0)
            rows = (
                (
                    await conn.execute(
                        text(
                            """SELECT a.id,a.credential_ref,a.action,a.outcome,
                             a.reason_code,a.actor,a.created_at,a.tenant_id"""
                            + join
                            + where
                            + " ORDER BY a.created_at DESC,a.id"
                            " LIMIT :gov_limit OFFSET :gov_offset"
                        ),
                        {**params, "gov_limit": size, "gov_offset": offset},
                    )
                )
                .mappings()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _gov_db_error(exc) from None
    items = [
        {
            "id": str(row["id"]),
            "credential_ref": str(row["credential_ref"]) if row["credential_ref"] else None,
            "action": row["action"],
            "outcome": row["outcome"],
            "reason_code": str(row["reason_code"] or "")[:_GOV_MAX_FILTER_CHARS],
            "actor": str(row["actor"] or "")[:_GOV_MAX_FILTER_CHARS],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "tenant_id": row["tenant_id"],
        }
        for row in rows
    ]
    return {"items": items, "total": total, "page": number, "page_size": size}
