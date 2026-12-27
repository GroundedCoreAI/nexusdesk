"""Resolve a bounded, run-local selection. No changes to the employee draft."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.business_capabilities.knowledge.acl_directory import AclDirectory
from agent_platform.business_capabilities.knowledge.acl_legacy import LEGACY_LIBRARY
from agent_platform.business_capabilities.knowledge.acl_reads import AclReads
from agent_platform.business_capabilities.skill_library.agent_bindings import (
    ELIGIBLE,
    VERSION_JOIN,
    SkillEngine,
)
from agent_platform.core_platform.authorization.bindings import RunIdentity, live_actions
from agent_platform.core_platform.authorization.repository import GrantRepository, connector_allowed
from agent_platform.core_platform.authorization.resources import QUERY_RESOURCES
from agent_platform.core_platform.platform_services.persistence.store import DomainError, many
from agent_platform.core_platform.tool_gateway.registry import (
    PUBLISHED_DATABASE_TOOLS,
    ToolRegistry,
)
from agent_platform.extension_contracts import BusinessScope

from .config_models import AgentConfig, SkillRef
from .teams import execution_protocol


def publication_config(config: AgentConfig) -> AgentConfig:
    if config.resource_mode != "global":
        return config
    return config.model_copy(
        update={
            "skill_refs": [],
            "knowledge_base_ids": [],
            "knowledge_strategies": {},
            "tool_names": [],
        }
    )


async def query_allowed(conn, identity, actions, capability, name):
    resource = QUERY_RESOURCES[capability, name]
    if not resource.enabled or resource.permission not in actions:
        return False
    decision = await GrantRepository(conn.engine).evaluate_exact(
        identity,
        resource.resource_id,
        resource.version,
        "TOOL",
        "INVOKE",
        conn,
        connector=resource.connector_resource,
    )
    return (
        decision.scope
        == (identity.principal_id, identity.tenant_id, identity.business_id, identity.workspace_id)
        and decision.resource_enabled
        and decision.allowed
        and (decision.connector is None or decision.connector.allowed)
    )


async def resolve_resources(
    conn: AsyncConnection,
    scope: BusinessScope,
    config: AgentConfig,
    tools: ToolRegistry,
    query: str,
    identity: RunIdentity | None,
) -> AgentConfig:
    """Prefer names explicitly mentioned by the user, then most recent resources."""
    if not identity or any(getattr(identity, k) != v for k, v in scope.model_dump().items()):
        raise DomainError("IDENTITY_MISMATCH", 403)
    actions = await live_actions(conn, identity)
    if not {"runtime.run", identity.required_action}.issubset(actions):
        raise DomainError("IAM_DENY", 403)
    params = {**scope.model_dump(), "query": query[:8000]}
    rows = (
        await many(
            conn,
            """SELECT s.id, v.version, v.package_id,
            length(v.definition->>'instructions') AS size,s.skill_key
        FROM skills s """
            + VERSION_JOIN
            + """
        WHERE s.tenant_id=:tenant_id AND s.business_id=:business_id AND s.workspace_id=:workspace_id
        AND v.version=s.published_version AND (v.package_id IS NULL OR :packages) AND """
            + ELIGIBLE
            + """
        ORDER BY (strpos(lower(:query),lower(s.skill_key))>0 OR strpos(lower(:query),lower(s.name))>0) DESC,
          s.updated_at DESC,s.id LIMIT 100""",
            packages=SkillEngine.for_employee(config).supports_packages,
            **params,
        )
        if "skill.read" in actions
        else []
    )
    remaining = 16000 - len(config.system_prompt)
    refs = []
    for row in rows:
        size = (
            0
            if row["package_id"]
            else row["size"] + len(f"\n\n[Skill {row['skill_key']} v{row['version']}]\n")
        )
        if size > remaining:
            continue
        refs.append(SkillRef(id=row["id"], version=row["version"]))
        remaining -= size
        if len(refs) == 10:
            break
    libraries = []
    if await query_allowed(conn, identity, actions, "knowledge", "knowledge_search"):
        activation = tools.settings.knowledge_directory_scope
        directory = AclDirectory(conn.engine, activation) if activation else None
        choices = await AclReads(conn.engine, "enforce", directory).visible_libraries(
            conn, scope, UUID(identity.principal_id), "knowledge.browse" in actions
        )
        candidates = await many(
            conn,
            """SELECT k.id, e.kb_id IS NOT NULL AS protected FROM knowledge_bases k
            LEFT JOIN knowledge_acl_enrollments e ON e.kb_id=k.id AND e.tenant_id=k.tenant_id
            AND e.business_id=k.business_id AND e.workspace_id=k.workspace_id
            WHERE k.id=ANY(CAST(:ids AS uuid[])) AND k.tenant_id=:tenant_id
            AND k.business_id=:business_id AND k.workspace_id=:workspace_id
            AND (e.kb_id IS NOT NULL OR (true """
            + LEGACY_LIBRARY
            + """))
            ORDER BY (strpos(lower(:query),lower(k.name))>0) DESC,k.created_at DESC,k.id""",
            ids=[x["id"] for x in choices],
            **params,
        )
        # Protected and legacy libraries require different retrieval harnesses.
        supported = [
            x
            for x in candidates
            if not x["protected"]
            or config.engine.engine_id == "react"
            and config.engine.protocol_id == "native"
        ]
        libraries = [x for x in supported if x["protected"] == supported[0]["protected"]][:20]
    # Registered connector definitions are tenant scoped in the existing registry.
    connectors = (
        await many(
            conn,
            "SELECT t.id,t.published_version,t.name "
            + PUBLISHED_DATABASE_TOOLS
            + """
        AND t.tenant_id=:tenant_id AND (g.id IS NULL OR g.tenant_id=:tenant_id)
        AND coalesce(v.spec->>'method','GET')='GET'
        ORDER BY (strpos(lower(:query),lower(t.name))>0) DESC,t.updated_at DESC,t.id LIMIT 30""",
            tenant_id=scope.tenant_id,
            query=params["query"],
        )
        if "tool.invoke" in actions
        else []
    )
    names = ["knowledge_search"] if libraries else []
    if await query_allowed(conn, identity, actions, "customer-service", "ticket_lookup"):
        names.append("ticket_lookup")
    for row in connectors:
        if row["name"] not in tools.local_tool_names() and await connector_allowed(
            conn, identity, row["id"], row["published_version"]
        ):
            names.append(row["name"])
    return config.model_copy(
        update={
            "skill_refs": refs,
            "tool_names": names[:30],
            "knowledge_base_ids": [row["id"] for row in libraries],
        }
    )


async def collaboration_candidates(
    conn: AsyncConnection, scope: BusinessScope, caller: UUID, query: str
) -> dict:
    """On-demand directory for delegation. Never include it in the model prompt."""
    params = {**scope.model_dump(), "caller": caller, "query": query.strip()[:128]}
    agents = await many(
        conn,
        """SELECT a.id,a.name,left(a.description,300) AS description,a.published_version,
        v.config #>> '{engine,protocol_id}' AS protocol FROM agents a
        JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
        WHERE a.tenant_id=:tenant_id AND a.business_id=:business_id AND a.workspace_id=:workspace_id
        AND a.id<>:caller AND NOT a.archived AND a.work_enabled
        AND strpos(lower(concat_ws(' ',a.name,a.description)),lower(:query))>0 ORDER BY a.name,a.id LIMIT 30""",
        **params,
    )
    teams = await many(
        conn,
        """SELECT t.id,t.name,left(t.description,300) AS description,v.config FROM ai_teams t JOIN agents a
        ON a.id=t.default_agent_id AND a.tenant_id=t.tenant_id AND a.business_id=t.business_id AND a.workspace_id=t.workspace_id
        JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
        WHERE t.tenant_id=:tenant_id AND t.business_id=:business_id AND t.workspace_id=:workspace_id
        AND a.id<>:caller AND NOT a.archived AND a.work_enabled AND strpos(lower(concat_ws(' ',t.name,t.description)),lower(:query))>0
        AND v.config #>> '{engine,protocol_id}' IN ('cli_exec','app_server') ORDER BY t.name,t.id LIMIT 30""",
        **params,
    )
    return {
        "employees": agents,
        "teams": [
            {"id": t["id"], "name": t["name"], "description": t["description"]}
            for t in teams
            if execution_protocol(t["config"]) in ("cli_exec", "app_server")
        ],
    }
