"""One inbound turn has exactly one executor. No recursive team dispatch."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.core_platform.platform_services.persistence.store import DomainError, one

from .models import ReceptionPolicy
from .runtime import ApplicationRuntimeContext


def select_member(
    policy: ReceptionPolicy, message: str, primary: UUID, now: datetime, turns: int
) -> UUID | None:
    hour = (now + timedelta(minutes=policy.utc_offset)).hour
    start, end = policy.start_hour, policy.end_hour
    open_now = start <= hour < end if start < end else hour >= start or hour < end
    text = message.casefold()
    if (
        not open_now
        or (policy.max_turns and turns >= policy.max_turns)
        or any(w.casefold() in text for w in policy.handoff_words)
    ):
        return None
    return next((r.agent_id for r in policy.routes if r.keyword.casefold() in text), primary)


async def route_turn(
    conn: AsyncConnection,
    tenant: str,
    cid: UUID,
    message: str,
    context: ApplicationRuntimeContext,
    agents: Any,
) -> ApplicationRuntimeContext | None:
    policy = ReceptionPolicy.model_validate(context.reception)
    turns = 0
    if policy.max_turns:
        count = await one(
            conn,
            """SELECT count(*) AS n FROM runtime_runs r WHERE r.conversation_id=:cid
            AND r.created_at>COALESCE((SELECT max(h.closed_at) FROM handoffs h
                WHERE h.conversation_id=:cid),'-infinity')""",
            cid=cid,
        )
        turns = count["n"]
    aid = select_member(policy, message, context.agent_id, datetime.now(UTC), turns)
    if aid is None:
        return None
    if not policy.team_id:
        return context
    team = context.team or {}
    if team.get("id") != str(policy.team_id):
        return None
    version = next((m["version"] for m in team["members"] if m["id"] == str(aid)), None)
    if not version or not await one(
        conn,
        """SELECT a.id FROM agents a
        JOIN ai_team_members m ON m.agent_id=a.id AND m.tenant_id=a.tenant_id
        JOIN ai_teams t ON t.id=m.team_id AND t.tenant_id=a.tenant_id
        WHERE t.id=:team AND a.id=:aid AND a.tenant_id=:tenant
        AND a.business_id=:business AND a.workspace_id=:workspace
        AND t.business_id=a.business_id AND t.workspace_id=a.workspace_id
        AND a.work_enabled AND NOT a.archived FOR SHARE OF a,m""",
        team=policy.team_id,
        aid=aid,
        tenant=tenant,
        business=context.business_id,
        workspace=context.workspace_id,
    ):
        return None
    if aid == context.agent_id:
        return context
    try:
        snap = await agents.snapshot(tenant, aid, conn, version)
    except DomainError:
        return None
    return replace(context, agent_snapshot=snap)
