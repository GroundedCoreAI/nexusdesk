from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import Field

from agent_platform.applications.platform.authorization import (
    runtime_identity,
    verify_conversation_access,
    verify_handoff_access,
)
from agent_platform.applications.platform.routes.common import (
    EnabledInput,
    Input,
    NameInput,
    RevisionInput,
    application,
    business,
)
from agent_platform.business_capabilities.customer_service.service import UNSET
from agent_platform.core_platform.platform_services.identity.access import (
    Operator,
    Principal,
    Reader,
    require_permission,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
)

router = APIRouter(tags=["platform"])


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
