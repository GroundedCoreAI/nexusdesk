import asyncio
import json
import logging
from typing import Annotated, Literal
from uuid import UUID

from asyncpg import PostgresError
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications.platform_runtime.api.authorization import verify_runtime_owner
from agent_platform.core_platform.agent_execution.events.replay import (
    resolve_cursor,
    retention_gap,
    sse_payload,
)
from agent_platform.core_platform.agent_execution.security.redaction import SecretRedactor
from agent_platform.core_platform.agent_runtime.controls import controls_for_runs, submit_control
from agent_platform.core_platform.agent_runtime.schemas import (
    TERMINAL,
    BusyError,
    CapacityError,
    RunRequest,
    RunView,
)
from agent_platform.core_platform.platform_services.identity.access import (
    require_permission,
)
from agent_platform.core_platform.platform_services.identity.guards import RuntimeRead
from agent_platform.core_platform.platform_services.observability.service import sandbox_attempt
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope


def authorize(user: RuntimeRead):
    return user.tenant


router = APIRouter(tags=["runtime"], dependencies=[Depends(authorize)])
logger = logging.getLogger(__name__)

# Phase 6-2 SIG-5 / T-7: the gap audit is a bounded side-car of the SSE 409
# branch. Its write is time-boxed and every failure is swallowed so the public
# 409 status, body and X-Event-Retention-Floor header stay byte-identical.
_REPLAY_GAP_WRITE_TIMEOUT_SECONDS = 1.0


async def _record_replay_gap(
    request: Request, tenant: str, run_id: UUID, cursor_seq: int, floor: int
) -> None:
    """Best-effort, payload-free gap audit; never raises to the SSE caller."""

    async def write() -> None:
        engine = request.app.state.runtime.repository.engine
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    """INSERT INTO execution_replay_gap_events
                       (id,run_id,tenant_id,requested_cursor_seq,retention_floor_seq,
                        reason_code,created_at)
                       VALUES (gen_random_uuid(),:run_id,:tenant,:cursor,:floor,
                               'cursor_below_floor',now())"""
                ),
                {
                    "run_id": run_id,
                    "tenant": tenant,
                    "cursor": cursor_seq,
                    "floor": floor,
                },
            )

    await asyncio.wait_for(write(), timeout=_REPLAY_GAP_WRITE_TIMEOUT_SECONDS)


@router.get("/ready")
async def ready(request: Request):
    try:
        async with request.app.state.runtime.repository.engine.connect() as conn:
            await conn.execute(text("SELECT id FROM agents LIMIT 0"))
            await conn.execute(text("SELECT id FROM gateway_profiles LIMIT 0"))
            await conn.execute(text("SELECT id FROM authorization_decision_records LIMIT 0"))
    except (SQLAlchemyError, PostgresError, OSError, TimeoutError):
        raise HTTPException(503, "database_unavailable_or_not_migrated") from None
    return {"status": "ready", "model_backend": request.app.state.settings.model_backend}


@router.get("/assistant-profiles")
async def assistant_profiles(
    request: Request,
    user: RuntimeRead,
    response: Response,
    page: int = Query(default=1, ge=1, le=100_000),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, object]:
    response.headers["Cache-Control"] = "no-store"
    return await request.app.state.runtime.admission.discover_profiles(
        user, request.state.business_scope, page, page_size
    )


@router.post(
    "/runs",
    response_model=RunView,
    status_code=202,
    dependencies=[Depends(require_permission("runtime.run"))],
)
async def start_run(body: RunRequest, request: Request, tenant: Annotated[str, Depends(authorize)]):
    services = request.app.state.runtime
    scope = request.state.business_scope
    try:
        return await services.admission.submit(
            tenant, body, scope, principal=getattr(request.state, "principal", None)
        )
    except BusyError:
        raise HTTPException(409, "conversation_busy") from None
    except CapacityError:
        raise HTTPException(
            429, "runtime_capacity_exceeded", headers={"Retry-After": "2"}
        ) from None


@router.get(
    "/runs/{run_id}/system-prompt", dependencies=[Depends(require_permission("agent.manage"))]
)
async def get_run_prompt(
    run_id: UUID, request: Request, response: Response, tenant: Annotated[str, Depends(authorize)]
) -> dict[str, str | None]:
    row = await get_run(run_id, request, tenant)
    response.headers["Cache-Control"] = "no-store"
    prompt = (row["config"].get("agent") or {}).get("run_system_prompt")
    if not row.get("started_at") or not prompt:
        return {"prompt": None}
    return {"prompt": SecretRedactor().redact_text(prompt, max_chars=100_000)}


@router.get("/runs/{run_id}", response_model=RunView)
async def get_run(run_id: UUID, request: Request, tenant: Annotated[str, Depends(authorize)]):
    row = await request.app.state.runtime.repository.get(
        run_id, tenant, request.state.business_scope
    )
    if row is None:
        raise HTTPException(404, "run_not_found")
    await verify_runtime_owner(request, tenant, row)
    return row


class ControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    turn: UUID
    client_id: UUID
    decision: Literal["approve_once", "deny", "answer", "steer"]
    value: str | None = Field(default=None, min_length=1, max_length=4000)


async def _control_owner(request, run_id, tenant):
    row = await get_run(run_id, request, tenant)
    lineage = row["config"].get("lineage") or {}
    if not row.get("authorization_owner_id"):
        raise HTTPException(404, "run_not_found")
    if lineage.get("team_task_id") and "team.task.read" not in request.state.principal.permissions:
        raise HTTPException(403, "team_task_access_required")
    return str(row["authorization_owner_id"])


@router.get(
    "/runs/{run_id}/interactions", dependencies=[Depends(require_permission("runtime.run"))]
)
async def interactions(
    run_id: UUID, request: Request, response: Response, tenant: Annotated[str, Depends(authorize)]
):
    await _control_owner(request, run_id, tenant)
    response.headers["Cache-Control"] = "private, no-store"
    async with request.app.state.runtime.repository.engine.connect() as conn:
        if request.headers.get("X-Sandbox-Phase") == "1":
            scope = persisted_scope(tenant, request.state.business_scope)
            attempt = await sandbox_attempt(
                conn, run_id, tenant, scope.business_id, scope.workspace_id
            )
            if attempt:
                response.headers["X-Sandbox-Phase"] = attempt["phase"]
        return await controls_for_runs(conn, [run_id])


@router.post(
    "/runs/{run_id}/steer",
    status_code=202,
    dependencies=[Depends(require_permission("runtime.run"))],
)
async def steer(
    run_id: UUID, body: ControlRequest, request: Request, tenant: Annotated[str, Depends(authorize)]
):
    actor = await _control_owner(request, run_id, tenant)
    return await submit_control(
        request.app.state.runtime.repository.engine,
        run_id,
        actor,
        body.turn,
        body.client_id,
        None,
        body.decision,
        body.value,
    )


@router.post(
    "/runs/{run_id}/interactions/{interaction_id}/respond",
    status_code=202,
    dependencies=[Depends(require_permission("runtime.run"))],
)
async def respond(
    run_id: UUID,
    interaction_id: UUID,
    body: ControlRequest,
    request: Request,
    tenant: Annotated[str, Depends(authorize)],
):
    actor = await _control_owner(request, run_id, tenant)
    return await submit_control(
        request.app.state.runtime.repository.engine,
        run_id,
        actor,
        body.turn,
        body.client_id,
        interaction_id,
        body.decision,
        body.value,
    )


@router.get("/runs/{run_id}/trace")
async def run_trace(
    run_id: UUID, request: Request, response: Response, tenant: Annotated[str, Depends(authorize)]
):
    from agent_platform.core_platform.platform_services.platform_settings.managed import effective

    from .execution_trace import snapshot

    row = await get_run(run_id, request, tenant)
    lineage = row["config"].get("lineage") or {}
    if not row.get("authorization_owner_id") or lineage.get("entry_point") not in {
        "workspace_assistant",
        "workspace_employee",
        "team",
    }:
        raise HTTPException(404, "run_not_found")
    response.headers["Cache-Control"] = "private, no-store"
    runtime = request.app.state.runtime
    async with runtime.repository.engine.connect() as conn:
        await conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        return await snapshot(
            conn,
            row,
            request.state.principal.permissions,
            effective(request.app.state.settings).run_timeout_seconds,
        )


@router.post(
    "/runs/{run_id}/cancel",
    response_model=RunView,
    dependencies=[Depends(require_permission("runtime.run"))],
)
async def cancel_run(run_id: UUID, request: Request, tenant: Annotated[str, Depends(authorize)]):
    repository = request.app.state.runtime.repository
    existing = await repository.get(run_id, tenant, request.state.business_scope)
    if existing is None:
        raise HTTPException(404, "run_not_found")
    await verify_runtime_owner(request, tenant, existing)
    row = await repository.cancel(run_id, tenant, request.state.business_scope, source="user")
    if row is None:
        raise HTTPException(404, "run_not_found")
    return row


@router.get("/runs/{run_id}/trace/events")
async def stream_trace(
    run_id: UUID, request: Request, tenant: Annotated[str, Depends(authorize)]
) -> StreamingResponse:
    from .trace_stream import trace_events

    async def refresh() -> dict:
        return await run_trace(run_id, request, Response(), tenant)

    # Perform the same tenant, owner and team checks before committing SSE headers.
    initial = await refresh()
    return StreamingResponse(
        trace_events(request.app.state.runtime.listener, initial, refresh),
        media_type="text/event-stream",
        headers={"Cache-Control": "private, no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/runs/{run_id}/events")
async def stream_events(
    run_id: UUID,
    request: Request,
    tenant: Annotated[str, Depends(authorize)],
    after: Annotated[int, Query(ge=0, le=2147483647)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
):
    repository = request.app.state.runtime.repository
    try:
        cursor_after = resolve_cursor(after, last_event_id)
    except (TypeError, ValueError):
        raise HTTPException(400, "invalid_last_event_id") from None
    scope = request.state.business_scope
    run_row = await repository.get(run_id, tenant, scope)
    if run_row is None:
        raise HTTPException(404, "run_not_found")
    await verify_runtime_owner(request, tenant, run_row)
    floor = int(run_row.get("event_retention_floor_seq") or 0)
    if retention_gap(cursor_after, floor):
        # Explicit gap, never a silent earliest-available reset (FR-13/R-10).
        # Phase 6-2 SIG-5: bounded, best-effort audit only. Failures are
        # swallowed; the 409 contract below is unchanged.
        try:
            await _record_replay_gap(request, tenant, run_id, cursor_after, floor)
        except Exception:  # noqa: BLE001 - audit isolation; never block the 409.
            logger.warning("execution replay gap audit deferred run_id=%s", run_id)
        raise HTTPException(
            409,
            "event_replay_gap",
            headers={"X-Event-Retention-Floor": str(floor)},
        )
    redactor = getattr(request.app.state.runtime, "execution_redactor", None)
    listener = request.app.state.runtime.listener

    async def stream():
        cursor = cursor_after
        queue = await listener.subscribe(run_id)
        try:
            while not await request.is_disconnected():
                # Durable events come from the log (replayable); deltas arrive
                # transiently via LISTEN/NOTIFY and never touch the log.
                run = await repository.get(run_id, tenant, scope)
                events = await repository.events(run_id, tenant, cursor, scope)
                for event in events:
                    cursor = event["seq"]
                    if event["type"] == "tool.replay":
                        continue
                    payload = json.dumps(sse_payload(event, redactor=redactor), ensure_ascii=False)
                    yield f"id: {cursor}\nevent: {event['type']}\ndata: {payload}\n\n"
                if run["status"] in TERMINAL and cursor >= run["event_seq"]:
                    return
                if len(events) == 200:
                    continue
                # Wait for a notification. The timeout is both the safety net for a
                # missed notification and the heartbeat cadence.
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                payload = json.loads(message)
                if payload.get("k") == "delta":
                    yield f"event: model.delta\ndata: {json.dumps({'run_id': str(run_id), 'round': payload.get('round'), 'text': payload.get('text'), 'reasoning': payload.get('reasoning')}, ensure_ascii=False)}\n\n"
                    # Drain queued deltas before re-reading the log.
                    while True:
                        try:
                            nxt = queue.get_nowait()
                        except asyncio.QueueEmpty:
                            break
                        p = json.loads(nxt)
                        if p.get("k") != "delta":
                            break
                        yield f"event: model.delta\ndata: {json.dumps({'run_id': str(run_id), 'round': p.get('round'), 'text': p.get('text'), 'reasoning': p.get('reasoning')}, ensure_ascii=False)}\n\n"
                # A durable pointer just wakes us to re-read the log above.
        finally:
            await listener.unsubscribe(run_id, queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
