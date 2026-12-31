"""HTTP routes for the application-v2 service-application runtime."""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from agent_platform.business_capabilities.customer_service.service_apps.models import (
    ServiceExperienceConfig,
)
from agent_platform.core_platform.platform_services.i18n import request_locale
from agent_platform.core_platform.platform_services.identity.access import (
    Principal,
    require_permission,
)
from agent_platform.core_platform.platform_services.identity.guards import (
    ApplicationExperienceRead,
    ApplicationManage,
    ApplicationPublish,
    ApplicationRead,
    ApplicationRun,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope
from agent_platform.extension_contracts import BusinessScope

from . import simulation
from .tab_authorization import PublishedExperienceAuthorization

router = APIRouter(prefix="/service-apps", tags=["service-apps"])


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ApplicationCreateInput(Input):
    key: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$", max_length=64)
    config: dict[str, Any] = Field(default_factory=dict)
    name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    agent_id: UUID | None = None
    agent_version: int | None = Field(default=None, ge=1)
    rules: dict[str, Any] | None = None
    channels: list[dict[str, Any]] | None = None


class ApplicationUpdateInput(Input):
    config: dict[str, Any] = Field(default_factory=dict)
    name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    agent_id: UUID | None = None
    agent_version: int | None = Field(default=None, ge=1)
    rules: dict[str, Any] | None = None
    channels: list[dict[str, Any]] | None = None
    revision: int = Field(ge=1)


class StatusInput(Input):
    status: Literal["draft", "review", "offline"]
    revision: int = Field(ge=1)


class RevisionInput(Input):
    revision: int = Field(ge=1)


class ExperienceUpdateInput(Input):
    experience: ServiceExperienceConfig
    revision: int = Field(ge=1)


class RollbackInput(Input):
    version: int = Field(ge=1)
    revision: int = Field(ge=1)


class CopyInput(Input):
    key: str | None = Field(
        default=None,
        pattern=r"^[a-z][a-z0-9_-]{0,63}$",
        max_length=64,
    )
    target_key: str | None = Field(
        default=None,
        pattern=r"^[a-z][a-z0-9_-]{0,63}$",
        max_length=64,
    )
    name: str | None = Field(default=None, max_length=100)


class SkillInput(Input):
    key: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$", max_length=64)
    name: str = Field(min_length=1, max_length=100)
    type: Literal["knowledge", "query", "action", "handoff"]
    description: str = Field(default="", max_length=1000)
    enabled: bool = True
    connection_key: str | None = Field(
        default=None,
        pattern=r"^[a-z][a-z0-9_-]{0,63}$",
        max_length=64,
    )
    connection_id: UUID | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    argument_mapping: dict[str, Any] = Field(default_factory=dict)
    result_mapping: dict[str, Any] = Field(default_factory=dict)
    result_schema: dict[str, Any] = Field(default_factory=dict)
    safety: dict[str, Any] = Field(default_factory=dict)
    write_operation: bool | None = None
    # Empty means "search whatever the bound Agent searches". Only knowledge
    # skills may set it; the model validator rejects it on any other type.
    knowledge_base_ids: list[UUID] = Field(default_factory=list, max_length=20)
    config: dict[str, Any] = Field(default_factory=dict)


class SkillUpdateInput(SkillInput):
    revision: int = Field(ge=1)


class SkillPatchInput(Input):
    enabled: bool
    revision: int = Field(ge=1)


class SkillTestInput(Input):
    application_version: int | None = Field(default=None, ge=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ApplicationPreviewInput(Input):
    message: str = Field(min_length=1, max_length=2000)
    skill_key: str | None = Field(default=None, max_length=64)
    version: int | None = Field(default=None, ge=1)
    allow_write: bool = False
    # Stable client-side debug-session id. Turns sent with the same key land on
    # the same persisted preview conversation; omit for a one-off session.
    session_key: str | None = Field(default=None, max_length=128)


class ConnectionInput(Input):
    key: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$", max_length=64)
    name: str = Field(min_length=1, max_length=100)
    executor_kind: Literal["http", "internal", "human_queue"] = "http"
    endpoint: str | None = Field(default=None, max_length=2048)
    method: Literal["GET", "POST"] = "POST"
    public_headers: dict[str, str] = Field(default_factory=dict)
    auth_kind: Literal["none", "bearer", "api_key", "custom"] = "none"
    timeout_seconds: int = Field(default=10, ge=1, le=60)
    max_response_bytes: int = Field(default=16000, ge=128, le=100000)
    config: dict[str, Any] = Field(default_factory=dict)


class ConnectionUpdateInput(Input):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    executor_kind: Literal["http", "internal", "human_queue"] | None = None
    endpoint: str | None = Field(default=None, max_length=2048)
    method: Literal["GET", "POST"] | None = None
    public_headers: dict[str, str] | None = None
    auth_kind: Literal["none", "bearer", "api_key", "custom"] | None = None
    timeout_seconds: int | None = Field(default=None, ge=1, le=60)
    max_response_bytes: int | None = Field(default=None, ge=128, le=100000)
    config: dict[str, Any] | None = None
    revision: int = Field(ge=1)


class CredentialsInput(Input):
    credentials: dict[str, Any] = Field(default_factory=dict, min_length=1)


class SessionOpenInput(Input):
    external_conversation_id: str | None = Field(default=None, max_length=128)
    external_user_id: str | None = Field(default=None, max_length=128)
    user_name: str | None = Field(default=None, max_length=100)


class SessionMessageInput(Input):
    content: str = Field(min_length=1, max_length=4000)
    idempotency_key: str | None = Field(default=None, max_length=128)
    external_user_id: str | None = Field(default=None, max_length=128)
    user_name: str | None = Field(default=None, max_length=100)


def _applications(request: Request):
    return request.app.state.runtime.groups.business.service_apps


def _experience_auth(
    request: Request, user: Principal
) -> tuple[PublishedExperienceAuthorization, BusinessScope]:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    return PublishedExperienceAuthorization(
        request.app.state.runtime.repository.engine, request.app.state.settings
    ), scope


async def _legacy_experience_editor(request: Request, user: Principal, key: str) -> None:
    auth, scope = _experience_auth(request, user)
    if not user.can("application.manage") and await auth.is_governed(scope, key):
        raise DomainError("RESOURCE_UNAVAILABLE", 404)


@router.get("")
async def list_applications(
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    status: Literal["all", "draft", "review", "published", "offline"] = "all",
    origin: Literal["all", "user", "example"] = "all",
    q: str = Query(default="", max_length=200),
    archived: bool = Query(default=False),
):
    result = await _applications(request).list(
        user.tenant,
        page=page,
        page_size=page_size,
        status=status,
        origin=origin,
        q=q,
        scope=request.state.business_scope,
        archived=archived,
    )
    auth, scope = _experience_auth(request, user)
    if not user.can("application.manage"):
        protected_ids = await auth.governed_ids(
            scope, [str(item["id"]) for item in result["items"]]
        )
        for item in result["items"]:
            if str(item["id"]) in protected_ids:
                item["config"].pop("experience", None)
    return result


@router.get("/overview")
async def application_overview(
    request: Request,
    user: ApplicationRead,
    origin: Literal["all", "user", "example"] = "all",
):
    return await _applications(request).overview(
        user.tenant,
        origin=origin,
        scope=request.state.business_scope,
    )


@router.post("", status_code=201)
async def create_application(
    body: ApplicationCreateInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).create(
        user.tenant,
        user.actor,
        body.key,
        body,
        locale=request_locale(request),
        scope=request.state.business_scope,
    )


@router.get("/{key}")
async def get_application(key: str, request: Request, user: ApplicationRead, response: Response):
    result = await _applications(request).get(
        user.tenant,
        key,
        scope=request.state.business_scope,
    )
    auth, scope = _experience_auth(request, user)
    if not user.can("application.manage") and await auth.is_governed(scope, key):
        response.headers["Cache-Control"] = "no-store"
        result["config"].pop("experience", None)
        result["experience_access"] = {"release_id": None}
        try:
            release = await auth.authorize(user, scope, key, None)
        except DomainError as exc:
            if exc.code != "RESOURCE_UNAVAILABLE":
                raise
        else:
            result["experience_access"]["release_id"] = release["release_id"]
    return result


@router.get("/{key}/readiness")
async def application_readiness(key: str, request: Request, user: ApplicationRead):
    return await _applications(request).readiness(
        user.tenant,
        key,
        scope=request.state.business_scope,
    )


@router.get("/{key}/experience")
async def get_application_experience(
    key: str,
    request: Request,
    user: ApplicationExperienceRead,
    response: Response,
    version: int | None = Query(default=None, ge=1),
    release_id: UUID | None = None,
):
    if release_id is not None:
        if version is not None:
            raise DomainError("RESOURCE_UNAVAILABLE", 404)
        auth, scope = _experience_auth(request, user)
        response.headers["Cache-Control"] = "no-store"
        return await auth.published_experience(user, scope, key, release_id)
    if not user.can("application.read"):
        raise DomainError("RESOURCE_UNAVAILABLE", 404)
    await _legacy_experience_editor(request, user, key)
    return await _applications(request).get_experience(
        user.tenant,
        key,
        version=version,
        scope=request.state.business_scope,
    )


@router.put("/{key}/experience")
async def update_application_experience(
    key: str,
    body: ExperienceUpdateInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).update_experience(
        user.tenant,
        user.actor,
        key,
        body,
        scope=request.state.business_scope,
    )


@router.put("/{key}")
async def update_application(
    key: str,
    body: ApplicationUpdateInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).update(
        user.tenant,
        user.actor,
        key,
        body,
        scope=request.state.business_scope,
    )


@router.post("/{key}/copy", status_code=201)
async def copy_application(
    key: str,
    body: CopyInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).copy(
        user.tenant,
        user.actor,
        key,
        target_key=body.key or body.target_key,
        locale=request_locale(request),
        name=body.name,
        scope=request.state.business_scope,
    )


@router.post("/{key}/status")
async def set_application_status(
    key: str,
    body: StatusInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).set_status(
        user.tenant,
        user.actor,
        key,
        body.status,
        body.revision,
        scope=request.state.business_scope,
    )


@router.post("/{key}/publish")
async def publish_application(
    key: str,
    body: RevisionInput,
    request: Request,
    user: ApplicationPublish,
):
    return await _applications(request).publish(
        user.tenant,
        user.actor,
        key,
        body.revision,
        scope=request.state.business_scope,
    )


@router.post("/{key}/archive")
async def archive_application(
    key: str,
    body: RevisionInput,
    request: Request,
    user: ApplicationPublish,
):
    return await _applications(request).archive(
        user.tenant,
        user.actor,
        key,
        body.revision,
        scope=request.state.business_scope,
    )


@router.post("/{key}/restore")
async def restore_application(
    key: str,
    request: Request,
    user: ApplicationPublish,
    body: RevisionInput | None = None,
):
    return await _applications(request).restore(
        user.tenant,
        user.actor,
        key,
        revision=body.revision if body else None,
        scope=request.state.business_scope,
    )


@router.delete("/{key}")
async def purge_application(key: str, request: Request, user: ApplicationPublish):
    """Permanently delete an archived application. Not reversible."""

    return await _applications(request).purge(
        user.tenant,
        user.actor,
        key,
        scope=request.state.business_scope,
    )


@router.get("/{key}/versions")
async def application_versions(
    key: str,
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
):
    result = await _applications(request).versions(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        scope=request.state.business_scope,
    )
    auth, scope = _experience_auth(request, user)
    if not user.can("application.manage") and await auth.is_governed(scope, key):
        for version in result["items"]:
            version["config"].pop("experience", None)
    return result


@router.get("/{key}/delivery")
async def application_delivery(
    key: str,
    request: Request,
    user: ApplicationRead,
    version_page: int = 1,
    version_page_size: int = 5,
):
    """Outbound exits of one application: open-platform bindings and channels.

    Publishing only mints an internal version, so the release tab needs this
    snapshot to show what is actually exposed to end users and which version
    each exit is running.
    """
    return await _applications(request).delivery(
        user.tenant,
        key,
        scope=request.state.business_scope,
        version_page=max(1, version_page),
        version_page_size=min(max(1, version_page_size), 20),
    )


@router.post("/{key}/rollback")
async def rollback_application(
    key: str,
    body: RollbackInput,
    request: Request,
    user: ApplicationPublish,
):
    return await _applications(request).rollback(
        user.tenant,
        user.actor,
        key,
        body.version,
        body.revision,
        scope=request.state.business_scope,
    )


@router.get("/{key}/traces")
async def application_traces(
    key: str,
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=200),
    limit: int | None = Query(default=None, ge=1, le=200),
):
    return await _applications(request).traces(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        limit=limit,
        scope=request.state.business_scope,
    )


@router.get("/{key}/conversations")
async def application_conversations(
    key: str,
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    q: str = Query(default="", max_length=200),
    channel_id: Annotated[UUID | None, Query()] = None,
    status: Literal[
        "all",
        "completed",
        "failed",
        "queued",
        "running",
        "cancelled",
        "bot",
        "waiting",
        "human",
        "closed",
    ] = "all",
):
    return await _applications(request).list_conversations(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        q=q,
        channel_id=channel_id,
        status=status,
        scope=request.state.business_scope,
    )


@router.get("/{key}/conversations/{conversation_id}")
async def application_conversation(
    key: str,
    conversation_id: UUID,
    request: Request,
    user: ApplicationRead,
):
    return await _applications(request).get_conversation(
        user.tenant,
        key,
        conversation_id,
        scope=request.state.business_scope,
    )


@router.get("/{key}/conversations/{conversation_id}/turns/{turn_id}/diagnostics")
async def application_conversation_turn_diagnostics(
    key: str,
    conversation_id: UUID,
    turn_id: UUID,
    request: Request,
    user: ApplicationRun,
):
    """Run trace for one customer turn, rebuilt from the runtime event log."""

    return await _applications(request).conversation_turn_diagnostics(
        user.tenant,
        key,
        conversation_id,
        turn_id,
        scope=request.state.business_scope,
    )


@router.post("/{key}/sessions", status_code=201)
async def open_application_session(
    key: str,
    body: SessionOpenInput,
    request: Request,
    user: ApplicationRun,
):
    """Open a customer session pinned to the application's published release."""

    return await _applications(request).open_session(
        user.tenant,
        key,
        actor=user.actor,
        scope=request.state.business_scope,
        **body.model_dump(),
    )


@router.post("/{key}/sessions/{conversation_id}/messages", status_code=202)
async def send_application_session_message(
    key: str,
    conversation_id: UUID,
    body: SessionMessageInput,
    request: Request,
    user: ApplicationRun,
):
    """Run one customer turn inside an application session."""

    return await _applications(request).send_session_message(
        user.tenant,
        key,
        conversation_id,
        body.content,
        actor=user.actor,
        scope=request.state.business_scope,
        idempotency_key=body.idempotency_key,
        external_user_id=body.external_user_id,
        user_name=body.user_name,
    )


@router.get("/{key}/skills")
async def list_skills(
    key: str,
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    q: str = Query(default="", max_length=200),
):
    return await _applications(request).list_skills(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        q=q,
        scope=request.state.business_scope,
    )


@router.post("/{key}/skills", status_code=201)
async def create_skill(
    key: str,
    body: SkillInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).create_skill(
        user.tenant,
        user.actor,
        key,
        body,
        scope=request.state.business_scope,
    )


@router.put("/{key}/skills/{skill_key}")
async def update_skill(
    key: str,
    skill_key: str,
    body: SkillUpdateInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).update_skill(
        user.tenant,
        user.actor,
        key,
        skill_key,
        body,
        scope=request.state.business_scope,
    )


@router.patch("/{key}/skills/{skill_key}")
async def patch_skill(
    key: str,
    skill_key: str,
    body: SkillPatchInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).update_skill(
        user.tenant,
        user.actor,
        key,
        skill_key,
        body,
        enabled_only=True,
        scope=request.state.business_scope,
    )


@router.delete("/{key}/skills/{skill_key}")
async def delete_skill(
    key: str,
    skill_key: str,
    request: Request,
    user: ApplicationManage,
    revision: int = Query(ge=1),
):
    return await _applications(request).delete_skill(
        user.tenant,
        user.actor,
        key,
        skill_key,
        revision=revision,
        scope=request.state.business_scope,
    )


@router.post("/{key}/skills/{skill_key}/test")
async def test_skill(
    key: str,
    skill_key: str,
    request: Request,
    user: ApplicationManage,
    body: SkillTestInput | None = None,
):
    return await _applications(request).test_skill(
        user.tenant,
        user.actor,
        key,
        skill_key,
        body,
        scope=request.state.business_scope,
    )


@router.post("/{key}/preview")
async def preview_application(
    key: str,
    body: ApplicationPreviewInput,
    request: Request,
    user: ApplicationRun,
):
    await _legacy_experience_editor(request, user, key)
    return await _applications(request).preview(
        user.tenant,
        user.actor,
        key,
        body,
        scope=request.state.business_scope,
    )


@router.get("/{key}/previews")
async def list_application_previews(
    key: str,
    request: Request,
    user: ApplicationRun,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    session_key: str | None = Query(default=None, max_length=128),
):
    await _legacy_experience_editor(request, user, key)
    return await _applications(request).list_previews(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        scope=request.state.business_scope,
        session_key=session_key,
    )


@router.get("/{key}/previews/{turn_id}")
async def get_application_preview(
    key: str,
    turn_id: str,
    request: Request,
    user: ApplicationRun,
):
    await _legacy_experience_editor(request, user, key)
    return await _applications(request).get_preview(
        user.tenant,
        key,
        turn_id,
        scope=request.state.business_scope,
    )


@router.get("/{key}/connections")
async def list_connections(
    key: str,
    request: Request,
    user: ApplicationRead,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    q: str = Query(default="", max_length=200),
):
    return await _applications(request).list_connections(
        user.tenant,
        key,
        page=page,
        page_size=page_size,
        q=q,
        scope=request.state.business_scope,
    )


@router.post("/{key}/connections", status_code=201)
async def create_connection(
    key: str,
    body: ConnectionInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).create_connection(
        user.tenant,
        user.actor,
        key,
        body,
        scope=request.state.business_scope,
    )


@router.put("/{key}/connections/{connection_key}")
async def update_connection(
    key: str,
    connection_key: str,
    body: ConnectionUpdateInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).update_connection(
        user.tenant,
        user.actor,
        key,
        connection_key,
        body,
        scope=request.state.business_scope,
    )


@router.put("/{key}/connections/{connection_key}/credentials")
async def save_connection_credentials(
    key: str,
    connection_key: str,
    body: CredentialsInput,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).save_credentials(
        user.tenant,
        user.actor,
        key,
        connection_key,
        body,
        scope=request.state.business_scope,
    )


@router.post("/{key}/connections/{connection_key}/test")
async def test_connection(
    key: str,
    connection_key: str,
    request: Request,
    user: ApplicationManage,
):
    return await _applications(request).test_connection(
        user.tenant,
        user.actor,
        key,
        connection_key,
        scope=request.state.business_scope,
    )


@router.delete("/{key}/connections/{connection_key}")
async def delete_connection(
    key: str,
    connection_key: str,
    request: Request,
    user: ApplicationManage,
    revision: int = Query(ge=1),
):
    return await _applications(request).delete_connection(
        user.tenant,
        user.actor,
        key,
        connection_key,
        revision=revision,
        scope=request.state.business_scope,
    )


__all__ = [
    "ApplicationCreateInput",
    "ApplicationPreviewInput",
    "ApplicationUpdateInput",
    "ConnectionInput",
    "ConnectionUpdateInput",
    "CopyInput",
    "CredentialsInput",
    "ExperienceUpdateInput",
    "RevisionInput",
    "RollbackInput",
    "SkillInput",
    "SkillPatchInput",
    "SkillTestInput",
    "SkillUpdateInput",
    "StatusInput",
    "router",
]


SimulationRun = Annotated[
    Principal, Depends(require_permission("application.simulation.run", "application.run"))
]
SimulationRead = Annotated[
    Principal, Depends(require_permission("application.simulation.read", "application.run"))
]
SimulationAccess = Annotated[
    Principal,
    Depends(
        require_permission(
            "application.simulation.read", "application.simulation.run", "application.run"
        )
    ),
]


@router.get("/{key}/simulations/snapshot")
async def simulation_snapshot(
    key: str,
    request: Request,
    user: SimulationAccess,
    version: int | None = Query(None, ge=1, le=2147483647),
):
    await _legacy_experience_editor(request, user, key)
    _, scope = _experience_auth(request, user)
    _, _, meta = await simulation.snapshot(_applications(request), scope, key, version, user)
    return meta


@router.post("/{key}/simulations")
async def run_simulation(
    key: str, request: Request, user: SimulationRun, body: simulation.SimulationInput
):
    await _legacy_experience_editor(request, user, key)
    _, scope = _experience_auth(request, user)
    if not user.can("application.run") and body.mode != "scripted":
        raise DomainError("insufficient_permission", 403)
    return await simulation.simulate(_applications(request), scope, key, user, body)


@router.get("/{key}/simulations/{rid}/steps")
async def simulation_steps(
    key: str,
    rid: UUID,
    request: Request,
    response: Response,
    user: SimulationRead,
    after: int = Query(0, ge=0, le=2**63 - 1),
    limit: int = Query(100, ge=1, le=200),
    watermark: int | None = Query(None, ge=0, le=2**63 - 1),
):
    await _legacy_experience_editor(request, user, key)
    _, scope = _experience_auth(request, user)
    response.headers["Cache-Control"] = "no-store"
    return await simulation.replay(
        _applications(request), scope, key, user, rid, after, limit, watermark
    )
