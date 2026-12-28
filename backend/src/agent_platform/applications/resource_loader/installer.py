"""Explicit operator-only installation; no startup hook or automatic upgrades."""

from contextlib import nullcontext

from agent_platform.applications.seed_messages import seed_language, seeds

from .catalog import load


class _Transaction:
    """Expose an existing connection through the engine interface services expect."""

    def __init__(self, connection):
        self.connection = connection

    def begin(self):
        return nullcontext(self.connection)

    connect = begin


def _service(connection, settings):
    from agent_platform.applications.platform_runtime.runtime_composition import (
        _codex_adapters,
        _execution_adapter_registry,
        _react_adapter_descriptor,
    )
    from agent_platform.business_capabilities.agent_config.service import AgentService
    from agent_platform.business_capabilities.agent_config.validation import (
        metadata_only_factory,
    )
    from agent_platform.core_platform.platform_services.model_gateway.catalog import Catalog
    from agent_platform.core_platform.tool_gateway.registry import ToolRegistry

    engine = _Transaction(connection)
    registry = _execution_adapter_registry()
    registry.register(_react_adapter_descriptor(settings), metadata_only_factory)
    for descriptor, factory in _codex_adapters(settings, None):
        registry.register(descriptor, factory)
    return AgentService(
        engine, ToolRegistry(engine, settings, []), Catalog(engine, settings), registry
    )


async def install(c, settings, scope, template, employees_only=False):
    from agent_platform.business_capabilities.agent_config import teams
    from agent_platform.business_capabilities.agent_config.service import (
        AgentConfig,
        AgentDraft,
        AgentProfilePatch,
    )
    from agent_platform.core_platform.platform_services.persistence.store import execute, many, one
    from agent_platform.core_platform.platform_services.tenant_isolation.context import (
        bind_scope,
        reset_scope,
    )
    from agent_platform.core_platform.platform_services.tenant_isolation.service import (
        TenantScopeService,
    )

    people, groups = load()
    if scope.tenant_id != settings.tenant_id:
        raise ValueError("Tenant must match configured tenant")
    token = bind_scope(scope)
    try:
        params = teams.scope_params(scope)
        await execute(
            c,
            "SELECT pg_advisory_xact_lock(hashtext(:key))",
            key="official-resources-v2:" + scope.tenant_id,
        )
        await TenantScopeService(_Transaction(c)).validate(scope)
        svc = _service(c, settings)
        row = await one(
            c,
            """SELECT v.config FROM agents a JOIN agent_versions v ON v.agent_id=a.id AND v.version=a.published_version
        WHERE a.id=:id AND a.tenant_id=:tenant AND a.business_id=:business AND a.workspace_id=:workspace AND NOT a.archived AND a.work_enabled FOR SHARE OF a""",
            id=template,
            **params,
        )
        if not row:
            raise ValueError("Published enabled template in target scope required")
        source = AgentConfig.model_validate(row["config"])
        protocol = teams.execution_protocol(row["config"])
        if protocol != ("react" if employees_only else "cli_exec"):
            raise ValueError(
                "ReAct template required for employees-only; Codex CLI required for full install"
            )
        ids = {}
        counts = {
            "new_employees": 0,
            "new_teams": 0,
            "preserved_employees": 0,
            "preserved_teams": 0,
        }
        for p in people:
            actor = "seed:official-v2:" + p["key"]
            rows = await many(
                c,
                """SELECT * FROM agents WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace AND (created_by=:actor OR name=:name) FOR UPDATE""",
                actor=actor,
                name=p["name"],
                **params,
            )
            if rows:
                if (
                    len(rows) != 1
                    or rows[0]["created_by"] != actor
                    or rows[0]["archived"]
                    or not rows[0]["work_enabled"]
                    or not rows[0]["published_version"]
                ):
                    raise ValueError("Employee conflict: " + p["key"])
                existing = await one(
                    c,
                    "SELECT config FROM agent_versions WHERE agent_id=:id AND version=:version",
                    id=rows[0]["id"],
                    version=rows[0]["published_version"],
                )
                if not existing or teams.execution_protocol(existing["config"]) != protocol:
                    raise ValueError("Existing employee engine conflict: " + p["key"])
                ids[p["key"]] = rows[0]["id"]
                counts["preserved_employees"] += 1
                continue
            # Copy execution configuration only, never tools, knowledge, memory or template prompt.
            config = AgentConfig(
                system_prompt=p["instructions"],
                model_profile_id=source.model_profile_id,
                model_profile_version=source.model_profile_version,
                engine=source.engine,
                react=source.react,
                codex=source.codex,
                memory_enabled=False,
                memory_write=False,
                memory_read_enabled=False,
                memory_search_enabled=False,
                summary_enabled=False,
            )
            if protocol == "cli_exec":
                config = AgentConfig.model_validate(
                    {
                        **config.model_dump(mode="json"),
                        "codex": {
                            **config.codex.model_dump(mode="json"),
                            "session_mode": "ephemeral",
                        },
                    }
                )
            body = AgentDraft(
                name=p["name"], description=p["description"], config=config, is_example=False
            )
            svc.validate_execution(config)
            await svc.validate_model(scope.tenant_id, config, c)
            if protocol == "cli_exec":
                await svc.validate_codex_credential(
                    scope.tenant_id, config, c, workspace_id=scope.workspace_id
                )
            saved = await svc.create(scope.tenant_id, actor, body)
            aid = saved["id"]
            await svc.update_profile(
                scope.tenant_id,
                actor,
                aid,
                AgentProfilePatch(
                    job_title=p["name"],
                    job_description=p["description"],
                    work_scope=p["description"],
                    work_status="idle",
                ),
            )
            await svc.publish(scope.tenant_id, actor, aid, saved["draft_revision"])
            ids[p["key"]] = aid
            counts["new_employees"] += 1
        if not employees_only:
            for t in groups:
                actor = "seed:official-v2:" + t["key"]
                rows = await many(
                    c,
                    """SELECT * FROM ai_teams WHERE tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace AND (created_by=:actor OR identifier=:key OR name=:name) FOR UPDATE""",
                    actor=actor,
                    key=t["key"],
                    name=t["name"],
                    **params,
                )
                if rows:
                    if len(rows) != 1 or rows[0]["created_by"] != actor:
                        raise ValueError("Team conflict: " + t["key"])
                    counts["preserved_teams"] += 1
                    continue
                body = teams.TeamDraft(
                    name=t["name"],
                    description=t["output"],
                    identifier=t["key"],
                    owner_agent_id=ids[t["leader"]],
                    default_agent_id=ids[t["leader"]],
                    settings=teams.TeamSettings(
                        duties=[t["output"]],
                        scope=seeds.text("team_scope", seed_language(settings)),
                    ),
                    members=[
                        teams.TeamMemberInput(
                            agent_id=ids[m["key"]],
                            role=m["role"],
                            responsibility=m["responsibility"],
                        )
                        for m in t["members"]
                    ],
                )
                await teams.save_team(c, scope, actor, body)
                counts["new_teams"] += 1
        if not employees_only:
            import asyncio

            from .departments import department_names, install_departments

            names = await asyncio.to_thread(department_names)
            counts["departments"] = await install_departments(c, scope, names)
        return counts
    finally:
        reset_scope(token)
