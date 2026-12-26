"""Project allowed resource metadata for already owner-checked runs."""

from collections import Counter
from uuid import UUID

from agent_platform.core_platform.platform_services.persistence.store import many

from .trace_safety import safe


def _uuid(value):
    try:
        return UUID(str(value))
    except ValueError:
        return None


def _count(value):
    return value if type(value) is int and value >= 0 else None


async def _models(c, params, nodes, permissions):
    # Attempt rows identify the actual fallback model. Resolve demo protocol only
    # from the immutable route used for this attempt, never the current profile.
    models = await many(
        c,
        """
        SELECT g.run_id,g.operation,a.model_name,a.status,a.duration_ms,
          EXISTS (
            SELECT 1 FROM jsonb_array_elements(v.snapshot->'routes') route
            WHERE route->>'model_id'=a.model_id::text
              AND route->>'connection_id'=a.connection_id::text
              AND route#>>'{connection,protocol}'='demo'
          ) AS demo
        FROM gateway_calls g JOIN gateway_attempts a ON a.call_id=g.id
        LEFT JOIN gateway_profile_versions v
          ON v.profile_id=g.profile_id AND v.version=g.profile_version
        WHERE g.run_id=ANY(CAST(:ids AS uuid[])) AND g.tenant_id=:tenant
        ORDER BY a.created_at,a.id
    """,
        ids=list(nodes),
        **params,
    )
    for model in models:
        node = nodes[model["run_id"]]
        if model["demo"] and model["operation"] == "chat" and model["status"] == "completed":
            node["demo"] = True
        node["resources"].append(
            {
                "kind": "model",
                "name": safe(model["model_name"], 160) if "model.read" in permissions else None,
                "action": safe(model["operation"], 48),
                "duration": model["duration_ms"],
                "status": model["status"],
            }
        )


async def _skills(c, params, rows, nodes):
    refs = [(row, ref) for row in rows for ref in row["skills"] or [] if isinstance(ref, dict)]
    if not refs:
        return
    skills = {
        s["id"]: s
        for s in await many(
            c,
            """
        SELECT id,name,skill_key FROM skills WHERE tenant_id=:tenant AND business_id=:business
        AND workspace_id=:workspace AND id=ANY(CAST(:skills AS uuid[]))
    """,
            skills=[_uuid(ref.get("id")) for _, ref in refs],
            **params,
        )
    }
    for row, ref in refs:
        skill = skills.get(_uuid(ref.get("id")))
        version = _count(ref.get("version"))
        if not skill or not version:
            continue
        # Only the instruction builder's exact versioned section is evidence
        # of injection. Bound packages are not proof the CLI used a Skill.
        marker = f"\n\n[Skill {skill['skill_key']} v{version}]\n"
        injected = marker in (row.get("skill_prompt") or "")
        nodes[row["id"]]["resources"].append(
            {
                "kind": "skill",
                "name": safe(skill["name"], 160),
                "version": version,
                "status": "injected" if injected else "configured",
            }
        )


async def _libraries(c, params, events):
    docs = {
        _uuid(s.get("document_id"))
        for e in events
        if e["type"] == "knowledge.retrieved"
        for s in (e["data"] or {}).get("sources") or []
        if isinstance(s, dict)
    }
    docs.discard(None)
    if not docs:
        return {}
    # Live ACL-enrolled libraries require a separate retrieval decision.
    # Do not expose their names or chunks through the execution trace.
    hits = await many(
        c,
        """
        SELECT d.id,k.id AS kb_id,k.name FROM knowledge_documents d
        JOIN knowledge_bases k ON k.id=d.kb_id AND k.tenant_id=d.tenant_id
            AND k.business_id=d.business_id AND k.workspace_id=d.workspace_id
        WHERE d.id=ANY(CAST(:docs AS uuid[])) AND d.enabled AND k.enabled
            AND k.tenant_id=:tenant AND k.business_id=:business AND k.workspace_id=:workspace
            AND NOT EXISTS (SELECT 1 FROM knowledge_acl_enrollments a WHERE a.kb_id=k.id)
    """,
        docs=list(docs),
        **params,
    )
    return {d["id"]: (d["kb_id"], d["name"]) for d in hits}


def _events(events, nodes, libraries, permissions):
    calls = {}
    for event in events:
        node = nodes[event["run_id"]]
        data = event["data"] or {}
        kind = event["type"]
        if kind == "model.started" and data.get("demo") is True:
            node["demo"] = True
        elif kind in {"tool.started", "tool.completed"}:
            name = safe(data.get("name"), 140) if "tool.read" in permissions else None
            call_id = data.get("call_id")
            key = (event["run_id"], call_id if isinstance(call_id, str) else name)
            if kind == "tool.started" or key not in calls:
                calls[key] = {"kind": "tool", "name": name, "status": "running"}
                node["resources"].append(calls[key])
            if kind == "tool.completed":
                status = data.get("execution_status")
                if status not in ("cancelled", "requires_confirmation"):
                    status = "completed" if data.get("ok") is True else "failed"
                calls.pop(key).update(
                    status=status,
                    duration=_count(data.get("duration_ms")),
                    size=_count(data.get("result_chars")),
                )
        elif kind == "knowledge.retrieved" and "knowledge.read" in permissions:
            sources = data.get("sources") or []
            hits = Counter(
                libraries.get(_uuid(s.get("document_id"))) for s in sources if isinstance(s, dict)
            )
            if not sources:
                hits[None] = 0
            for kb, count in hits.items():
                if kb is None and sources:
                    continue
                node["resources"].append(
                    {
                        "kind": "knowledge",
                        "name": safe(kb[1], 160) if kb else None,
                        "hits": count,
                        "query": safe(data.get("query"), 500),
                        "status": "completed",
                    }
                )
    for (run_id, _), tool in calls.items():
        if nodes[run_id]["status"] in ("cancelled", "failed", "completed"):
            tool["status"] = "unknown"


async def resources(c, params, rows, events, nodes, *, permissions=frozenset()):
    ids = list(nodes)
    if any(row["attachments"] for row in rows):
        for row in await many(
            c,
            """
            SELECT b.run_id,a.name FROM workspace_attachment_bindings b
            JOIN workspace_attachments a ON a.id=b.attachment_id
            WHERE b.run_id=ANY(CAST(:ids AS uuid[])) AND a.tenant_id=:tenant AND a.business_id=:business
            AND a.workspace_id=:workspace AND a.principal_id=:principal AND a.status='ready'
            AND (a.expires_at IS NULL OR a.expires_at>now()) ORDER BY a.id
        """,
            ids=ids,
            principal=str(params["owner"]),
            **params,
        ):
            nodes[row["run_id"]]["resources"].append(
                {"kind": "attachment", "name": safe(row["name"], 200), "status": "bound"}
            )
    if "skill.read" in permissions:
        await _skills(c, params, rows, nodes)
    await _models(c, params, nodes, permissions)
    if "tool.read" in permissions:
        for tool in await many(
            c,
            """
            SELECT t.run_id,t.tool_name,t.duration_ms,t.status,k.name FROM tool_calls t
            JOIN registered_tools r ON r.name=t.tool_name AND r.tenant_id=t.tenant_id
            JOIN tool_collections k ON k.id=r.collection_id AND k.tenant_id=t.tenant_id
            WHERE t.run_id=ANY(CAST(:ids AS uuid[])) AND t.tenant_id=:tenant
            AND t.adapter_type='http' ORDER BY t.created_at,t.id
        """,
            ids=ids,
            **params,
        ):
            nodes[tool["run_id"]]["resources"].append(
                {
                    "kind": "connector",
                    "name": safe(tool["name"], 160),
                    "action": safe(tool["tool_name"], 120),
                    "duration": tool["duration_ms"],
                    "status": "completed" if tool["status"] == "succeeded" else tool["status"],
                }
            )
    libraries = await _libraries(c, params, events) if "knowledge.read" in permissions else {}
    _events(events, nodes, libraries, permissions)
