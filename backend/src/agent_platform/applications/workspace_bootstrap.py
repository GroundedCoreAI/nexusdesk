"""Idempotent first boot for the customer-service default workspace."""

import logging
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from agent_platform.applications import workspace_demo as demo
from agent_platform.business_capabilities.agent_config import teams
from agent_platform.business_capabilities.agent_config.service import AgentProfilePatch
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    one,
)
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    TenantScopeService,
)
from agent_platform.extension_contracts import BusinessScope

logger = logging.getLogger(__name__)


async def create_drafts(c, settings, scope):
    """Only create unversioned rows. Disabled adapters cannot pass normal publication."""
    people, groups, _ = demo.load()
    svc = demo.service(c, settings)
    ids = {}
    for key, person in people.items():
        body = demo.draft(person, demo.PENDING)
        aid = ids[key] = uuid4()
        await execute(
            c,
            """INSERT INTO agents
            (id,tenant_id,business_id,workspace_id,created_by,name,description,draft,is_example)
            VALUES (:id,:tenant,:business,:workspace,:actor,:name,:description,CAST(:draft AS jsonb),true)""",
            id=aid,
            actor=demo.ACTOR,
            name=body.name,
            description=body.description,
            draft=body.config.model_dump_json(),
            **teams.scope_params(scope),
        )
        await audit(c, scope.tenant_id, demo.ACTOR, "agent.created", aid)
        await svc.update_profile(
            scope.tenant_id, demo.ACTOR, aid, AgentProfilePatch(**person["profile"])
        )
    for t in groups.values():
        await teams.persist_team(c, scope, demo.ACTOR, demo.mapped_team(t, ids))


async def initialize(c, settings):
    if not settings.workspace_demo_enabled:
        return "disabled"
    scope = BusinessScope(
        tenant_id=settings.tenant_id, business_id="customer-service", workspace_id="default"
    )
    params = teams.scope_params(scope)
    await execute(
        c, "SELECT pg_advisory_xact_lock(hashtext(:key))", key=demo.ACTOR + scope.tenant_id
    )
    previous = await one(
        c,
        """SELECT state FROM workspace_demo_installations WHERE
        tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace""",
        **params,
    )
    if previous and previous["state"] != "drafts":
        return previous["state"]
    await TenantScopeService(demo.Transaction(c)).validate(scope)
    configured = (
        settings.codex_credential_ref
        and settings.codex_allowed_versions
        and scope.tenant_id in settings.codex_trusted_tenants
    )
    token = bind_scope(scope)
    try:
        if not previous and await one(
            c,
            """SELECT 1 FROM agents WHERE tenant_id=:tenant
            UNION ALL SELECT 1 FROM ai_teams WHERE tenant_id=:tenant LIMIT 1""",
            tenant=scope.tenant_id,
        ):
            state = "skipped"
        else:
            if configured:
                config = {
                    "version": settings.codex_allowed_versions[0],
                    "credential_ref": str(settings.codex_credential_ref),
                    "path_env": settings.codex_path_env,
                }
                try:
                    async with c.begin_nested():
                        await demo.install(
                            c, settings, scope, codex=config, existing_only=bool(previous)
                        )
                    state = "published"
                except demo.Conflict:
                    if not previous:
                        raise
                    logger.warning(
                        "Workspace examples were edited or removed; leaving them unchanged"
                    )
                    state = "skipped"
                except DomainError as exc:
                    logger.warning("Workspace examples pending Codex configuration (%s)", exc.code)
                    state = "drafts"
            else:
                state = "drafts"
            if state == "drafts" and not previous:
                await create_drafts(c, settings, scope)
        if not previous or previous["state"] != state:
            await execute(
                c,
                """INSERT INTO workspace_demo_installations
                (tenant_id,business_id,workspace_id,state) VALUES (:tenant,:business,:workspace,:state)
                ON CONFLICT (tenant_id,business_id,workspace_id) DO UPDATE SET state=excluded.state""",
                **params,
                state=state,
            )
        return state
    finally:
        reset_scope(token)


async def bootstrap(engine, settings):
    if not settings.workspace_demo_enabled:
        return
    try:
        async with engine.begin() as c:
            state = await initialize(c, settings)
        logger.info("Workspace examples: %s", state)
    except (SQLAlchemyError, DomainError, demo.Conflict, ValueError, OSError, TimeoutError) as exc:
        logger.warning(
            "Workspace examples rolled back; check migrations and configuration (%s)",
            type(exc).__name__,
        )
