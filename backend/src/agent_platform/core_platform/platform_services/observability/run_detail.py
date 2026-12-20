"""Project diagnostic metadata without exposing run configuration or provider payloads."""

TOKEN_FIELDS = (
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "cached_input_tokens",
    "cache_write_input_tokens",
    "reasoning_output_tokens",
)


def tokens(usage: dict | None) -> dict:
    result = {
        key: value
        for key, value in (usage or {}).items()
        if key in TOKEN_FIELDS and type(value) is int and value >= 0
    }
    if "input_tokens" in result and "output_tokens" in result:
        result.setdefault("total_tokens", result["input_tokens"] + result["output_tokens"])
    return result


def run_metadata(run: dict, usage: dict | None) -> dict:
    agent = (run.get("config") or {}).get("agent") or {}
    config = agent.get("config") or {}
    engine = config.get("engine") or {}
    lineage = (run.get("config") or {}).get("lineage") or {
        "entry_point": "unknown",
        "root_run_id": str(run.get("id")),
    }
    return {
        **(
            {
                "delegation_phase": run["config"]["delegation_phase"],
                "delegation_count": len(run["config"].get("delegations", [])),
            }
            if (run.get("config") or {}).get("delegation_phase")
            else {}
        ),
        "lineage": {
            k: lineage[k]
            for k in (
                "entry_point",
                "invocation",
                "root_run_id",
                "parent_run_id",
                "caller_agent_id",
                "depth",
                "team_id",
                "team_task_id",
            )
            if k in lineage
        },
        **{
            key: run.get(key)
            for key in (
                "id",
                "conversation_id",
                "status",
                "error_code",
                "created_at",
                "started_at",
                "finished_at",
            )
        },
        "engine": engine.get("engine_id"),
        "protocol": engine.get("protocol_id"),
        "agent_version": agent.get("version"),
        "has_prompt": bool(config.get("system_prompt")) if "system_prompt" in config else None,
        "skills": [
            {"id": ref["id"], "version": ref["version"]} for ref in config.get("skill_refs") or []
        ]
        if "skill_refs" in config
        else None,
        "usage": tokens(usage),
    }
