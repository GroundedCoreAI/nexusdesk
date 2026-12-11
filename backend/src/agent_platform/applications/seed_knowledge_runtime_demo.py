"""Install the opt-in synthetic protected Knowledge scenario in quickstart."""

import json
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.ext.asyncio import AsyncConnection

from agent_platform.applications.platform_runtime.runtime_composition import RuntimeServices
from agent_platform.business_capabilities.agent_config.service import AgentConfig, AgentDraft
from agent_platform.business_capabilities.knowledge.acl import AclBindingKey
from agent_platform.business_capabilities.knowledge.acl_repository import AclRepository
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.authorization.repository import GrantInput, GrantRepository
from agent_platform.core_platform.authorization.resources import KNOWLEDGE_QUERY_RESOURCE
from agent_platform.core_platform.platform_services.identity.access import Principal
from agent_platform.core_platform.platform_services.persistence.store import execute, one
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

SEED = "quickstart-protected-knowledge-v1"
AGENT = "Authorization demo: protected knowledge"
DOCS = (
    ("Synthetic standard returns", "Demo policy: standard returns are accepted within 14 days."),
    ("Synthetic restricted exception", "Demo policy: special approval code RED-SAMPLE-5000."),
)


def _id(scope: BusinessScope, name: str) -> UUID:
    return uuid5(
        NAMESPACE_URL, f"{SEED}:{scope.tenant_id}:{scope.business_id}:{scope.workspace_id}:{name}"
    )


def _pilot_environment(scope: BusinessScope, readiness: UUID) -> dict[str, str]:
    return {
        "AGENT_AUTHORIZATION_MODE": "enforce",
        "AGENT_AUTHORIZATION_READINESS_ID": str(readiness),
        "AGENT_KNOWLEDGE_ACL_MODE": "enforce",
        "AGENT_KNOWLEDGE_RUNTIME_ENABLED": "true",
        "AGENT_ASSISTANT_PROFILE_MODE": "enforce",
        "AGENT_ASSISTANT_PROFILE_SCOPE": scope.model_dump_json(),
        "AGENT_KNOWLEDGE_DIRECTORY_SCOPE": json.dumps(
            {
                "tenant": scope.tenant_id,
                "business_id": scope.business_id,
                "workspace_id": scope.workspace_id,
                "namespace": SEED,
                "stream": "main",
                "max_age_seconds": 300,
            }
        ),
    }


async def _seed_documents(
    runtime: RuntimeServices,
    lock: AsyncConnection,
    scope: BusinessScope,
) -> tuple[UUID, UUID]:
    knowledge = runtime.groups.business.knowledge
    library = await one(
        lock,
        """SELECT id FROM knowledge_bases WHERE tenant_id=:tenant_id AND business_id=:business_id
           AND workspace_id=:workspace_id AND CAST(spec AS jsonb)->>'seed'=:seed""",
        **scope.model_dump(),
        seed=SEED,
    )
    if not library:
        library = await knowledge.create_base(
            scope.tenant_id,
            SEED,
            "Authorization demo: returns policy",
            spec={"seed": SEED},
        )
    kb = library["id"]
    found = {doc["title"]: doc["id"] for doc in await knowledge.documents(scope.tenant_id, kb)}
    for title, content in DOCS:
        if title not in found:
            doc = await knowledge.save_document(
                scope.tenant_id,
                SEED,
                kb,
                DocumentInput(title=title, content=content),
            )
            found[title] = doc["id"]
    return kb, found[DOCS[1][0]]


async def _seed_agent(runtime: RuntimeServices, scope: BusinessScope, kb: UUID) -> None:
    agents = runtime.groups.business.agents
    tenant = scope.tenant_id
    agent = next(
        (
            item
            for item in await agents.list(tenant)
            if item["name"] == AGENT and item["created_by"] == SEED
        ),
        None,
    )
    if agent is None:
        profiles = await runtime.groups.runtime.gateway.catalog.list(tenant, "profiles")
        profile = next(
            (
                item
                for item in profiles
                if item["name"] == "示例客服模型方案" and item["published_version"]
            ),
            None,
        )
        if profile is None:
            raise RuntimeError(
                "Seed the quickstart sample chat profile before the authorization demo"
            )
        agent = await agents.create(
            tenant,
            SEED,
            AgentDraft(
                name=AGENT,
                description="Synthetic authorization and revocation example",
                is_example=True,
                config=AgentConfig(
                    system_prompt="Search the synthetic returns policy before answering.",
                    model_profile_id=profile["id"],
                    model_profile_version=profile["published_version"],
                    tool_names=["knowledge_search"],
                    knowledge_base_ids=[kb],
                    summary_enabled=False,
                    memory_enabled=False,
                    memory_write=False,
                ),
            ),
        )
    if agent["published_version"] is None:
        await agents.publish(tenant, SEED, agent["id"], agent["draft_revision"])


async def seed_knowledge_runtime_demo(
    runtime: RuntimeServices, settings: Settings
) -> dict[str, str]:
    if not settings.quickstart_mode or settings.model_backend != "demo":
        raise RuntimeError("Protected Knowledge sample data requires quickstart demo mode")
    if settings.execution_orchestrator_enabled or settings.execution_phase3_enabled:
        raise RuntimeError(
            "Set AGENT_EXECUTION_ORCHESTRATOR_ENABLED and AGENT_EXECUTION_PHASE3_ENABLED "
            "to false for the Knowledge Runtime demo"
        )
    if settings.authorization_mode != "off" or settings.knowledge_directory_scope is not None:
        raise RuntimeError(
            "Use a quickstart workspace without a separately configured authorization rollout"
        )
    scope = BusinessScope(
        tenant_id=settings.tenant_id,
        business_id=DEFAULT_BUSINESS_ID,
        workspace_id=DEFAULT_WORKSPACE_ID,
    )
    params = scope.model_dump()
    readiness = _id(scope, "readiness")
    disposition = _id(scope, "enrollment")
    engine = runtime.repository.engine
    grants = GrantRepository(engine, tool_pilot_scope=scope)
    token = bind_scope(scope)
    try:
        async with engine.connect() as lock:
            await execute(
                lock, "SELECT pg_advisory_lock(hashtextextended(:key,0))", key=str(disposition)
            )
            try:
                current = await one(
                    lock,
                    "SELECT readiness_id FROM tenant_authorization_revisions WHERE tenant_id=:tenant_id",
                    tenant_id=scope.tenant_id,
                )
                current_id = current["readiness_id"] if current else None
                if current_id not in {None, readiness}:
                    raise RuntimeError(
                        "A different authorization rollout already owns this quickstart tenant"
                    )
                complete = await one(
                    lock,
                    """SELECT kb_id FROM knowledge_acl_enrollments
                       WHERE tenant_id=:tenant_id AND business_id=:business_id
                         AND workspace_id=:workspace_id AND disposition_id=:disposition""",
                    **params,
                    disposition=disposition,
                )
                if complete:
                    return _pilot_environment(scope, readiness) if current_id else {}

                account = await one(
                    lock,
                    """SELECT user_id FROM local_admin_credentials
                       WHERE tenant_id=:tenant_id AND username='admin'""",
                    tenant_id=scope.tenant_id,
                )
                if account is None:
                    raise RuntimeError("The quickstart administrator must be initialized first")
                actor = Principal(
                    tenant=scope.tenant_id,
                    actor=SEED,
                    role="admin",
                    auth_source="local",
                    user_id=str(account["user_id"]),
                    business_id=scope.business_id,
                    workspace_id=scope.workspace_id,
                )
                kb, denied = await _seed_documents(runtime, lock, scope)
                await _seed_agent(runtime, scope, kb)
                acl = AclRepository(engine)
                for role in ("admin", "operator"):
                    for kind, target, effect in (("KB", kb, "ALLOW"), ("DOCUMENT", denied, "DENY")):
                        for action in ("READ", "SEARCH"):
                            await acl.create(
                                actor,
                                AclBindingKey(
                                    target_kind=kind,
                                    target_id=target,
                                    subject_type="ROLE",
                                    subject_id=role,
                                    action=action,
                                    effect=effect,
                                ),
                                _id(scope, f"{role}:{kind}:{action}"),
                            )
                await grants.create_many(
                    scope,
                    actor,
                    tuple(
                        GrantInput(
                            subject_type="ROLE",
                            subject_id=role,
                            resource_id=key,
                            resource_version="v1",
                            effect="ALLOW",
                            reason="QUICKSTART_SYNTHETIC",
                            effective_at=datetime(2000, 1, 1, tzinfo=UTC),
                        )
                        for key, roles in (
                            ("tool:customer.ticket.lookup", ("viewer", "operator")),
                            (KNOWLEDGE_QUERY_RESOURCE, ("admin", "operator")),
                        )
                        for role in roles
                    ),
                )
                if current_id != readiness:
                    await grants.change_readiness(scope, actor, readiness)
                async with engine.begin() as conn:
                    await execute(
                        conn,
                        """INSERT INTO knowledge_acl_enrollments
                           (kb_id,tenant_id,business_id,workspace_id,disposition_id)
                           VALUES (:kb,:tenant_id,:business_id,:workspace_id,:disposition)""",
                        kb=kb,
                        **params,
                        disposition=disposition,
                    )
                return _pilot_environment(scope, readiness)
            finally:
                await execute(
                    lock,
                    "SELECT pg_advisory_unlock(hashtextextended(:key,0))",
                    key=str(disposition),
                )
    finally:
        reset_scope(token)
