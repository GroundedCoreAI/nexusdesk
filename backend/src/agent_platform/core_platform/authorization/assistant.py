"""Authorization requirements derived from the server-owned run snapshot."""

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.bindings import RunBinding, live_actions
from agent_platform.core_platform.platform_services.persistence.store import one


def resource_actions(config):
    required = {"runtime.run"}
    if config.get("skill_refs"):
        required.add("skill.read")
    if config.get("knowledge_base_ids"):
        required.add("knowledge.read")
    for name in config.get("tool_names", ()):
        if name == "ticket_lookup":
            required.add("ticket.read")
        elif name == "knowledge_search":
            required.add("knowledge.read")
        elif name == "memory_search":
            required.add("memory.browse")
        else:
            required.add("tool.invoke")
    return required


def assistant_run(row):
    snapshot = row.get("config") or {}
    lineage = snapshot.get("lineage") or {}
    agent = (snapshot.get("agent") or {}).get("config") or {}
    return (
        agent.get("resource_mode") == "global"
        or lineage.get("entry_point") == "workspace_assistant"
        or bool(
            lineage.get("parent_run_id")
            and lineage.get("entry_point") in {"workspace_employee", "console"}
        )
    )


async def run_allowed(conn: AsyncConnection, binding: RunBinding, row) -> bool:
    snapshot = row.get("config") or {}
    agent = (snapshot.get("agent") or {}).get("config") or {}
    lineage = snapshot.get("lineage") or {}
    actions = await live_actions(conn, binding)
    if binding.required_action not in actions:
        return False
    if not assistant_run(row):
        return True
    required = resource_actions(agent)
    if lineage.get("invocation") == "delegation":
        required.add("agent.read")
    if lineage.get("team_id"):
        required.update(("team.read", "team.task.submit"))
    if not required.issubset(actions):
        return False
    revision = await one(
        conn,
        "SELECT revision FROM tenant_authorization_revisions WHERE tenant_id=:t",
        t=binding.tenant_id,
    )
    return (revision or {}).get("revision", 0) == binding.authorization_revision
