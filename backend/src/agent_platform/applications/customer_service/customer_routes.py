"""Customer-service business HTTP surface.

Conversations, staff, handoffs, tickets, routing decisions and the actions they
trigger. Everything here belongs to one business and is mounted under that
business prefix.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request

from agent_platform.applications.customer_service.authorization import (
    verify_conversation_access,
    verify_handoff_access,
    workspace_operation,
)
from agent_platform.applications.platform_runtime.api.authorization import runtime_identity
from agent_platform.applications.platform_runtime.api.deps import (
    application,
    business,
)
from agent_platform.applications.platform_runtime.api.schemas import (
    ConversationFiles,
    ConversationInput,
    ConversationMessage,
    ConversationTransition,
    DecisionInput,
    EnabledInput,
    HandoffInput,
    HandoffTransition,
    MessageInput,
    ServiceOutcome,
    StaffInput,
    TicketUpdate,
)
from agent_platform.business_capabilities.conversation import personal_assistant as assistant
from agent_platform.business_capabilities.customer_service import operations
from agent_platform.business_capabilities.customer_service.service import UNSET
from agent_platform.core_platform.platform_services.i18n import request_locale
from agent_platform.core_platform.platform_services.identity.access import (
    Principal,
    require_permission,
)
from agent_platform.core_platform.platform_services.identity.guards import ConfirmationDecide
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
)

ConversationReader = Annotated[Principal, Depends(workspace_operation("conversation.read"))]
TicketReader = Annotated[Principal, Depends(workspace_operation("ticket.read"))]
ConversationWriter = Annotated[Principal, Depends(workspace_operation("conversation.write"))]
HandoffManager = Annotated[
    Principal, Depends(workspace_operation("handoff.manage", "conversation.read"))
]
WorkspaceRunner = Annotated[Principal, Depends(require_permission("runtime.run"))]
TicketManager = Annotated[Principal, Depends(workspace_operation("ticket.manage", "ticket.read"))]

router = APIRouter(tags=["customer-service"])
logger = logging.getLogger(__name__)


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
    cid: UUID, body: ConversationTransition, request: Request, user: ConversationWriter
):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.transition(
        user.tenant,
        user.actor,
        cid,
        body.operation,
        body.revision,
        customer_locale=body.customer_locale,
        scope=request.state.business_scope,
    )


@router.get("/conversations/analytics")
async def analytics(
    request: Request, user: ConversationReader, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> dict:
    if not user.can("metric.read"):
        raise DomainError("insufficient_permission", 403)
    report = await operations.analytics(
        business(request).conversations.engine,
        user.tenant,
        request.state.business_scope,
        runtime_identity(request, user),
        days,
    )
    # Omit restricted fields entirely so clients can distinguish denial from zero.
    fields = {
        "total",
        "transfers",
        "reviewed",
        "resolved",
        "autonomous",
        "first_contact",
        "wait_seconds",
        "rating",
        "rated",
        "channels",
    }
    if user.can("ticket.read"):
        fields.update({"tickets", "completed", "overdue", "resolution_seconds"})
    if user.can("application.read"):
        fields.add("applications")
    if user.can("observability.read"):
        fields.add("tokens")
        if user.can("agent.read"):
            fields.add("employees")
        if user.can("model.read"):
            fields.add("cost")
    return {key: value for key, value in report.items() if key in fields}


@router.post("/conversations/{cid}/outcome")
async def record_outcome(
    cid: UUID, body: ServiceOutcome, request: Request, user: ConversationWriter
) -> dict:
    await verify_conversation_access(request, user, cid)
    return await operations.outcome(
        business(request).conversations.engine,
        user.tenant,
        request.state.business_scope,
        runtime_identity(request, user),
        cid,
        user.actor,
        body.resolved,
        body.reason,
        body.rating,
    )


@router.get("/conversations/overview")
async def customer_overview(
    request: Request,
    user: ConversationReader,
    days: Annotated[int, Query(ge=1, le=31)] = 7,
    offset: Annotated[int, Query(ge=-840, le=840)] = 0,
) -> dict:
    if not user.can("observability.read"):
        raise DomainError("insufficient_permission", 403)
    summary = await business(request).conversations.customer_overview(
        user.tenant, request.state.business_scope, runtime_identity(request, user), days, offset
    )
    if not user.can("ticket.read"):
        summary.pop("pending", None)
        for point in summary["trend"]:
            point.pop("tickets", None)
    if not user.can("approval.read"):
        summary.pop("approvals", None)
        summary.pop("approval_id", None)
    return summary


@router.get("/conversations")
async def conversations(
    request: Request,
    user: ConversationReader,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    agent_id: UUID | None = None,
    status: Literal["all", "bot", "waiting", "human", "closed"] = "all",
    workspace_history: bool = False,
    customer_only: bool = False,
):
    return await business(request).conversations.list_paginated(
        user.tenant,
        page,
        page_size,
        agent_id=str(agent_id) if agent_id else None,
        status=status,
        customer_only=customer_only,
        workspace_actor=user.actor if workspace_history else None,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/conversations/assistant/candidates")
async def assistant_candidates(request: Request, user: WorkspaceRunner):
    async with business(request).conversations.engine.connect() as conn:
        return await assistant.candidates(conn, runtime_identity(request, user))


@router.get("/conversations/assistant/sessions")
async def assistant_sessions(request: Request, user: WorkspaceRunner):
    identity = runtime_identity(request, user)
    async with business(request).conversations.engine.connect() as conn:
        return {
            "agent": await assistant.resolve(conn, request.app.state.settings, identity),
            "sessions": await assistant.history(conn, identity),
        }


@router.post("/conversations/assistant/sessions", status_code=201)
async def start_assistant(request: Request, user: WorkspaceRunner):
    identity = runtime_identity(request, user)
    service = business(request).conversations
    async with service.engine.begin() as conn:
        agent = await assistant.resolve(conn, request.app.state.settings, identity)
        if not agent:
            raise DomainError("assistant_unavailable", 409)
        return await service.create(
            user.tenant,
            user.actor,
            assistant.PREFIX + str(uuid4()),
            agent["id"],
            connection=conn,
            channel="workspace",
            scope=request.state.business_scope,
            authorization_owner_id=identity.principal_id,
            personal_assistant=True,
            agent_version=agent["published_version"],
        )


@router.post("/conversations", status_code=201)
async def create_conversation(body: ConversationInput, request: Request, user: ConversationWriter):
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


@router.get("/workspace-links")
async def workspace_links(
    request: Request,
    user: WorkspaceRunner,
    role: Literal["user", "assistant"],
    cid: UUID | None = None,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
) -> dict:
    items = await business(request).conversations.workspace_links(
        user.tenant,
        user.actor,
        request.state.business_scope,
        runtime_identity(request, user),
        role=role,
        page=page,
        cid=cid,
    )
    return {"items": items[:12], "has_more": len(items) > 12}


@router.put("/conversations/{cid}/workspace-links/{role}/{mid}")
async def save_workspace_link(
    request: Request,
    user: WorkspaceRunner,
    cid: UUID,
    mid: UUID,
    role: Literal["user", "assistant"],
) -> dict:
    await verify_conversation_access(request, user, cid)
    await business(request).conversations.workspace_links(
        user.tenant,
        user.actor,
        request.state.business_scope,
        runtime_identity(request, user),
        role=role,
        cid=cid,
        save=mid,
    )
    return {"saved": True}


@router.get("/conversations/{cid}/workspace-steps")
async def workspace_steps(
    request: Request, user: WorkspaceRunner, cid: UUID, run_id: UUID | None = None
) -> dict:
    await verify_conversation_access(request, user, cid)
    return {
        "items": await business(request).conversations.workspace_steps(
            user.tenant, cid, request.state.business_scope, run_id
        )
    }


@router.get("/conversations/{cid}")
async def conversation(
    cid: UUID, request: Request, user: ConversationReader, after: Annotated[int, Query(ge=0)] = 0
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
    user: ConversationReader,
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
    user: ConversationReader,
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
    user: ConversationReader,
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
    user: ConversationReader,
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


@router.put("/conversations/{cid}/attachments")
async def update_conversation_files(
    cid: UUID, body: ConversationFiles, request: Request, user: ConversationWriter
) -> dict:
    from agent_platform.business_capabilities.attachments.conversation import replace

    await verify_conversation_access(request, user, cid)
    async with request.app.state.runtime.repository.engine.begin() as c:
        return await replace(
            c, runtime_identity(request, user), cid, body.attachment_ids, body.revision
        )


@router.post("/conversations/{cid}/messages", status_code=202)
async def message(cid: UUID, body: ConversationMessage, request: Request, user: ConversationWriter):
    await verify_conversation_access(request, user, cid)
    identity = runtime_identity(request, user)
    if identity:
        identity = identity.model_copy(update={"required_action": "conversation.write"})
    result = await business(request).customer.send(
        user.tenant,
        user.actor,
        cid,
        body.content,
        scope=request.state.business_scope,
        run_identity=identity,
        **({"attachment_ids": body.attachment_ids} if body.attachment_ids else {}),
        **(
            {"attachment_revision": body.attachment_revision}
            if body.attachment_revision is not None
            else {}
        ),
    )
    if isinstance(result, dict):
        rejected = result.get("rejected")
        if rejected:
            raise DomainError(str(rejected), 409)
    return result


@router.post("/conversations/{cid}/human-replies")
async def human_reply(cid: UUID, body: MessageInput, request: Request, user: ConversationWriter):
    await verify_conversation_access(request, user, cid)
    return await business(request).conversations.human_reply(
        user.tenant,
        user.actor,
        cid,
        body.content,
        administrator=user.can("handoff.override"),
        scope=request.state.business_scope,
    )


@router.post("/conversations/{cid}/handoffs")
async def request_handoff(cid: UUID, body: HandoffInput, request: Request, user: HandoffManager):
    await verify_conversation_access(request, user, cid)
    return await business(request).handoffs.request(
        user.tenant,
        user.actor,
        cid,
        body.reason,
        scope=request.state.business_scope,
    )


@router.get("/handoffs")
async def handoffs(
    request: Request, user: ConversationReader, cid: UUID | None = None, waiting_first: bool = False
):
    return await business(request).handoffs.list(
        user.tenant,
        waiting_first=waiting_first,
        cid=cid,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
    )


@router.get("/handoffs/{hid}/context")
async def handoff_context(hid: UUID, request: Request, user: ConversationReader):
    await verify_handoff_access(request, user, hid)
    return await business(request).handoffs.context(
        user.tenant,
        hid,
        scope=request.state.business_scope,
    )


@router.post("/handoffs/{hid}/transition")
async def transition(hid: UUID, body: HandoffTransition, request: Request, user: HandoffManager):
    await verify_handoff_access(request, user, hid)
    return await business(request).handoffs.transition(
        user.tenant,
        user.actor,
        hid,
        body.operation,
        body.assignee,
        body.revision,
        administrator=user.can("handoff.override"),
        scope=request.state.business_scope,
    )


@router.post("/actions/{aid}/decision")
async def decision(aid: UUID, body: DecisionInput, request: Request, user: ConfirmationDecide):
    return await business(request).confirmation.decide(
        user.tenant,
        user.actor,
        aid,
        body.approve,
        scope=request.state.business_scope,
    )


@router.get("/tickets")
async def tickets(
    request: Request,
    user: TicketReader,
    cid: UUID | None = None,
    tid: UUID | None = None,
    open_only: bool = False,
):
    return await business(request).customer.tickets(
        user.tenant,
        scope=request.state.business_scope,
        run_identity=runtime_identity(request, user),
        cid=cid,
        tid=tid,
        open_only=open_only,
    )


@router.patch("/tickets/{tid}")
async def ticket(tid: UUID, body: TicketUpdate, request: Request, user: TicketManager):
    # due_at only travels when the field was sent explicitly (set or clear);
    # an omitted field keeps the stored deadline.
    due_at = body.due_at if "due_at" in body.model_fields_set else UNSET
    if "assignee_id" in body.model_fields_set and not user.can("platform.admin"):
        raise DomainError("ticket_assignment_requires_admin", 403)
    return await business(request).customer.update_ticket(
        user.tenant,
        user.actor,
        tid,
        body.status,
        body.note,
        body.revision,
        body.is_commitment,
        due_at=due_at,
        locale=request_locale(request),
        run_identity=runtime_identity(request, user),
        assignee_id=body.assignee_id if "assignee_id" in body.model_fields_set else UNSET,
        scope=request.state.business_scope,
    )
