"""Server-side invocation context. Never used as an authorization grant."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.authorization.bindings import RunIdentity
from agent_platform.core_platform.platform_services.persistence.store import DomainError


@dataclass(frozen=True)
class RunOrigin:
    entry_point: Literal[
        "team", "workspace_employee", "workspace_assistant", "open_api", "customer_service"
    ]
    invocation: Literal[
        "direct", "team_member", "team_summary", "delegation", "assistant_summary"
    ] = "direct"
    team_id: UUID | None = None
    team_task_id: UUID | None = None
    parent_run_id: UUID | None = None


async def build_lineage(
    conn: AsyncConnection,
    run_id: UUID,
    channel: str | None,
    identity: RunIdentity | None,
    origin: RunOrigin | None,
) -> dict:
    entry = {
        "workspace": "workspace_employee",
        "console": "console",
        "application": "customer_service",
        "api": "open_api",
    }.get(channel or "", "runtime")
    data = {
        "entry_point": origin.entry_point if origin else entry,
        "invocation": origin.invocation if origin else "direct",
        "root_run_id": str(run_id),
        "parent_run_id": None,
        "caller_agent_id": None,
        "depth": 0,
    }
    if not origin:
        return data
    if origin.parent_run_id or origin.invocation in {"delegation", "assistant_summary"}:
        if not identity or not origin.parent_run_id:
            raise DomainError("IDENTITY_MISMATCH", 403)
        parent = (
            await conn.execute(
                text("""SELECT config FROM runtime_runs WHERE id=:parent
            AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
            AND authorization_owner_id=:owner AND status='running' AND NOT cancel_requested"""),
                {
                    "parent": origin.parent_run_id,
                    "tenant": identity.tenant_id,
                    "business": identity.business_id,
                    "workspace": identity.workspace_id,
                    "owner": identity.principal_id,
                },
            )
        ).scalar_one_or_none()
        prior = (parent or {}).get("lineage") or {}
        workspace_global = (parent or {}).get("agent", {}).get("config", {}).get(
            "resource_mode"
        ) == "global" and (
            prior.get("entry_point") in {"workspace_employee", "console"}
            or parent.get("assistant_profile")
        )
        if prior.get("depth") != 0 or (
            prior.get("entry_point") != "workspace_assistant" and not workspace_global
        ):
            raise DomainError("IDENTITY_MISMATCH", 403)
        data.update(
            entry_point=prior["entry_point"],
            root_run_id=prior["root_run_id"],
            parent_run_id=str(origin.parent_run_id),
            caller_agent_id=parent["agent"]["id"],
            depth=1,
        )
    if origin.team_id and origin.team_task_id:
        data.update(team_id=str(origin.team_id), team_task_id=str(origin.team_task_id))
    return data
