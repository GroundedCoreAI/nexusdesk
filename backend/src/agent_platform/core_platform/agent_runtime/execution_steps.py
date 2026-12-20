"""Private, payload-free diagnostics. Callers authorize and lock the origin first."""

import json
from collections.abc import Awaitable, Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.agent_execution.events.step_context import branch

recorder: ContextVar[Callable[[str, int, int | None], Awaitable[None]] | None] = ContextVar(
    "step_recorder", default=None
)


async def record(kind: str, number: int, index: int | None = None) -> None:
    sink = recorder.get()
    if sink is not None:
        await sink(kind, number, index)


@dataclass(frozen=True)
class Origin:
    tenant_id: str
    business_id: str
    workspace_id: str
    origin: str
    origin_id: UUID
    actor: str
    resource: str

    @classmethod
    def run(cls, row: Mapping) -> "Origin":
        return cls(
            row["tenant_id"],
            row["business_id"],
            row["workspace_id"],
            "live_run",
            row["id"],
            str(row.get("authorization_owner_id") or ""),
            str(row["conversation_id"]),
        )


_PRIVATE = {
    "sandbox.accepted",
    "sandbox.creating",
    "sandbox.created",
    "sandbox.writing",
    "sandbox.running",
    "sandbox.validated",
    "sandbox.destroying",
    "sandbox.verified",
    "sandbox.unknown",
    "sandbox.cancelled",
    "sandbox.failed",
    "sandbox.succeeded",
    "sandbox.create_unknown",
    "sandbox.cleanup_unknown",
    "simulation.started",
    "simulation.completed",
    "simulation.blocked",
    "simulation.interrupted",
    "simulation.simulated_read",
    "simulation.would_write",
    "simulation.would_handoff",
    "route.tools",
    "route.final",
    "tool.requested",
    "tool.dispatched",
    "feedback.inserted",
    "feedback.consumed",
    "tool.interrupted",
    "model.interrupted",
}
_EVENTS = {
    "run.queued",
    "run.started",
    "run.completed",
    "run.failed",
    "run.cancelled",
    "model.started",
    "model.completed",
    "tool.started",
    "tool.completed",
}


def number(value: object) -> int | None:
    return value if type(value) is int and 0 <= value <= 2147483647 else None


def safe_facts(data: Mapping) -> dict:
    result = {}
    for key in ("tool_calls", "first_token_ms", "result_chars"):
        if number(data.get(key)) is not None:
            result[key] = data[key]
    if type(data.get("ok")) is bool:
        result["ok"] = data["ok"]
    usage = data.get("usage")
    if isinstance(usage, dict):
        for key in ("input_tokens", "output_tokens", "total_tokens"):
            if number(usage.get(key)) is not None:
                result[key] = usage[key]
    for key in ("operation_id", "gateway_call_id", "job_id"):
        try:
            result[key] = str(UUID(str(data.get(key))))
        except ValueError:
            continue
    if data.get("mode") in ("scripted", "gateway"):
        result["mode"] = data["mode"]
    return result


async def write_step(
    conn: AsyncConnection,
    origin: Origin,
    kind: str,
    data: Mapping,
    *,
    attempt: int = 1,
    event_seq: int | None = None,
    index: int | None = None,
    job: UUID | None = None,
) -> None:
    if kind not in _EVENTS | _PRIVATE:
        return
    r = number(data.get("round"))
    group, phase = kind.split(".")
    base = f"a{attempt}"
    model = f"{base}.r{r}"
    tool = f"{model}.t{index}"
    parent = None
    if group == "sandbox" and job:
        step, parent = "job." + str(job), tool if index else None
    elif group == "simulation":
        step, parent = (tool + ".effect", tool) if index else (base, None)
    elif group == "run":
        step = base
    elif group == "model":
        step, parent = model, base
    elif group == "route":
        step, parent = model + ".route", model
    elif group == "feedback":
        step, parent = tool + ".feedback", tool
    else:
        step, parent = tool, model
    delivery = f"event:{event_seq}" if event_seq is not None else f"{step}:{phase}"
    params = {
        **vars(origin),
        "run": origin.origin_id if origin.origin == "live_run" else None,
        "coverage": "incomplete"
        if origin.origin == "live_run" and (event_seq != 1 or kind != "run.queued")
        else "complete",
    }
    stream = await conn.scalar(
        text("""
        INSERT INTO execution_step_streams(tenant_id,business_id,workspace_id,origin,
            origin_id,actor,resource,run_id,coverage)
        VALUES (:tenant_id,:business_id,:workspace_id,:origin,:origin_id,:actor,:resource,:run,:coverage)
        ON CONFLICT(tenant_id,business_id,workspace_id,origin,origin_id,actor,resource)
        DO UPDATE SET last_seq=execution_step_streams.last_seq RETURNING id
    """),
        params,
    )
    await conn.execute(
        text("""
        WITH allocated AS (
            UPDATE execution_step_streams SET last_seq=last_seq+1,
                coverage=CASE WHEN :gap THEN 'incomplete' ELSE coverage END
            WHERE id=:stream AND NOT EXISTS (
                SELECT FROM execution_steps WHERE stream_id=:stream AND delivery_id=:delivery)
            RETURNING last_seq)
        INSERT INTO execution_steps(stream_id,step_seq,delivery_id,step_id,parent_id,kind,phase,
            attempt,round,tool_index,event_seq,duration_ms,facts)
        SELECT :stream,last_seq,:delivery,:step,:parent,:kind,:phase,:attempt,:round,:idx,
            :seq,:duration,CAST(:facts AS jsonb) FROM allocated
    """),
        {
            "stream": stream,
            "delivery": delivery,
            "step": step,
            "parent": parent,
            "kind": kind,
            "phase": phase,
            "attempt": attempt,
            "round": r,
            "idx": index,
            "seq": event_seq,
            "duration": number(data.get("duration_ms")),
            "facts": json.dumps(safe_facts(data)),
            "gap": phase == "interrupted" or kind in {"run.failed", "run.cancelled"},
        },
    )


async def event_pointer(
    conn: AsyncConnection, rid: UUID, seq: int, kind: str, data: Mapping
) -> None:
    if kind not in _EVENTS:
        return
    row = (
        (
            await conn.execute(
                text("""SELECT id,tenant_id,business_id,workspace_id,
        authorization_owner_id,conversation_id,lease_epoch FROM runtime_runs WHERE id=:id"""),
                {"id": rid},
            )
        )
        .mappings()
        .one()
    )
    await write_step(
        conn,
        Origin.run(row),
        kind,
        data,
        event_seq=seq,
        attempt=max(row["lease_epoch"], 1),
        index=branch.get() if kind.startswith("tool.") else None,
    )


async def page(
    conn: AsyncConnection, origin: Origin, after: int, limit: int, watermark: int | None
) -> dict:
    # Share lock keeps the floor and rows consistent with a concurrent prune.
    stream = (
        (
            await conn.execute(
                text("""
        SELECT id,last_seq,floor_seq,coverage FROM execution_step_streams
        WHERE tenant_id=:tenant_id AND business_id=:business_id AND workspace_id=:workspace_id
        AND origin=:origin AND origin_id=:origin_id AND actor=:actor AND resource=:resource
        FOR SHARE"""),
                vars(origin),
            )
        )
        .mappings()
        .first()
    )
    if stream is None:
        return {
            "items": [],
            "next_after": after,
            "has_more": False,
            "watermark": 0,
            "coverage": "legacy",
            "gap_reasons": ["legacy"],
        }
    high = stream["last_seq"]
    if watermark is not None:
        high = min(high, watermark)
    rows = (
        (
            await conn.execute(
                text("""
        SELECT step_seq,step_id,parent_id,kind,phase,attempt,round,tool_index,event_seq,
               created_at,duration_ms,facts FROM execution_steps
        WHERE stream_id=:id AND step_seq>:after AND step_seq<=:high
        ORDER BY step_seq LIMIT :limit
    """),
                {"id": stream["id"], "after": after, "high": high, "limit": limit},
            )
        )
        .mappings()
        .all()
    )
    cursor = rows[-1]["step_seq"] if rows else after
    coverage = "expired" if stream["floor_seq"] else stream["coverage"]
    if (watermark is not None and watermark > stream["last_seq"]) or (
        coverage == "complete"
        and (cursor - after != len(rows) or (cursor < high and len(rows) < limit))
    ):
        coverage = "incomplete"
    return {
        "items": [dict(row) for row in rows],
        "next_after": cursor,
        "has_more": bool(rows) and cursor < high,
        "watermark": high,
        "coverage": coverage,
        "gap_reasons": [] if coverage == "complete" else [coverage],
    }


async def prune(conn: AsyncConnection, days: int, batch: int) -> None:
    await conn.execute(
        text("""
        WITH victims AS (
            SELECT e.stream_id,e.step_seq FROM execution_steps e
            JOIN execution_step_streams s ON s.id=e.stream_id
            LEFT JOIN system_settings ss ON ss.tenant_id=s.tenant_id AND ss.group_key='retention'
            WHERE e.created_at < now() - (COALESCE(
              CAST(ss.overrides->>'execution_event_retention_days' AS integer),:days)*interval '1 day')
            ORDER BY e.created_at LIMIT :batch
        ), removed AS (
            DELETE FROM execution_steps e USING victims v WHERE e.stream_id=v.stream_id
            AND e.step_seq=v.step_seq RETURNING e.stream_id,e.step_seq)
        UPDATE execution_step_streams s SET floor_seq=GREATEST(s.floor_seq,f.n)
        FROM (SELECT stream_id,max(step_seq) n FROM removed GROUP BY stream_id) f
        WHERE s.id=f.stream_id
    """),
        {"days": days, "batch": batch},
    )
