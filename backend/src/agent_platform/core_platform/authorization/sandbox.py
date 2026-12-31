"""Rebuild authority from the live runtime row, never from sandbox headers."""

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

from .assistant import run_allowed
from .bindings import has_live_action, restore_binding


async def live_run(conn: AsyncConnection, scope: dict) -> bool:
    row = await one(
        conn,
        """
        SELECT * FROM runtime_runs WHERE id=:run AND tenant_id=:tenant
        AND lease_epoch=:epoch AND status='running' AND NOT cancel_requested AND lease_until>clock_timestamp()
    """,
        run=scope["run_id"],
        epoch=scope["runtime_epoch"],
        tenant=scope["tenant_id"],
    )
    if not row:
        return False
    try:
        binding = restore_binding(row)
    except DomainError:
        return False
    config = row["config"]
    agent = (config.get("agent") or {}).get("config") or {}
    profile = agent.get("codex") or {}
    return (
        binding.principal_id == scope["actor"]
        and binding.business_id == scope["business_id"]
        and binding.workspace_id == scope["workspace_id"]
        and not config.get("simulation")
        and not config.get("replay")
        and (agent.get("engine") or {}).get("engine_id") == "codex"
        and profile.get("model_profile_id") == str(scope["profile_id"])
        and profile.get("model_profile_version") == scope["profile_version"]
        and set(scope["tools"]).issubset(agent.get("tool_names") or ())
        and (not scope["tools"] or await has_live_action(conn, binding, "tool.invoke"))
        and await run_allowed(conn, binding, row)
    )


async def publication_allowed(conn: AsyncConnection, row: dict) -> bool:
    """Called with the attempt locked, even if the sandbox never calls either API again."""
    grant = await one(
        conn,
        """
        SELECT profile_id,profile_version,tools,expires_at,handle,epoch,runtime_epoch
        FROM codex_gateway_grants WHERE correlation_id=:id
    """,
        id=row["correlation_id"],
    )
    if not grant:
        return True
    return bool(
        grant["epoch"] == row["epoch"]
        and grant["handle"] == row["handle"]
        and await live_run(conn, row | grant)
        and await one(
            conn,
            "SELECT 1 WHERE clock_timestamp()<:until",
            until=min(grant["expires_at"], row["lease_until"], row["deadline"]),
        )
    )
