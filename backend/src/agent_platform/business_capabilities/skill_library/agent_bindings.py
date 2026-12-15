"""Pinned instruction skills. Binding never provisions dependencies or tools."""

from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection

    from agent_platform.business_capabilities.agent_config.config_models import AgentConfig

from agent_platform.core_platform.platform_services.persistence.store import DomainError, many

ELIGIBLE = """
    s.status='published' AND v.version <= s.published_version
    AND v.package_id IS NULL
    AND coalesce(v.definition #>> '{runtime,confirmation_required}', 'false')='false'
    AND coalesce(v.definition->>'type','instruction')='instruction'
    AND coalesce(v.definition->>'trigger','agent_auto')='agent_auto'
    AND length(trim(v.definition->>'instructions')) > 0
"""
VERSION_JOIN = """
    JOIN skill_versions v ON v.skill_id=s.id AND v.tenant_id=s.tenant_id
      AND v.business_id=s.business_id AND v.workspace_id=s.workspace_id
"""


async def employee_prompt(
    conn: "AsyncConnection", tenant: str, aid: UUID, config: "AgentConfig"
) -> str:
    """Use the employee scope even in background jobs with no request context."""
    prompt = config.system_prompt
    if not config.skill_refs:
        return prompt
    rows = await many(
        conn,
        """SELECT s.id,v.version,s.skill_key,v.definition->>'instructions' AS instructions
        FROM skills s JOIN agents a ON a.tenant_id=s.tenant_id
          AND a.business_id=s.business_id AND a.workspace_id=s.workspace_id """
        + VERSION_JOIN
        + """ WHERE a.id=:aid AND a.tenant_id=:tenant
          AND s.id=ANY(CAST(:ids AS uuid[])) AND v.version=ANY(CAST(:versions AS integer[]))
          AND """
        + ELIGIBLE
        + " ORDER BY s.id FOR SHARE OF s",
        aid=aid,
        tenant=tenant,
        ids=[r.id for r in config.skill_refs],
        versions=[r.version for r in config.skill_refs],
    )
    lookup = {(r["id"], r["version"]): r for r in rows}
    for ref in config.skill_refs:
        row = lookup.get((ref.id, ref.version))
        if not row:
            raise DomainError("agent_skill_unavailable", 409)
        prompt += f"\n\n[Skill {row['skill_key']} v{ref.version}]\n{row['instructions']}"
    if len(prompt) > 16000:
        raise DomainError("agent_skill_prompt_too_long", 422)
    return prompt
