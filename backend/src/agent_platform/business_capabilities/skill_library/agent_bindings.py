"""Pinned employee skills. Binding never provisions dependencies or tools."""

from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncConnection

    from agent_platform.business_capabilities.agent_config.config_models import AgentConfig

from agent_platform.core_platform.platform_services.persistence.store import DomainError, many


class SkillEngine(StrEnum):
    REACT = "react"
    CODEX_CLI = "codex_cli"
    CODEX_APP_SERVER = "codex_app_server"

    @property
    def supports_packages(self) -> bool:
        return self is SkillEngine.CODEX_CLI

    @classmethod
    def for_employee(cls, config: "AgentConfig") -> "SkillEngine":
        if config.engine.engine_id == "codex":
            if (
                config.engine.protocol_id == "cli_exec"
                and config.codex
                and config.codex.protocol.value == "cli_exec"
            ):
                return cls.CODEX_CLI
            return cls.CODEX_APP_SERVER
        return cls.REACT


ELIGIBLE = """
    s.status='published' AND v.version <= s.published_version
    AND coalesce(v.definition #>> '{runtime,confirmation_required}', 'false')='false'
    AND coalesce(v.definition->>'type','instruction')='instruction'
    AND coalesce(v.definition->>'trigger','agent_auto')='agent_auto'
    AND length(trim(v.definition->>'instructions')) > 0
"""
VERSION_JOIN = """
    JOIN skill_versions v ON v.skill_id=s.id AND v.tenant_id=s.tenant_id
      AND v.business_id=s.business_id AND v.workspace_id=s.workspace_id
"""


PACKAGE_JOIN = """
    LEFT JOIN skill_packages pkg ON pkg.id=v.package_id AND pkg.skill_id=s.id
      AND pkg.tenant_id=s.tenant_id AND pkg.business_id=s.business_id
      AND pkg.workspace_id=s.workspace_id
"""


async def resolve_skill_refs(
    conn: "AsyncConnection", tenant: str, aid: UUID, config: "AgentConfig"
) -> list[dict]:
    """Use the employee scope even in background jobs with no request context."""
    if not config.skill_refs:
        return []
    rows = await many(
        conn,
        """SELECT s.id,v.version,v.package_id,pkg.entrypoint,pkg.digest,s.skill_key,v.definition->>'instructions' AS instructions
        FROM skills s JOIN agents a ON a.tenant_id=s.tenant_id
          AND a.business_id=s.business_id AND a.workspace_id=s.workspace_id """
        + VERSION_JOIN
        + PACKAGE_JOIN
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
    engine = SkillEngine.for_employee(config)
    resolved = []
    for ref in config.skill_refs:
        row = lookup.get((ref.id, ref.version))
        if not row:
            raise DomainError("agent_skill_unavailable", 409)
        if (
            row["package_id"] is not None
            and not engine.supports_packages
            and (
                engine != SkillEngine.REACT
                or row["entrypoint"] != "scripts/main.py"
                or any(item["package_id"] for item in resolved)
            )
        ):
            raise DomainError("agent_skill_engine_incompatible", 409)
        resolved.append(row)
    return resolved


def instruction_prompt(prompt: str, rows: list[dict]) -> str:
    for row in rows:
        if row["package_id"] is not None:
            continue
        prompt += f"\n\n[Skill {row['skill_key']} v{row['version']}]\n{row['instructions']}"
    if len(prompt) > 16000:
        raise DomainError("agent_skill_prompt_too_long", 422)
    return prompt


async def validate_skill_bindings(
    conn: "AsyncConnection", tenant: str, aid: UUID, config: "AgentConfig"
) -> None:
    rows = await resolve_skill_refs(conn, tenant, aid, config)
    instruction_prompt(config.system_prompt, rows)


async def employee_prompt(
    conn: "AsyncConnection", tenant: str, aid: UUID, config: "AgentConfig"
) -> str:
    rows = await resolve_skill_refs(conn, tenant, aid, config)
    return instruction_prompt(config.system_prompt, rows)
