import inspect
import io
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, get_args, get_origin
from urllib.parse import quote
from uuid import UUID, uuid4

import annotated_types
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.customer_service.authorization import (
    runtime_identity,
    verify_conversation_access,
    verify_handoff_access,
    verify_runtime_owner,
)
from agent_platform.applications.security_audit import (
    CATEGORY_AGENT_SCOPE_NOT_FOUND,
    record_request_rejection,
)
from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.agent_config.service import (
    AgentConfig,
    AgentDraft,
    AgentProfilePatch,
    AgentProfileSuggest,
)
from agent_platform.business_capabilities.channel.service import IncomingMessage
from agent_platform.business_capabilities.customer_service.service import UNSET
from agent_platform.business_capabilities.evaluation.scoring import ProfileRef, ScoringOptions
from agent_platform.business_capabilities.evaluation.service import EvaluationCase
from agent_platform.business_capabilities.knowledge.chunking import ChunkingPolicy, chunk_document
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.agent_execution.capability.resolver import (
    CapabilityResolutionRequest,
    PolicySourceUnavailableError,
)
from agent_platform.core_platform.agent_execution.contracts.capabilities import (
    NO_EXECUTION_RESTRICTIONS,
    EffectiveCapabilityDecision,
    effective_capability_views,
)
from agent_platform.core_platform.agent_execution.contracts.config import EngineIdentity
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
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    ExtensionAdmin,
    Operator,
    Principal,
    Reader,
    require_permission,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.persistence.store import audit as audit_record
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
    resolve_scope,
    scope_predicate,
)
from agent_platform.core_platform.tool_gateway.service import HttpTool, ToolInput
from agent_platform.extension_contracts import CapabilityManifest

router = APIRouter(tags=["platform"])
ingress = APIRouter(tags=["channel-ingress"])

# Evaluation workbooks are spreadsheets of names and prompts, never attachments.
EVALUATION_WORKBOOK_BYTES = 5_000_000
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
logger = logging.getLogger(__name__)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NameInput(Input):
    name: str = Field(min_length=1, max_length=100)


class KnowledgeBaseCreateInput(NameInput):
    chunking: ChunkingPolicy | None = None
    embedding: ProfileRef | None = None
    mode: Literal["keyword", "vector", "hybrid"] = "keyword"
    description: str = Field(default="", max_length=200)
    business: str = Field(default="", max_length=100)
    type: str = Field(default="", max_length=100)


class RevisionInput(Input):
    revision: int = Field(ge=1)


class DraftUpdate(AgentDraft):
    revision: int = Field(ge=1)


class VersionInput(Input):
    version: int = Field(ge=1)


class EnabledInput(Input):
    enabled: bool


class CapabilityConfigInput(Input):
    schema_version: str = Field(default="v1", min_length=1, max_length=100)
    config: dict[str, object] = Field(default_factory=dict)


class CapabilityConfigRollbackInput(Input):
    version: int = Field(ge=1)


class ArchiveInput(RevisionInput):
    archived: bool


class ToolDraftInput(ToolInput):
    revision: int = Field(ge=1)


class ToolSimulation(Input):
    definition: HttpTool
    arguments: dict
    response: dict | list | str | int | float | bool | None = None


class ChunkPreview(Input):
    content: str = Field(min_length=1, max_length=200000)
    policy: ChunkingPolicy = Field(default_factory=ChunkingPolicy)


class ConversationInput(Input):
    external_id: str = Field(min_length=1, max_length=128)
    agent_id: UUID | None = None
    source: Literal["business", "playground"] = "business"
    # Where the conversation was opened. Omitted means "derive it": source
    # playground/debug → console, a service application → application, otherwise
    # api. Workspace clients state `workspace` explicitly because nothing else
    # in the payload distinguishes them from an API caller.
    channel: Literal["console", "workspace", "application", "api"] | None = None


class MessageInput(Input):
    content: str = Field(min_length=1, max_length=8000)


class HandoffInput(Input):
    reason: str = Field(min_length=1, max_length=1000)


class HandoffTransition(Input):
    operation: Literal["claim", "resume", "close"]
    assignee: str | None = Field(default=None, max_length=100)
    revision: int | None = Field(default=None, ge=1)


class ConversationTransition(RevisionInput):
    operation: Literal["close", "reopen"]


class StaffInput(NameInput):
    role: Literal["operator", "viewer"] = "operator"


class DecisionInput(Input):
    approve: bool


class TicketUpdate(Input):
    status: Literal["open", "in_progress", "waiting_customer", "resolved", "closed"]
    note: str = Field(default="", max_length=8000)
    revision: int = Field(ge=1)
    # Phase 3: marking a remark as a commitment records it in the customer's
    # event memory (only meaningful with a non-empty note).
    is_commitment: bool = False
    # Phase 4 (R12): operators may set a response deadline (or clear it with
    # an explicit null); the built-in complaint-risk rule scans this column.
    # Omitted means "leave unchanged".
    due_at: datetime | None = None


class ChannelInput(NameInput):
    application_id: UUID
    application_version: int = Field(ge=1)
    signing_secret_ref: str | None = Field(
        default=None, pattern=r"^AGENT_CHANNEL_SECRET_[A-Z0-9_]+$"
    )
    provider: str = Field(default="generic_webhook", pattern=r"^[a-z][a-z0-9_]{0,39}$")
    config: dict[str, object] = Field(default_factory=dict)
    credentials: dict[str, str] = Field(default_factory=dict)


class ChannelUpdateInput(Input):
    config: dict[str, object] | None = None
    credentials: dict[str, str] | None = None


class ChannelApplicationVersionInput(Input):
    application_version: int = Field(ge=1)


class CodexCatalogueEntryOutput(BaseModel):
    """One non-sensitive catalogue row (issue #162): version, source, verified.

    There is deliberately no path, credential, tenant or host field here — the
    catalogue is an informational hint, never an execution permission.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    source: str
    verified: bool


class ExecutionConfigFlagsOutput(BaseModel):
    """Strict Phase 3 rollout flags (03 §7.4, R-25) plus Codex version metadata.

    The two booleans remain verbatim deployment settings. The two added fields
    are non-sensitive: ``allowed_codex_versions`` is the authoritative runtime
    allowlist (empty means deny-all, exactly as the stage gate reads it) and
    ``codex_version_catalogue`` is a TTL-cached, informational npm/installed
    version snapshot. Model stays frozen and extra-forbid.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    execution_phase3_enabled: bool
    execution_orchestrator_enabled: bool
    allowed_codex_versions: list[str] = Field(default_factory=list)
    codex_version_catalogue: list[CodexCatalogueEntryOutput] = Field(default_factory=list)


class ExecutionPreviewInput(BaseModel):
    """Strict preview request (03 §7.1, FR-5): a draft AgentConfig plus an
    optional already-saved ``agent_id`` (``null`` = unsaved draft).

    ``extra="forbid"`` here and on every nested model is the whole anti-
    forgery contract: ``declared``/``available``/``effective``/
    ``effective_capabilities``/``policy``/``policy_version``/``probe``/
    ``tenant_id``/``actor`` and any host/workspace/policy internals are
    rejected as unknown fields — never ignored-and-continued — so the only
    inputs that can reach the resolver are the ones the server derives from
    the authenticated context and Registry metadata.
    """

    model_config = ConfigDict(extra="forbid")

    agent_id: UUID | None = None
    config: AgentConfig


class ExecutionPreviewFieldSchema(BaseModel):
    """One public config-schema field: name/type/required/safety bounds only."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    type: str
    required: bool
    nullable: bool = False
    minimum: int | None = None
    maximum: int | None = None


class ExecutionPreviewConfigSchema(BaseModel):
    """Registry config-schema metadata projected without schema-internal text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str
    fields: list[ExecutionPreviewFieldSchema]


class ExecutionPreviewOutput(BaseModel):
    """Whitelist response (03 §7.2, R-12/R-21).

    ``capabilities`` items are the reused strict DTO ``EffectiveCapabilityDecision``
    — not a second response model — produced only by
    ``effective_capability_views(resolution.effective)``. No Declared/Available/
    Policy raw values, no snapshots, no probe text, no policy rules, no internal
    ids or paths ever appear here.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    engine: EngineIdentity
    config_schema: ExecutionPreviewConfigSchema
    capabilities: list[EffectiveCapabilityDecision]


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


def groups(request):
    return request.app.state.runtime.groups


def runtime(request):
    return groups(request).runtime


def tool_services(request):
    return groups(request).tools


def business(request):
    return groups(request).business


def application(request):
    return groups(request).application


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


@router.get("/staff")
async def staff(
    request: Request,
    user: Annotated[Principal, Depends(require_permission("credential.read"))],
):
    return await application(request).staff.list(user.tenant)


@router.post("/staff", status_code=201)
async def create_staff(
    body: StaffInput,
    request: Request,
    user: Annotated[Principal, Depends(require_permission("credential.manage"))],
):
    return await application(request).staff.create(user.tenant, user.actor, body.name, body.role)


@router.patch("/staff/{sid}")
async def enable_staff(
    sid: UUID,
    body: EnabledInput,
    request: Request,
    user: Annotated[Principal, Depends(require_permission("credential.manage"))],
):
    return await application(request).staff.enable(user.tenant, user.actor, sid, body.enabled)


@router.post("/conversations/{cid}/transition")
async def conversation_transition(
    cid: UUID, body: ConversationTransition, request: Request, user: Operator
):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.transition(
        user.tenant,
        user.actor,
        cid,
        body.operation,
        body.revision,
        scope=request.state.business_scope,
    )


@router.get("/agents")
async def agents(
    request: Request,
    user: Reader,
    q: str = Query(default="", max_length=100),
    include_archived: bool = False,
):
    return await business(request).agents.list(user.tenant, q, include_archived)


@router.get("/agents/counts")
async def agent_counts(request: Request, user: Reader):
    return await business(request).conversations.counts_by_agent(
        user.tenant, scope=request.state.business_scope
    )


@router.get("/agents/catalog")
async def agent_catalog(
    request: Request,
    user: Reader,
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
    return await business(request).agents.catalog(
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


@router.get("/agents/catalog/filters")
async def agent_catalog_filters(request: Request, user: Reader) -> dict:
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


@router.get("/agents/memory-config-caps")
async def agent_memory_config_caps(request: Request, user: Reader):
    """Platform-side memory capability caps for the agent config form (C-6).

    Returns the platform-level switches and ceilings the form uses to show
    "platform disabled" hints and to warn about numeric truncation. These are
    tenant-agnostic deployment settings; authentication is still required, and
    no tenant-scoped data is exposed.
    """
    s = runtime(request).settings
    return {
        "summary_enabled": s.summary_enabled,
        "memory_inject_enabled": s.memory_inject_enabled,
        "memory_extract_enabled": s.memory_extract_enabled,
        "memory_inject_max_items": s.memory_inject_max_items,
        # The agent-facing ceiling (D2), not the store's second-line clamp
        # memory_search_limit_max: the form warns against the value the
        # effective config actually truncates to.
        "memory_search_limit": s.memory_search_limit,
        "memory_blacklist_auto_handoff": s.memory_blacklist_auto_handoff,
    }


@router.get("/agents/execution-config-flags", response_model=ExecutionConfigFlagsOutput)
async def agent_execution_config_flags(request: Request, user: Reader):
    """Phase 3 rollout switches for the agent config form (03 §7.4, R-25).

    Declares the two deployment booleans so the frontend can gate Phase 3
    editing entries declaratively instead of inferring state from preview
    errors. Reading the raw pair (not a synthesized view) keeps the FR-9
    matrix in the UI and preserves the distinction between a normal rolled-
    back ``off`` and the ``on + orchestrator-off`` misconfiguration.

    Zero side effects by contract: this handler touches nothing but
    ``settings`` — no capability caches, probes, adapters, factories, runs,
    snapshots, warmers or audit writes — and it never answers an
    ``execution_*`` domain error; every state, including all-off, is a 200.
    The values are non-secret, tenant-agnostic deployment configuration
    (same disclosure level as ``summary_enabled`` in memory-config-caps).

    Issue #162 adds two metadata fields only. The allowlist is projected
    verbatim (empty still means deny-all); the catalogue comes from a local,
    TTL-cached snapshot and never triggers a network call on the request path.
    Neither field changes the execution gate — they only let the form render an
    accurate version dropdown instead of a free-text box.
    """
    s = runtime(request).settings
    return ExecutionConfigFlagsOutput(
        execution_phase3_enabled=s.execution_phase3_enabled,
        execution_orchestrator_enabled=s.execution_orchestrator_enabled,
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


# The JSON-visible primitive types a config schema may disclose. Anything the
# mapper does not name stays ``object``: the projection is a whitelist, and an
# unmapped annotation only ever loses detail, never leaks internals (§7.2).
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
async def agent_execution_preview(request: Request, body: ExecutionPreviewInput, user: Reader):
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
    * Phase 3 off answers the stable domain error, so no probe or port is ever
      reached in an off state (§7.3).
    """
    settings = runtime(request).settings
    if not settings.execution_phase3_enabled:
        raise DomainError("execution_phase3_disabled", 409)
    subsystem = getattr(request.app.state.runtime, "execution_subsystem", None)
    if subsystem is None:
        # On-but-unassembled is a deployment defect and must fail closed with
        # the configuration code, never degrade to an unprobed "everything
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
async def list_ai_teams(request: Request, user: Reader) -> list[dict]:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        rows = await teams.list_teams(connection, scope)
    for row in rows:
        row["mine"] = bool(user.user_id and str(row["owner_user_id"]) == user.user_id)
    return rows


@router.get("/ai-teams/options")
async def ai_team_options(request: Request, user: Admin) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        return await teams.team_options(connection, scope)


@router.post("/ai-teams", status_code=201)
async def create_ai_team(body: teams.TeamDraft, request: Request, user: Admin) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.begin() as connection:
        return await teams.save_team(connection, scope, user.actor, body)


@router.get("/ai-teams/{team_id}")
async def get_ai_team(team_id: UUID, request: Request, user: Reader) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        return await teams.team_detail(connection, scope, team_id)


@router.put("/ai-teams/{team_id}")
async def save_ai_team(
    team_id: UUID, body: teams.TeamUpdate, request: Request, user: Admin
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.begin() as connection:
        return await teams.save_team(connection, scope, user.actor, body, team_id)


@router.get("/ai-teams/{team_id}/tasks")
async def list_ai_team_tasks(team_id: UUID, request: Request, user: Reader) -> list[dict]:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    async with business(request).agents.engine.connect() as connection:
        await teams.get_team(connection, scope, team_id)
        return await teams.team_tasks(connection, team_id, user.actor)


@router.post("/ai-teams/{team_id}/tasks", status_code=202)
async def submit_ai_team_task(
    team_id: UUID, body: teams.TeamTaskInput, request: Request, user: Operator
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    identity = runtime_identity(request, user)
    services = business(request)
    async with services.agents.engine.begin() as connection:
        # Match the existing admission lock order before resolving the default member.
        await execute(connection, "SELECT pg_advisory_xact_lock(71432019)")
        team = await teams.get_team(connection, scope, team_id, lock=True)
        existing = await teams.get_task(connection, team_id, body.id, user.actor)
        if existing:
            if existing["content"] != body.content:
                raise DomainError("ai_team_task_conflict", 409)
            return existing
        member = required(
            await one(
                connection,
                """SELECT name, published_version, archived, work_enabled FROM agents
                   WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
                     AND id=:id FOR SHARE""",
                id=team["default_agent_id"],
                **teams.scope_params(scope),
            ),
            "agent_not_found",
        )
        if member["archived"] or not member["work_enabled"] or not member["published_version"]:
            raise DomainError("ai_team_executor_unavailable", 409)
        conversation = await services.conversations.create(
            user.tenant,
            user.actor,
            f"ai-team-{uuid4()}",
            team["default_agent_id"],
            connection=connection,
            scope=scope,
            authorization_owner_id=identity.principal_id if identity else None,
        )
        result = await services.customer.send(
            user.tenant,
            user.actor,
            conversation["id"],
            body.content,
            connection=connection,
            scope=scope,
            run_identity=identity,
        )
        if result.get("rejected"):
            raise DomainError(str(result["rejected"]), 409)
        if not result.get("run"):
            raise DomainError("ai_team_task_not_queued", 409)
        await execute(
            connection,
            """INSERT INTO ai_team_tasks (team_id,id,created_by,content,agent_name,run_id)
               VALUES (:team,:id,:actor,:content,:agent,:run)""",
            team=team_id,
            id=body.id,
            actor=user.actor,
            content=body.content,
            agent=member["name"],
            run=result["run"]["id"],
        )
        return required(
            await teams.get_task(connection, team_id, body.id, user.actor),
            "ai_team_task_not_found",
        )


@router.get("/agents/{aid}")
async def agent_detail(aid: UUID, request: Request, user: Reader):
    return await business(request).agents.get(user.tenant, aid)


@router.get("/agents/{aid}/activity")
async def agent_activity(
    aid: UUID,
    request: Request,
    user: Reader,
    # Query values always arrive as strings and pydantic does not coerce them
    # into `Literal[7, 30]`, so the enum is declared over strings and converted.
    days: Literal["7", "30"] = "7",
    status: Literal["all", "failed"] = "all",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    identity = runtime_identity(request, user)
    agents = business(request).agents
    await agents.get(user.tenant, aid)
    params = {
        **teams.scope_params(scope),
        "agent": str(aid),
        "owner": identity.principal_id if identity else None,
        "bound_workspace": identity.workspace_id if identity else None,
        "days": int(days),
    }
    # The window CTE is shared by both queries so the summary and the list
    # always read the same time range and the same authorization rule.
    activity_cte = """WITH activity AS (
                 SELECT r.id,r.status,r.error_code,r.created_at,c.source,
                   extract(epoch FROM r.finished_at - r.started_at)::float8 AS duration
                 FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
                 WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
                   AND r.config->'agent'->>'id'=:agent
                   AND r.created_at >= now() - :days * interval '1 day'
                   AND ((c.authorization_owner_id IS NULL AND c.source <> 'playground')
                        OR (c.authorization_owner_id=:owner AND c.workspace_id=:bound_workspace))
               )"""
    async with agents.engine.connect() as connection:
        # Summary deliberately ignores `status` and paging: it answers "how did
        # this employee do over the whole window", not "what is on this page".
        summary = await one(
            connection,
            activity_cte
            + """
               SELECT count(*) FILTER (WHERE source <> 'playground') AS total,
                 count(*) FILTER (WHERE source <> 'playground' AND status='completed') AS completed,
                 count(*) FILTER (WHERE source <> 'playground' AND status='failed') AS failed,
                 avg(duration) FILTER (WHERE source <> 'playground') AS avg_duration
               FROM activity""",
            **params,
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
            only_failed=status == "failed",
            limit=page_size,
            offset=(page - 1) * page_size,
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
            only_failed=status == "failed",
        )
    summary = summary or {}
    return {
        "summary": {
            key: summary.get(key, 0 if key != "avg_duration" else None)
            for key in ("total", "completed", "failed", "avg_duration")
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
async def new_agent_profile_options(request: Request, user: Admin) -> dict[str, object]:
    return await business(request).agents.profile_options(user.tenant)


@router.post("/agents/suggest-profile")
async def suggest_agent_profile(
    body: AgentProfileSuggest, request: Request, user: Admin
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
    aid: UUID, body: AgentProfilePatch, request: Request, user: Admin
) -> dict[str, object]:
    return await business(request).agents.update_profile(user.tenant, user.actor, aid, body)


@router.patch("/agents/{aid}/work-status")
async def update_agent_work_status(
    aid: UUID, body: EnabledInput, request: Request, user: Admin
) -> dict[str, bool]:
    return await business(request).agents.set_work_enabled(
        user.tenant, user.actor, aid, body.enabled
    )


@router.get("/agents/{aid}/conversations/counts")
async def agent_conversation_counts(aid: UUID, request: Request, user: Reader):
    return await business(request).conversations.agent_counts(
        user.tenant, str(aid), scope=request.state.business_scope
    )


@router.get("/agents/{aid}/conversations")
async def agent_conversations(
    aid: UUID,
    request: Request,
    user: Reader,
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
async def delete_agent(aid: UUID, request: Request, user: Admin, revision: int = Query(ge=1)):
    return await business(request).agents.delete(user.tenant, user.actor, aid, revision)


@router.patch("/agents/{aid}/archive")
async def archive_agent(aid: UUID, body: ArchiveInput, request: Request, user: Admin):
    return await business(request).agents.archive(
        user.tenant, user.actor, aid, body.archived, body.revision
    )


@router.get("/agents/{aid}/diff")
async def agent_diff(aid: UUID, request: Request, user: Reader, version: int = Query(ge=1)):
    return await business(request).agents.diff(user.tenant, aid, version)


@router.post("/agents", status_code=201)
async def create_agent(body: AgentDraft, request: Request, user: Admin):
    return await business(request).agents.create(user.tenant, user.actor, body)


@router.put("/agents/{aid}")
async def update_agent(aid: UUID, body: DraftUpdate, request: Request, user: Admin):
    return await business(request).agents.update(user.tenant, user.actor, aid, body, body.revision)


@router.get("/agents/{aid}/versions")
async def versions(aid: UUID, request: Request, user: Reader):
    return await business(request).agents.versions(user.tenant, aid)


@router.post("/agents/{aid}/publish")
async def publish(aid: UUID, body: RevisionInput, request: Request, user: Admin):
    return await business(request).agents.publish(user.tenant, user.actor, aid, body.revision)


@router.post("/agents/{aid}/rollback")
async def rollback(aid: UUID, body: VersionInput, request: Request, user: Admin):
    return await business(request).agents.rollback(user.tenant, user.actor, aid, body.version)


@router.get("/tools")
async def tools(request: Request, user: Reader):
    return await tool_services(request).tools.list(user.tenant)


@router.post("/tools", status_code=201)
async def create_tool(body: ToolInput, request: Request, user: Admin):
    return await tool_services(request).tools.create(user.tenant, user.actor, body)


@router.patch("/tools/{tid}")
async def enable_tool(tid: UUID, body: EnabledInput, request: Request, user: Admin):
    return await tool_services(request).tools.toggle(user.tenant, user.actor, tid, body.enabled)


@router.put("/tools/{tid}")
async def update_tool(tid: UUID, body: ToolDraftInput, request: Request, user: Admin):
    spec = ToolInput.model_validate(body.model_dump(exclude={"revision"}))
    return await tool_services(request).tools.update(
        user.tenant, user.actor, tid, spec, body.revision
    )


@router.get("/tools/{tid}/versions")
async def tool_versions(tid: UUID, request: Request, user: Reader):
    return await tool_services(request).tools.versions(user.tenant, tid)


@router.post("/tools/{tid}/publish")
async def publish_tool(tid: UUID, body: RevisionInput, request: Request, user: Admin):
    return await tool_services(request).tools.publish(user.tenant, user.actor, tid, body.revision)


@router.post("/tool-simulations")
async def simulate_tool(body: ToolSimulation, user: Admin):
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
async def tool_calls(request: Request, user: Reader, before: UUID | None = None):
    async with runtime(request).engine.connect() as c:
        return await many(
            c,
            "SELECT * FROM tool_calls WHERE tenant_id=:t AND (CAST(:before AS uuid) IS NULL OR (created_at,id) < (SELECT created_at,id FROM tool_calls WHERE id=:before AND tenant_id=:t)) ORDER BY created_at DESC,id DESC LIMIT 100",
            t=user.tenant,
            before=before,
        )


@router.get("/knowledge-bases")
async def bases(request: Request, user: Reader):
    return await business(request).knowledge.bases(user.tenant)


@router.post("/knowledge-bases", status_code=201)
async def create_base(body: KnowledgeBaseCreateInput, request: Request, user: Admin):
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
async def documents(kid: UUID, request: Request, user: Reader):
    return await business(request).knowledge.documents(user.tenant, kid)


@router.post("/knowledge/chunk-preview")
async def chunk_preview(body: ChunkPreview, user: Admin):
    return {"chunks": chunk_document(body.content, body.policy), "policy": body.policy.model_dump()}


@router.post("/knowledge-bases/{kid}/uploads", status_code=202)
async def knowledge_upload(
    kid: UUID, request: Request, user: Admin, filename: str = Query(min_length=1, max_length=255)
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
async def knowledge_jobs(kid: UUID, request: Request, user: Reader):
    return await business(request).ingestion.list(user.tenant, kid)


@router.post("/knowledge-jobs/{jid}/cancel")
async def cancel_knowledge(jid: UUID, request: Request, user: Admin):
    return await business(request).ingestion.cancel(user.tenant, user.actor, jid)


@router.post("/knowledge-jobs/{jid}/retry")
async def retry_knowledge(jid: UUID, request: Request, user: Admin):
    return await business(request).ingestion.retry(user.tenant, user.actor, jid)


@router.get("/knowledge-jobs/{jid}/pages")
async def knowledge_pages(jid: UUID, request: Request, user: Reader):
    return await business(request).ingestion.pages(user.tenant, jid)


@router.post("/knowledge-bases/{kid}/vector-index")
async def build_vector_index(kid: UUID, body: ProfileRef, request: Request, user: Admin):
    groups = business(request)
    async with groups.knowledge_workspace.engine.connect() as connection:
        base = await groups.knowledge_workspace.base(connection, user.tenant, kid)
    if base["settings"].get("embedding") != body.model_dump(mode="json"):
        raise DomainError("knowledge_embedding_locked", 409)
    return await groups.vector_index.build(user.tenant, user.actor, kid, body)


@router.get("/knowledge-bases/{kid}/vector-search")
async def vector_search(
    kid: UUID, request: Request, user: Reader, q: str = Query(min_length=1, max_length=500)
):
    return await business(request).vector_index.search(user.tenant, kid, q)


@router.post("/knowledge-bases/{kid}/documents", status_code=201)
async def create_document(kid: UUID, body: DocumentInput, request: Request, user: Admin):
    return await business(request).knowledge.save_document(user.tenant, user.actor, kid, body)


@router.put("/knowledge-bases/{kid}/documents/{did}")
async def update_document(
    kid: UUID,
    did: UUID,
    body: DocumentInput,
    request: Request,
    user: Admin,
    version: Annotated[int, Query(ge=1)],
):
    return await business(request).knowledge.save_document(
        user.tenant, user.actor, kid, body, did, version
    )


@router.patch("/documents/{did}")
async def enable_document(did: UUID, body: EnabledInput, request: Request, user: Admin):
    return await business(request).knowledge.toggle(user.tenant, user.actor, did, body.enabled)


@router.get("/knowledge/search")
async def search(
    request: Request,
    user: Reader,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    kb: UUID | None = None,
):
    return await business(request).knowledge.search(user.tenant, q, [kb] if kb else None)


@router.get("/conversations")
async def conversations(
    request: Request,
    user: Reader,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    agent_id: UUID | None = None,
    status: Literal["all", "bot", "waiting", "human", "closed"] = "all",
):
    return await business(request).conversations.list_paginated(
        user.tenant,
        page,
        page_size,
        agent_id=str(agent_id) if agent_id else None,
        status=status,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.post("/conversations", status_code=201)
async def create_conversation(body: ConversationInput, request: Request, user: Operator):
    identity = runtime_identity(request, user)
    return await business(request).conversations.create(
        user.tenant,
        user.actor,
        body.external_id,
        body.agent_id,
        source=body.source,
        channel=body.channel,
        scope=request.state.business_scope,
        authorization_owner_id=identity.principal_id if identity else None,
    )


@router.get("/conversations/{cid}")
async def conversation(
    cid: UUID, request: Request, user: Reader, after: Annotated[int, Query(ge=0)] = 0
):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.detail(
        user.tenant,
        cid,
        after,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/conversations/{cid}/runs")
async def conversation_runs(
    cid: UUID,
    request: Request,
    user: Reader,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """Runs only — expanded rows do not need the whole conversation payload."""
    await verify_conversation_access(request, user, cid)
    return {
        "items": await business(request).conversations.runs(
            user.tenant,
            cid,
            scope=request.state.business_scope,
            run_identity=runtime_identity(request, user),
            limit=limit,
        )
    }


@router.get("/conversations/{cid}/history")
async def conversation_history(
    cid: UUID,
    request: Request,
    user: Reader,
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.history(
        user.tenant,
        cid,
        before,
        limit,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/conversations/{cid}/routing-decisions")
async def routing_decisions(
    cid: UUID,
    request: Request,
    user: Reader,
    before: Annotated[str | None, Query(min_length=1)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    await verify_conversation_access(request, user, cid)
    return await business(request).customer.list_routing_decisions(
        user.tenant,
        cid,
        before=before,
        limit=limit,
        scope=request.state.business_scope,
    )


def _routing_summary_window(
    since: datetime | None, until: datetime | None
) -> tuple[datetime, datetime]:
    if until is None:
        end = datetime.now(UTC)
    elif until.tzinfo is None:
        end = until.replace(tzinfo=UTC)
    else:
        end = until.astimezone(UTC)
    if since is None:
        start = end - timedelta(days=7)
    elif since.tzinfo is None:
        start = since.replace(tzinfo=UTC)
    else:
        start = since.astimezone(UTC)
    if start >= end or end - start > timedelta(days=31):
        raise DomainError("invalid_time_range", 422)
    return start, end


@router.get("/routing-decisions/summary")
async def routing_summary(
    request: Request,
    user: Reader,
    since: datetime | None = None,
    until: datetime | None = None,
):
    start, end = _routing_summary_window(since, until)
    return await business(request).customer.routing_summary(
        user.tenant,
        since=start,
        until=end,
        scope=request.state.business_scope,
    )


@router.post("/conversations/{cid}/messages", status_code=202)
async def message(cid: UUID, body: MessageInput, request: Request, user: Operator):
    await verify_conversation_access(request, user, cid)
    result = await business(request).customer.send(
        user.tenant,
        user.actor,
        cid,
        body.content,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )
    if isinstance(result, dict):
        rejected = result.get("rejected")
        if rejected:
            raise DomainError(str(rejected), 409)
    return result


@router.post("/conversations/{cid}/human-replies")
async def human_reply(cid: UUID, body: MessageInput, request: Request, user: Operator):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.human_reply(
        user.tenant,
        user.actor,
        cid,
        body.content,
        administrator=user.role == "admin",
        scope=request.state.business_scope,
    )


@router.post("/conversations/{cid}/handoffs")
async def request_handoff(cid: UUID, body: HandoffInput, request: Request, user: Operator):
    await verify_conversation_access(request, user, cid)
    return await business(request).handoffs.request(
        user.tenant,
        user.actor,
        cid,
        body.reason,
        scope=request.state.business_scope,
    )


@router.get("/handoffs")
async def handoffs(request: Request, user: Reader):
    return await business(request).handoffs.list(
        user.tenant,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/handoffs/{hid}/context")
async def handoff_context(hid: UUID, request: Request, user: Reader):
    await verify_handoff_access(request, user, hid)
    return await business(request).handoffs.context(
        user.tenant,
        hid,
        scope=request.state.business_scope,
    )


@router.post("/handoffs/{hid}/transition")
async def transition(hid: UUID, body: HandoffTransition, request: Request, user: Operator):
    await verify_handoff_access(request, user, hid)
    return await business(request).handoffs.transition(
        user.tenant,
        user.actor,
        hid,
        body.operation,
        body.assignee,
        body.revision,
        administrator=user.role == "admin",
        scope=request.state.business_scope,
    )


@router.post("/actions/{aid}/decision")
async def decision(aid: UUID, body: DecisionInput, request: Request, user: Operator):
    return await business(request).confirmation.decide(
        user.tenant,
        user.actor,
        aid,
        body.approve,
        scope=request.state.business_scope,
    )


@router.get("/tickets")
async def tickets(request: Request, user: Reader):
    return await business(request).customer.tickets(user.tenant, scope=request.state.business_scope)


@router.patch("/tickets/{tid}")
async def ticket(tid: UUID, body: TicketUpdate, request: Request, user: Operator):
    # due_at only travels when the field was sent explicitly (set or clear);
    # an omitted field keeps the stored deadline.
    due_at = body.due_at if "due_at" in body.model_fields_set else UNSET
    return await business(request).customer.update_ticket(
        user.tenant,
        user.actor,
        tid,
        body.status,
        body.note,
        body.revision,
        body.is_commitment,
        due_at=due_at,
        scope=request.state.business_scope,
    )


@router.get("/channels")
async def channels(request: Request, user: Reader):
    return await business(request).channels.list(user.tenant)


@router.get("/channels/providers")
async def channel_providers(request: Request, user: Reader):
    return business(request).channels.providers()


@router.post("/channels", status_code=201)
async def channel(body: ChannelInput, request: Request, user: Admin):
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
    user: Admin,
):
    return await business(request).channels.switch_application_version(
        user.tenant,
        user.actor,
        cid,
        body.application_version,
    )


@router.post("/channels/{cid}/config")
async def configure_channel(cid: UUID, body: ChannelUpdateInput, request: Request, user: Admin):
    return await business(request).channels.update(
        user.tenant,
        user.actor,
        cid,
        config=body.config,
        credentials=body.credentials,
    )


@router.patch("/channels/{cid}")
async def toggle_channel(cid: UUID, body: EnabledInput, request: Request, user: Admin):
    return await business(request).channels.toggle(user.tenant, user.actor, cid, body.enabled)


@router.delete("/channels/{cid}", status_code=204)
async def delete_channel(cid: UUID, request: Request, user: Admin):
    await business(request).channels.delete(user.tenant, user.actor, cid)


@router.post("/channels/{cid}/rotate-token")
async def rotate_channel(cid: UUID, request: Request, user: Admin):
    return await business(request).channels.rotate(user.tenant, user.actor, cid)


@router.get("/channels/{cid}/deliveries")
async def channel_deliveries(
    cid: UUID,
    request: Request,
    user: Reader,
    page: int = Query(default=1, ge=1),
):
    return await business(request).channels.deliveries(user.tenant, cid, page)


@router.post("/channels/{cid}/deliveries/{did}/retry")
async def retry_channel_delivery(cid: UUID, did: UUID, request: Request, user: Admin):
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


@router.get("/observability/summary")
async def summary(request: Request, user: Reader):
    return await application(request).observability.summary(
        user.tenant, scope=request.state.business_scope
    )


@router.get("/observability/gateways")
async def gateway_metrics(request: Request, user: Reader):
    return await application(request).observability.gateways(user.tenant)


@router.get("/observability/memory")
async def memory_metrics(
    request: Request,
    user: Reader,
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
    user: Reader,
    window_hours: Annotated[int, Query(ge=1, le=168)] = 24,
):
    # Phase 7 Task 3: recent memory.alert.* firings (Task 2 audit rows),
    # newest first, capped server-side at the latest 200 rows.
    return await application(request).observability.memory_alerts(user.tenant, window_hours)


@router.get("/observability/runs/{rid}/trace")
async def unified_trace(rid: UUID, request: Request, user: Reader):
    repository = request.app.state.runtime.repository
    run = await repository.get(rid, user.tenant, request.state.business_scope)
    if run is None:
        raise DomainError("not_found", 404)
    if run.get("authorization_owner_id") is not None:
        await verify_runtime_owner(request, user.tenant, run)
    return await application(request).observability.trace(
        user.tenant, rid, scope=request.state.business_scope
    )


@router.get("/observability/runs")
async def runs(
    request: Request,
    user: Reader,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
):
    return await application(request).observability.runs(
        user.tenant,
        page,
        page_size,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/audit")
async def audit(
    request: Request,
    user: Admin,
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
async def cases(aid: UUID, request: Request, user: Reader):
    return await application(request).evaluation.cases(user.tenant, aid)


@router.post("/agents/{aid}/evaluation-cases", status_code=201)
async def create_case(aid: UUID, body: EvaluationCase, request: Request, user: Admin):
    return await application(request).evaluation.create(user.tenant, user.actor, aid, body)


@router.get("/agents/{aid}/evaluation-cases/template")
async def evaluation_case_template(aid: UUID, request: Request, user: Reader):
    content, filename = await application(request).evaluation.template(user.tenant, aid)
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
    aid: UUID, request: Request, user: Admin, filename: str = Query("", max_length=255)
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
async def update_case(aid: UUID, cid: UUID, body: EvaluationCase, request: Request, user: Admin):
    return await application(request).evaluation.update(user.tenant, user.actor, aid, cid, body)


@router.delete("/agents/{aid}/evaluation-cases/{cid}")
async def delete_case(aid: UUID, cid: UUID, request: Request, user: Admin):
    return await application(request).evaluation.delete(user.tenant, user.actor, aid, cid)


@router.post("/agents/{aid}/evaluation-cases/{cid}/run")
async def run_case(
    aid: UUID,
    cid: UUID,
    request: Request,
    user: Admin,
    body: ScoringOptions | None = None,
):
    return await application(request).evaluation.run_case(user.tenant, user.actor, aid, cid, body)


@router.get("/agents/{aid}/evaluation-reports")
async def reports(
    aid: UUID,
    request: Request,
    user: Reader,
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
    user: Reader,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.trend(user.tenant, aid, limit)


@router.post("/agents/{aid}/evaluate")
async def evaluate(aid: UUID, request: Request, user: Admin, body: ScoringOptions | None = None):
    return await application(request).evaluation.run(user.tenant, user.actor, aid, body)


@router.get("/evaluation/overview")
async def evaluation_overview(
    request: Request,
    user: Reader,
    report_limit: Annotated[int, Query(ge=1, le=1000)] = 500,
):
    """Cross-agent quality board; replaces the per-agent picker that duplicated
    the agent-scoped evaluation tab."""
    return await application(request).evaluation.overview(user.tenant, report_limit)


@router.get("/evaluation/reviews")
async def evaluation_reviews(
    request: Request,
    user: Reader,
    status: Literal["needs_review", "error", "failed", "passed", "all"] = "needs_review",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.reviews(user.tenant, status, page, page_size)


@router.get("/evaluation/regressions")
async def evaluation_regressions(
    request: Request,
    user: Reader,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.regressions(user.tenant, page, page_size)


@router.get("/policy")
async def effective_policy(request: Request, user: Reader):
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


# ---------------------------------------------------------------------------
# Phase 6-2 · Execution Governance Observability (T-1 ~ T-8, R-1 ~ R-3)
# ---------------------------------------------------------------------------
# Every endpoint in this section is Admin-only and read-only. All rows come
# from native SQL over the existing governance tables; no execution state is
# mutated, no publish side effect is triggered, no Prometheus/metrics surface
# is introduced, and no raw parser sample or Secret is ever selected.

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
    user: Admin,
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
    user: Admin,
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
    user: Admin,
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
    user: Admin,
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
    user: Admin,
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
    user: Admin,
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
    user: Admin,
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
