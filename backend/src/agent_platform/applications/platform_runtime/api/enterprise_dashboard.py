"""Read-only enterprise metrics for the authenticated business and workspace."""

from datetime import datetime, timedelta, timezone

from fastapi import Request

from agent_platform.business_capabilities.agent_config import teams
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import many, one
from agent_platform.core_platform.platform_services.tenant_isolation.service import persisted_scope

# Give each run a single usage source. A native event and terminal usage may
# describe the same output. Do not treat missing usage as a measured zero.
RUNS = """
WITH runs AS (
 SELECT r.id,r.status,r.created_at,c.agent_id,
   coalesce(c.channel, CASE WHEN c.application_id IS NOT NULL THEN 'application'
     WHEN c.external_id LIKE 'workspace-%' THEN 'workspace' ELSE 'api' END) channel,
   extract(epoch FROM r.finished_at-r.started_at) seconds,
   coalesce(ledger.tokens,model.tokens) tokens
 FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
   AND c.tenant_id=r.tenant_id AND c.business_id=r.business_id AND c.workspace_id=r.workspace_id
 LEFT JOIN LATERAL (
   SELECT CASE WHEN u.usage->>'total_tokens' ~ '^[0-9]+$' THEN (u.usage->>'total_tokens')::numeric
     WHEN u.usage->>'input_tokens' ~ '^[0-9]+$' AND u.usage->>'output_tokens' ~ '^[0-9]+$'
     THEN (u.usage->>'input_tokens')::numeric+(u.usage->>'output_tokens')::numeric END tokens
   FROM runtime_usage_ledger u WHERE u.run_id=r.id AND u.tenant_id=r.tenant_id
     AND u.source='engine_terminal' AND NOT EXISTS
       (SELECT 1 FROM runtime_usage_ledger s WHERE s.supersedes_id=u.id)
   ORDER BY u.created_at DESC LIMIT 1
 ) ledger ON true
 LEFT JOIN LATERAL (
   SELECT sum(CASE WHEN e.data->'usage'->>'total_tokens' ~ '^[0-9]+$'
     THEN (e.data->'usage'->>'total_tokens')::numeric END) tokens
   FROM runtime_events e WHERE e.run_id=r.id AND e.type='model.completed' AND ledger.tokens IS NULL
 ) model ON true
 WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
 AND c.source NOT IN ('debug','playground')
 AND r.created_at>=:prior AND r.created_at<:now
 AND (r.created_at<:cutoff OR r.created_at>=:start)
)
SELECT (created_at AT TIME ZONE 'Asia/Shanghai')::date AS day,
 count(*) AS runs,count(*) FILTER(WHERE status='completed') AS completed,
 count(*) FILTER(WHERE status='failed') AS failed,
 sum(seconds) FILTER(WHERE seconds>=0) AS seconds,count(*) FILTER(WHERE seconds>=0) AS timed,
 sum(tokens) AS tokens,count(tokens) AS measured,count(DISTINCT agent_id) AS active,
 count(*) FILTER(WHERE channel='workspace') AS workspace,
 count(*) FILTER(WHERE channel='application') AS application
FROM runs GROUP BY 1
"""

EMPLOYEES = """
WITH live AS (
 SELECT c.agent_id,bool_or(r.status='running') busy,bool_or(r.status='queued') waiting,
 count(*) FILTER(WHERE r.status='queued') queued
 FROM runtime_runs r JOIN runtime_conversations c ON c.id=r.conversation_id
   AND c.tenant_id=r.tenant_id AND c.business_id=r.business_id AND c.workspace_id=r.workspace_id
 WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
 AND r.status IN ('queued','running') AND c.source NOT IN ('debug','playground')
 GROUP BY c.agent_id
)
SELECT count(*) AS total,count(*) FILTER(WHERE a.work_enabled AND a.published_version IS NOT NULL) enabled,
 count(*) FILTER(WHERE busy) busy,count(*) FILTER(WHERE waiting AND NOT busy) waiting,
 (SELECT CAST(coalesce(sum(queued),0) AS bigint) FROM live) queued
 FROM agents a LEFT JOIN live ON live.agent_id=a.id
 WHERE a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace AND NOT a.archived
"""


def metrics(rows: list[dict]) -> dict:
    def total(key: str) -> int:
        return sum(int(r.get(key) or 0) for r in rows)

    settled = total("completed") + total("failed")
    timed = total("timed")
    return {
        "runs": total("runs"),
        "success": round(100 * total("completed") / settled, 2) if settled else None,
        "duration": round(sum(float(r.get("seconds") or 0) for r in rows) / timed, 2)
        if timed
        else None,
        "tokens": total("tokens") if total("measured") else None,
        "measured": total("measured"),
    }


async def dashboard(request: Request, user: Principal) -> dict:
    scope = persisted_scope(user.tenant, request.state.business_scope)
    params = {"tenant": user.tenant, "business": scope.business_id, "workspace": scope.workspace_id}
    now = datetime.now(timezone(timedelta(hours=8)))
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
    week = timedelta(days=7)
    runtime = request.app.state.runtime
    settings = request.app.state.settings
    todos = {}
    workers = None
    async with runtime.repository.engine.connect() as conn:
        rows = await many(
            conn, RUNS, **params, now=now, start=start, prior=start - week, cutoff=now - week
        )
        agents = await one(conn, EMPLOYEES, **params)
        gateway = await one(
            conn,
            """SELECT CAST(avg(g.duration_ms) AS double precision) AS ms FROM gateway_calls g
            JOIN runtime_runs r ON r.id=g.run_id AND r.tenant_id=g.tenant_id
            WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
              AND g.created_at>now()-interval '24 hours'""",
            **params,
        )
        if user.can("team.task.read") and user.can("team.task.review"):
            for state in ("pending", "approved", "returned"):
                page = await teams.task_page(
                    conn,
                    scope,
                    user.actor,
                    user.user_id,
                    team=None,
                    employee="",
                    status="completed",
                    start=None,
                    end=None,
                    page=1,
                    size=1,
                    managed=False,
                    delivery=state,
                )
                todos[state] = page["total"]
        if user.can("approval.process") and runtime.extensions.is_enabled("approval"):
            todos["approvals"] = (
                await one(
                    conn,
                    """SELECT count(*) n FROM approval_requests
                WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
                AND status='pending' AND requested_by<>:actor""",
                    **params,
                    actor=user.actor,
                )
            )["n"]
        if user.can("platform.admin"):
            counts = await one(
                conn,
                """SELECT
              (SELECT count(*) FROM tickets WHERE tenant_id=:tenant AND business_id=:business
                AND workspace_id=:workspace AND status='open') tickets,
              (SELECT count(*) FROM handoffs WHERE tenant_id=:tenant AND business_id=:business
                AND workspace_id=:workspace AND status='waiting') handoff""",
                **params,
            )
            todos.update(counts)
            expected = list(settings.expected_worker_roles)
            if expected:
                alive = await one(
                    conn,
                    """SELECT count(DISTINCT worker_id) n FROM worker_heartbeats
                  WHERE worker_id=ANY(CAST(:roles AS text[]))
                  AND extract(epoch FROM now()-beat_at)<=:timeout
                  AND (worker_id<>'scheduler' OR
                    extract(epoch FROM now()-CAST(detail->>'last_scan_at' AS timestamptz))<=:scan_timeout)""",
                    scan_timeout=max(
                        settings.monitor_worker_heartbeat_timeout_seconds,
                        3 * settings.scheduler_poll_seconds,
                    ),
                    roles=expected,
                    timeout=settings.monitor_worker_heartbeat_timeout_seconds,
                )
                workers = {"alive": alive["n"], "expected": len(expected)}
    current = [r for r in rows if r["day"] >= start.date()]
    days = []
    for i in range(7):
        day = start.date() + timedelta(days=i)
        r = next((row for row in current if row["day"] == day), {})
        days.append(
            dict(
                day=day,
                active=r.get("active", 0),
                workspace=r.get("workspace", 0),
                application=r.get("application", 0),
                **metrics([r]),
            )
        )
    return {
        "updated": now,
        "business": scope.business_id,
        "workspace": scope.workspace_id,
        "current": metrics(current),
        "previous": metrics([r for r in rows if r["day"] < start.date()]),
        "days": days,
        "agents": agents,
        "todos": todos,
        "workers": workers,
        "gateway_ms": gateway["ms"],
    }
