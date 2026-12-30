"""Install the local assistant examples once, including on existing Quickstart volumes."""

from uuid import uuid4

from agent_platform.applications.platform_runtime.runtime_composition import RuntimeServices
from agent_platform.applications.seed_messages import seed_language, seeds
from agent_platform.business_capabilities.agent_config.config_models import AgentConfig, AgentDraft
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.platform_services.model_gateway.contracts import (
    Connection,
    Model,
    Profile,
)
from agent_platform.core_platform.platform_services.persistence.store import audit, execute, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings
from agent_platform.core_platform.platform_services.tenant_isolation.context import (
    bind_scope,
    reset_scope,
)
from agent_platform.extension_contracts import (
    DEFAULT_BUSINESS_ID,
    DEFAULT_WORKSPACE_ID,
    BusinessScope,
)

_ACTOR = "quickstart-assistants-v1"


async def provision_assistants(runtime: RuntimeServices, settings: Settings) -> None:
    locale = seed_language(settings)
    tenant = settings.tenant_id
    scope = BusinessScope(
        tenant_id=tenant, business_id=DEFAULT_BUSINESS_ID, workspace_id=DEFAULT_WORKSPACE_ID
    )
    if (
        not settings.quickstart_mode
        or settings.assistant_profile_scope != scope
        or tenant != "local"
    ):
        return
    token = bind_scope(scope)
    try:
        async with runtime.repository.engine.begin() as conn:
            await execute(
                conn, "SELECT pg_advisory_xact_lock(hashtextextended(:key,0))", key=_ACTOR
            )
            # Include archived examples. Never republish or undo operator edits on restart.
            if await one(
                conn,
                """SELECT 1 FROM agents WHERE tenant_id=:tenant_id AND business_id=:business_id
                AND workspace_id=:workspace_id AND created_by=:actor LIMIT 1""",
                actor=_ACTOR,
                **scope.model_dump(),
            ):
                return
            catalog = runtime.groups.runtime.gateway.catalog
            channel = await catalog.save(
                tenant,
                _ACTOR,
                "connections",
                Connection(name=seeds.text("local_demo", locale), protocol="demo"),
                connection=conn,
            )
            model = await catalog.save(
                tenant,
                _ACTOR,
                "models",
                Model(
                    name=seeds.text("chat", locale),
                    connection_id=channel["id"],
                    model_name="demo",
                    operations=["chat"],
                    tool_calling=True,
                ),
                connection=conn,
            )
            profile = await catalog.save(
                tenant,
                _ACTOR,
                "profiles",
                Profile(
                    name=seeds.text("support", locale),
                    model_id=model["id"],
                    operation="chat",
                    require_tools=True,
                ),
                connection=conn,
            )
            release = await catalog.publish(
                tenant, _ACTOR, profile["id"], profile["revision"], connection=conn
            )
            business = runtime.groups.business
            examples = [
                (
                    seeds.text("lookup", locale),
                    "ticket_lookup",
                    [],
                    seeds.text("lookup_prompt", locale),
                )
            ]
            directory = settings.knowledge_directory_scope
            if directory and directory.scope == scope:
                # Bind only a new synthetic library. Access requires explicit ACL and tool grants.
                kb = await business.knowledge.create_base(
                    tenant, _ACTOR, seeds.text("library", locale), connection=conn
                )
                await business.knowledge.save_document(
                    tenant,
                    _ACTOR,
                    kb["id"],
                    DocumentInput(
                        title=seeds.text("document", locale),
                        content=seeds.text("policy", locale),
                    ),
                    connection=conn,
                )
                await AclRepository._lock_revision(conn, scope)
                await execute(
                    conn,
                    """INSERT INTO knowledge_acl_enrollments(kb_id,tenant_id,business_id,workspace_id,disposition_id)
                    VALUES (:kb,:tenant_id,:business_id,:workspace_id,:disposition)""",
                    kb=kb["id"],
                    disposition=uuid4(),
                    **scope.model_dump(),
                )
                await AclRepository._advance(conn, scope)
                await audit(conn, tenant, _ACTOR, "knowledge.acl.enroll", kb["id"])
                examples.append(
                    (
                        seeds.text("returns", locale),
                        "knowledge_search",
                        [kb["id"]],
                        seeds.text("returns_prompt", locale),
                    )
                )
            for name, tool, libraries, prompt in examples:
                draft = AgentDraft(
                    name=f"Quickstart · {name}",
                    is_example=True,
                    tags=["after_sales"],
                    config=AgentConfig(
                        system_prompt=prompt,
                        model_profile_id=profile["id"],
                        model_profile_version=release["version"],
                        tool_names=[tool],
                        knowledge_base_ids=libraries,
                        summary_enabled=False,
                        memory_enabled=False,
                        memory_write=False,
                    ),
                )
                agent = await business.agents.create(tenant, _ACTOR, draft, connection=conn)
                await business.agents.publish(
                    tenant, _ACTOR, agent["id"], agent["draft_revision"], connection=conn
                )
    finally:
        reset_scope(token)
