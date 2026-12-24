"""Owner-scoped workspace trace. Never serialize runtime configuration or raw events."""

from uuid import UUID

from fastapi import HTTPException

from agent_platform.core_platform.agent_execution.adapters.codex.activity import activity_details
from agent_platform.core_platform.agent_runtime.controls import controls_for_runs
from agent_platform.core_platform.platform_services.persistence.store import many

from .trace_diagnostics import diagnose
from .trace_resources import resources
from .trace_safety import safe


async def snapshot(c, root, permissions, timeout_seconds):
    params = {
        "tenant": root["tenant_id"],
        "business": root["business_id"],
        "workspace": root["workspace_id"],
        "owner": root["authorization_owner_id"],
    }
    rows = await many(
        c,
        """
        SELECT r.id, r.status, r.error_code, r.created_at, r.started_at, r.finished_at,
            r.config->'lineage' AS lineage, r.config->>'delegation_phase' AS phase,
            r.config#>>'{agent,version}' AS version, COALESCE(r.config#>>'{agent,name}',a.name) AS name,
            r.execution_config_snapshot#>>'{engine,engine_id}' AS engine,
            left(r.input,16001) AS input, left(r.output,16001) AS output,
            r.config#>'{agent,config,skill_refs}' AS skills,
            r.config->'attachment_ids' AS attachments, r.event_seq,
            r.config#>>'{agent,run_system_prompt}' AS skill_prompt,
            (SELECT e.created_at FROM runtime_events e WHERE e.run_id=r.id ORDER BY e.seq DESC LIMIT 1) AS latest
        FROM runtime_runs r
        LEFT JOIN agents a ON a.id::text=r.config#>>'{agent,id}' AND a.tenant_id=r.tenant_id
            AND a.business_id=r.business_id AND a.workspace_id=r.workspace_id
        WHERE r.tenant_id=:tenant AND r.business_id=:business AND r.workspace_id=:workspace
        AND r.authorization_owner_id=:owner
        AND (r.id=:root OR r.config#>>'{lineage,parent_run_id}'=:parent)
        ORDER BY (r.id=:root) DESC,r.created_at,r.id
    """,
        root=root["id"],
        parent=str(root["id"]),
        **params,
    )
    if not rows or rows[0]["id"] != root["id"]:
        raise HTTPException(404, "run_not_found")
    if "team.task.read" not in permissions and any(
        (r["lineage"] or {}).get("team_task_id") for r in rows
    ):
        raise HTTPException(403, "team_task_access_required")
    nodes = {}
    for row in rows:
        line = row.get("lineage") or {}
        nodes[row["id"]] = {
            **{
                k: row[k]
                for k in ("id", "status", "created_at", "started_at", "finished_at", "event_seq")
            },
            "name": safe(row["name"], 160),
            "engine": safe(row["engine"], 48),
            "version": safe(row["version"], 16),
            "error": safe(row["error_code"], 100),
            "waiting": row["phase"] in {"waiting", "summarizing"},
            "parent_id": line.get("parent_run_id"),
            "role": line.get("invocation"),
            "team": line.get("team_task_id"),
            "input": safe(row["input"]),
            "output": safe(row["output"]),
            "truncated": any(len(row[k] or "") > 16000 for k in ("input", "output")),
            "attachment_count": len(row["attachments"] or []),
            "demo": False,
            "activity": [],
            "plan": [],
            "resources": [],
            "last_event": row["latest"] or row["started_at"] or row["created_at"],
        }
    ids = list(nodes)
    if "runtime.run" in permissions:
        for control in await controls_for_runs(c, ids):
            nodes[control["run_id"]].setdefault("controls", []).append(dict(control))
    teams = await many(
        c,
        """
        SELECT t.id,g.name,t.content,COALESCE(t.plan->>'mode','single') AS mode,coalesce(t.delivered_output,r.output) AS delivered_output
        FROM ai_team_tasks t JOIN ai_teams g ON g.id=t.team_id
        LEFT JOIN runtime_runs r ON r.id=t.run_id AND r.id=ANY(CAST(:ids AS uuid[]))
        WHERE g.tenant_id=:tenant AND g.business_id=:business AND g.workspace_id=:workspace
        AND t.created_by=:actor AND t.id=ANY(CAST(:tasks AS uuid[]))
    """,
        ids=ids,
        tasks=[UUID(n["team"]) for n in nodes.values() if n["team"]],
        actor="enterprise:" + str(params["owner"]),
        **params,
    )
    # Keep the latest plan even after its update leaves the activity window.
    activity = await many(
        c,
        """
        SELECT r.id,e.seq,e.created_at,e.type,e.data->'item' AS item,e.data->'usage' AS usage
        FROM unnest(CAST(:ids AS uuid[])) AS r(id)
        CROSS JOIN LATERAL (
            (SELECT seq, created_at, type, data
            FROM runtime_events WHERE run_id=r.id AND type IN (
                'codex.item.started','codex.item.updated','codex.item.completed',
                'codex.turn.started','codex.turn.completed','codex.turn.failed','codex.turn.interrupted',
                'codex.message.completed','model.started','model.completed',
                'tool.started','tool.completed','knowledge.retrieved')
            ORDER BY seq DESC LIMIT 30)
            UNION ALL
            (SELECT seq, created_at, type, data FROM runtime_events
             WHERE run_id=r.id AND type IN ('codex.item.started','codex.item.updated','codex.item.completed')
               AND data#>>'{item,type}'='todo_list' AND jsonb_typeof(data#>'{item,items}')='array'
             ORDER BY seq DESC LIMIT 1)
        ) e ORDER BY r.id,e.seq
        """,
        ids=ids,
    )
    for event in activity:
        category, phase = event["type"].removeprefix("codex.").rsplit(".", 1)
        node = nodes[event["id"]]
        item = event["item"] if isinstance(event["item"], dict) else {}
        if category == "item" and item.get("type") in (
            "command_execution",
            "file_change",
            "mcp_tool_call",
            "web_search",
            "reasoning",
            "todo_list",
            "agent_message",
            "error",
        ):
            category = item["type"]
        if node["activity"] and node["activity"][-1]["seq"] == event["seq"]:
            continue
        detail = activity_details(item) if category == item.get("type") else {}
        if category == "todo_list" and "items" in detail:
            node["plan"] = [
                {"step": safe(step["step"], 120), "status": step["status"]}
                for step in detail.pop("items")
            ]
        if category == "turn" and isinstance(event["usage"], dict):
            total = event["usage"].get("total_tokens")
            if type(total) is int and 0 <= total < 2**53:
                node["tokens"] = total
        if detail.get("status") in ("failed", "declined") or category == "error":
            phase = "failed"
        if category == "command_execution" and detail.get("exit_code", 0) != 0:
            phase = "failed"
        node["activity"].append(
            {
                "seq": event["seq"],
                "at": event["created_at"],
                "kind": category,
                "phase": phase,
                **detail,
            }
        )
        node["activity"] = node["activity"][-30:]
    events = await many(
        c,
        """
        SELECT run_id,seq,type,created_at,
            jsonb_build_object(
                'demo',data->'demo','name',data->'name','call_id',data->'call_id',
                'ok',data->'ok','execution_status',data->'execution_status',
                'duration_ms',data->'duration_ms','result_chars',data->'result_chars',
                'query',data->'query',
                'sources',(SELECT jsonb_agg(jsonb_build_object('document_id',hit.item->'document_id')) FROM jsonb_array_elements(
                    CASE WHEN jsonb_typeof(data->'sources')='array'
                    THEN data->'sources' ELSE '[]'::jsonb END
                ) AS hit(item))
            ) AS data FROM runtime_events
        WHERE run_id=ANY(CAST(:ids AS uuid[]))
        AND type IN ('model.started','model.completed','knowledge.retrieved',
            'tool.started','tool.completed','codex.turn.started','run.failed','run.completed')
        ORDER BY run_id,seq
    """,
        ids=ids,
    )
    await resources(c, params, rows, events, nodes, permissions=permissions)
    delivery = diagnose(nodes, rows, events, timeout_seconds)
    return {
        "delivery": delivery,
        "trace_id": root["id"],
        "nodes": list(nodes.values()),
        "teams": [
            {
                "id": t["id"],
                "name": safe(t["name"], 160),
                "input": safe(t["content"]),
                "output": safe(t["delivered_output"]),
                "mode": t["mode"],
            }
            for t in teams
        ],
    }
