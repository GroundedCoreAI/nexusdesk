"""Plan lifecycle. Callers own the transaction. Lock team before plan before run."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.agent_runtime.notify import Notifier
from agent_platform.core_platform.authorization.personal_assistant import PREFIX
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
    required,
)

from .schemas import Plan, RunNow, Schedule, Transition

WORK_CHANNEL = "task_plan_work"
LATE_WINDOW = timedelta(minutes=30)

_OWNER = """tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
    AND owner_id=:owner AND actor=:actor"""


async def get(c: AsyncConnection, owner: dict, pid: UUID, *, lock: bool = False) -> dict:
    return required(
        await one(
            c,
            "SELECT * FROM task_plans WHERE id=:pid AND "
            + _OWNER
            + (" FOR UPDATE" if lock else ""),
            pid=pid,
            **owner,
        ),
        "task_plan_not_found",
    )


async def listing(c: AsyncConnection, owner: dict, offset: int, size: int) -> list[dict]:
    return await many(
        c,
        "SELECT * FROM task_plans WHERE "
        + _OWNER
        + " ORDER BY updated_at DESC,id LIMIT :size OFFSET :start",
        **owner,
        size=size,
        start=offset,
    )


async def metrics(c: AsyncConnection, owner: dict) -> dict:
    """Personal queue depth and UTC-day decisions, excluding task content."""
    return await one(
        c,
        """WITH owned AS (SELECT id,state,next_due_at FROM task_plans WHERE """
        + _OWNER
        + """), queue AS (
        SELECT a.status,a.reason,a.attempts,h.retry_at,a.created_at,a.decided_at
        FROM task_plan_runs a JOIN owned p ON p.id=a.plan_id
        LEFT JOIN task_plan_heads h ON h.id=a.id
        WHERE a.status='pending' OR a.created_at>=date_trunc('day',now(),'UTC')
           OR a.decided_at>=date_trunc('day',now(),'UTC'))
        SELECT (SELECT count(*) FROM owned WHERE state='enabled') AS enabled,
            (SELECT count(*) FROM owned WHERE state='enabled' AND next_due_at<=now()) AS due,
            (SELECT min(next_due_at) FROM owned WHERE state='enabled' AND next_due_at<=now()) AS oldest_due_at,
            count(*) FILTER(WHERE status='pending') AS pending,
            min(retry_at) FILTER(WHERE status='pending' AND retry_at<=now()) AS oldest_ready_at,
            count(*) FILTER(WHERE status='pending' AND attempts>0) AS retrying,
            count(*) FILTER(WHERE status='pending' AND
                (retry_at IS NULL OR reason IN ('waiting_overlap','waiting_session'))) AS waiting,
            count(*) FILTER(WHERE reason='coalesced' AND decided_at>=date_trunc('day',now(),'UTC')) AS coalesced_today,
            count(*) FILTER(WHERE created_at>=date_trunc('day',now(),'UTC')) AS triggered_today,
            count(*) FILTER(WHERE status IN ('failed','blocked') AND decided_at>=date_trunc('day',now(),'UTC')) AS failed_today,
            count(*) FILTER(WHERE status='skipped' AND decided_at>=date_trunc('day',now(),'UTC')) AS skipped_today
        FROM queue""",
        **owner,
    )


async def history(c: AsyncConnection, owner: dict, pid: UUID, offset: int, size: int) -> list[dict]:
    await get(c, owner, pid)
    return await many(
        c,
        """SELECT r.*, t.delivery, x.status AS execution_status, x.id AS run_id, x.conversation_id
        FROM task_plan_runs r JOIN task_plans p ON p.id=r.plan_id
        LEFT JOIN ai_team_tasks t ON t.id=r.task_id AND t.team_id=p.team_id AND t.created_by=p.actor
        LEFT JOIN runtime_runs x ON x.id=coalesce(r.direct_run_id,t.run_id)
        AND x.tenant_id=p.tenant_id AND x.business_id=p.business_id AND x.workspace_id=p.workspace_id
        AND x.authorization_owner_id=p.owner_id::text
        WHERE r.plan_id=:pid ORDER BY r.created_at DESC,r.id LIMIT :size OFFSET :start""",
        pid=pid,
        size=size,
        start=offset,
    )


def check_revision(plan: dict, revision: int) -> None:
    if plan["revision"] != revision or plan["state"] == "archived":
        raise DomainError("task_plan_conflict", 409)


async def cancel_pending(c: AsyncConnection, pid: UUID) -> None:
    await execute(
        c,
        """UPDATE task_plan_runs SET status='cancelled',reason='plan_changed',
        decided_at=now() WHERE plan_id=:pid AND status='pending'""",
        pid=pid,
    )


async def destination(c: AsyncConnection, plan: dict, *, lock: bool = False) -> dict | None:
    """Only private, live Workspace employee sessions may receive plan work."""
    if plan["conversation_id"] is None:
        return None
    return required(
        await one(
            c,
            """SELECT id,external_id,tenant_id,business_id,workspace_id,channel
            FROM runtime_conversations c
            WHERE id=:cid AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
              AND authorization_owner_id=:owner AND agent_id=:agent
              AND (agent_version IS NULL OR agent_version=:version)
              AND deleted_agent IS NULL AND mode='bot' AND channel='workspace'
              AND source='business' AND application_id IS NULL
              AND NOT starts_with(external_id,:reserved)
              AND NOT EXISTS (SELECT 1 FROM task_plans d WHERE d.conversation_id=c.id
                  AND d.session_policy='dedicated_session' AND d.id<>:pid)"""
            + (" FOR UPDATE OF c" if lock else ""),
            cid=plan["conversation_id"],
            tenant=plan["tenant_id"],
            business=plan["business_id"],
            workspace=plan["workspace_id"],
            owner=str(plan["owner_id"]),
            agent=plan["executor_id"],
            version=plan["executor_version"],
            reserved=PREFIX,
            pid=plan["id"],
        ),
        "task_plan_session_unavailable",
    )


async def save(
    c: AsyncConnection,
    owner: dict,
    body: Plan,
    team: dict | None,
    version: int,
    pid: UUID | None = None,
    revision: int | None = None,
    *,
    contributors: dict[UUID, dict] | None = None,
) -> dict:
    args = {
        "name": body.name,
        "instruction": body.instruction,
        "timeout": (body.timeout_minutes or 60) if team else None,
        "mode": body.mode,
        "policy": body.session_policy,
        "busy": body.busy_policy,
        "cid": body.conversation_id,
        "assignments": json.dumps(
            [
                dict(
                    step.model_dump(mode="json"),
                    version=contributors[step.agent_id]["published_version"],
                )
                for step in body.assignments
            ]
        ),
        # Older workers forbid unknown keys even if their values are null.
        "schedule": body.schedule.model_dump_json(
            exclude={
                key for key in ("interval_minutes", "cron") if getattr(body.schedule, key) is None
            }
        ),
        "team": body.team_id,
        "team_revision": team["revision"] if team else None,
        "executor": team["default_agent_id"] if team else body.agent_id,
        "version": version,
    }
    if body.schedule.timed and not body.schedule.upcoming(datetime.now(UTC), 1):
        raise DomainError("task_plan_past", 422)
    if pid is None:
        saved = await one(
            c,
            """INSERT INTO task_plans
            (id,tenant_id,business_id,workspace_id,owner_id,actor,team_id,team_revision,
            executor_id,executor_version,name,instruction,timeout_minutes,schedule,state,mode,assignments,session_policy,conversation_id,busy_policy)
            VALUES (:pid,:tenant,:business,:workspace,:owner,:actor,:team,:team_revision,
            :executor,:version,:name,:instruction,:timeout,CAST(:schedule AS jsonb),'draft',:mode,CAST(:assignments AS jsonb),:policy,:cid,:busy)
            RETURNING *""",
            pid=uuid4(),
            **owner,
            **args,
        )
    else:
        plan = await get(c, owner, pid, lock=True)
        check_revision(plan, revision)
        if body.team_id != plan["team_id"] or body.agent_id != plan["agent_id"]:
            raise DomainError("task_plan_team_immutable", 409)
        if body.session_policy == plan["session_policy"] == "dedicated_session":
            args["cid"] = plan["conversation_id"]
        await cancel_pending(c, pid)
        saved = await one(
            c,
            """UPDATE task_plans SET name=:name,instruction=:instruction,
            session_policy=:policy,conversation_id=:cid,busy_policy=:busy,
            timeout_minutes=:timeout,mode=:mode,assignments=CAST(:assignments AS jsonb),schedule=CAST(:schedule AS jsonb),team_revision=:team_revision,
            executor_id=:executor,executor_version=:version,revision=revision+1,state='draft',
            next_due_at=NULL,updated_at=now() WHERE id=:pid RETURNING *""",
            pid=pid,
            **args,
        )
    await destination(c, saved)
    await Notifier.wake(c, WORK_CHANNEL)
    return saved


async def transition(c: AsyncConnection, plan: dict, body: Transition) -> dict:
    check_revision(plan, body.revision)
    state = {"enable": "enabled", "pause": "paused", "archive": "archived"}[body.action]
    due = None
    if state == "enabled":
        if plan["state"] not in ("paused", "draft"):
            raise DomainError("task_plan_conflict", 409)
        await destination(c, plan)
        schedule = Schedule.model_validate(plan["schedule"])
        if schedule.kind == "accepted" and await one(
            c,
            """SELECT id FROM task_plans
            WHERE team_id=:team AND owner_id=:owner AND state='enabled'
            AND schedule->>'kind'='accepted'""",
            team=plan["team_id"],
            owner=plan["owner_id"],
        ):
            raise DomainError("task_plan_event_exists", 409)
        if schedule.timed:
            clock = await one(c, "SELECT clock_timestamp() AS instant")
            times = schedule.upcoming(clock["instant"], 1)
            if not times:
                raise DomainError("task_plan_past", 422)
            due = times[0]
    elif state == "paused" and plan["state"] != "enabled":
        raise DomainError("task_plan_conflict", 409)
    await cancel_pending(c, plan["id"])
    changed = await one(
        c,
        """UPDATE task_plans SET state=:state,revision=revision+1,
        next_due_at=:due,updated_at=now() WHERE id=:pid RETURNING *""",
        state=state,
        due=due,
        pid=plan["id"],
    )
    await Notifier.wake(c, WORK_CHANNEL)
    return changed


async def enqueue(
    c: AsyncConnection, plan: dict, source: str, key: str, at: datetime, task: UUID | None = None
) -> dict:
    args = {"pid": plan["id"], "source": source, "key": key}
    row = await one(
        c,
        """INSERT INTO task_plan_runs
        (id,plan_id,revision,source,dedupe_key,scheduled_at,source_task_id,status,session_policy,busy_policy)
        VALUES (:rid,:pid,:rev,:source,:key,:at,:task,'pending',:policy,:busy)
        ON CONFLICT(plan_id,source,dedupe_key) DO NOTHING RETURNING *""",
        rid=uuid4(),
        rev=plan["revision"],
        policy=plan["session_policy"],
        busy=plan["busy_policy"],
        at=at,
        task=task,
        **args,
    )
    if row:
        # Every producer holds the plan lock. A replay or a missed clock slot
        # must never replace valid work already waiting for this plan.
        if plan["busy_policy"] == "coalesce" and row["created_at"] - at <= LATE_WINDOW:
            await execute(
                c,
                """UPDATE task_plan_runs SET status='skipped',reason='coalesced',
                decided_at=clock_timestamp(),coalesced_into_id=:rid
                WHERE plan_id=:pid AND revision=:rev AND status='pending' AND id<>:rid""",
                rid=row["id"],
                pid=plan["id"],
                rev=plan["revision"],
            )
        # Clock slots are consumed by the current scan. Only external producers
        # need to interrupt sleeping workers, and a replay adds no work.
        if source != "schedule":
            await Notifier.wake(c, WORK_CHANNEL)
        return row
    return await one(
        c,
        """SELECT * FROM task_plan_runs
        WHERE plan_id=:pid AND source=:source AND dedupe_key=:key""",
        **args,
    )


async def run_now(c: AsyncConnection, plan: dict, body: RunNow) -> dict:
    check_revision(plan, body.revision)
    if plan["state"] != "enabled" or plan["schedule"]["kind"] == "accepted":
        raise DomainError("task_plan_conflict", 409)
    run = await enqueue(c, plan, "manual", str(body.request_id), datetime.now(UTC))
    if run["revision"] != body.revision:
        raise DomainError("task_plan_request_conflict", 409)
    return run


async def accepted(c: AsyncConnection, owner: dict, team: UUID, task: UUID) -> None:
    plan = await one(
        c,
        """SELECT * FROM task_plans WHERE team_id=:team
        AND state='enabled' AND schedule->>'kind'='accepted' AND """
        + _OWNER
        + " FOR UPDATE",
        team=team,
        **owner,
    )
    if plan and await source_text(c, plan, task):
        await enqueue(c, plan, "accepted", str(task), datetime.now(UTC), task)


async def source_text(c: AsyncConnection, plan: dict, task: UUID) -> str | None:
    row = await one(
        c,
        """SELECT left(t.delivered_output,3500) AS excerpt FROM ai_team_tasks t
        JOIN runtime_runs r ON r.id=t.run_id
        WHERE t.team_id=:team AND t.id=:task AND t.created_by=:actor AND t.delivery='accepted'
        AND t.operation='submit' AND t.previous_id IS NULL
        AND t.plan->>'parent_run_id' IS NULL AND r.config->'lineage'->>'parent_run_id' IS NULL
        AND r.authorization_owner_id=:uid
        AND NOT EXISTS(SELECT 1 FROM task_plan_runs a WHERE a.task_id=t.id)""",
        team=plan["team_id"],
        task=task,
        actor=plan["actor"],
        uid=str(plan["owner_id"]),
    )
    return row and row["excerpt"]


async def tick(c: AsyncConnection, now: datetime, batch_size: int) -> None:
    plans = await many(
        c,
        """SELECT * FROM task_plans WHERE state='enabled' AND next_due_at<=:now
        ORDER BY next_due_at,id LIMIT :batch_size FOR UPDATE SKIP LOCKED""",
        batch_size=batch_size,
        now=now,
    )
    for plan in plans:
        due = plan["next_due_at"].astimezone(UTC)
        await enqueue(c, plan, "schedule", due.isoformat(), due)
        schedule = Schedule.model_validate(plan["schedule"])
        # The persisted slot consumes a one-shot clock even if timezone rules
        # changed or a pending delivery is later coalesced into a manual one.
        times = [] if schedule.kind == "once" else schedule.upcoming(now, 1, anchor=due)
        await execute(
            c,
            "UPDATE task_plans SET next_due_at=:due WHERE id=:pid",
            due=times[0] if times else None,
            pid=plan["id"],
        )


async def next_delay(c: AsyncConnection, fallback: int) -> float:
    """Consult both partial indexes after the bounded admission pass."""
    row = await one(
        c,
        """SELECT EXTRACT(EPOCH FROM (
        LEAST((SELECT min(next_due_at) FROM task_plans
               WHERE state='enabled' AND next_due_at IS NOT NULL),
              (SELECT min(retry_at) FROM task_plan_heads))
        - clock_timestamp())) AS delay""",
    )
    delay = row["delay"]
    if delay is None:
        return float(fallback)
    # Backlog or a locked team can remain due after the batch. Avoid a hot loop.
    return 0.25 if delay <= 0 else min(fallback, float(delay))
