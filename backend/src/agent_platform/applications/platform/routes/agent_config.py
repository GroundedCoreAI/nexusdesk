import io
from typing import Annotated, Literal, get_args, get_origin
from urllib.parse import quote
from uuid import UUID, uuid4

import annotated_types
from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent_platform.applications.platform.authorization import (
    runtime_identity,
)
from agent_platform.applications.platform.routes.common import (
    EnabledInput,
    Input,
    RevisionInput,
    application,
    business,
    runtime,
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
from agent_platform.business_capabilities.evaluation.scoring import ScoringOptions
from agent_platform.business_capabilities.evaluation.service import EvaluationCase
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
from agent_platform.core_platform.platform_services.codex_version_catalogue import (
    get_catalogue,
)
from agent_platform.core_platform.platform_services.identity.access import (
    Admin,
    Operator,
    Reader,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    persisted_scope,
)

router = APIRouter(tags=["platform"])

EVALUATION_WORKBOOK_BYTES = 5_000_000

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class DraftUpdate(AgentDraft):
    revision: int = Field(ge=1)


class VersionInput(Input):
    version: int = Field(ge=1)


class ArchiveInput(RevisionInput):
    archived: bool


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
