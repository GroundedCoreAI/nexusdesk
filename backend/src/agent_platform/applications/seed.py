"""Create an optional sample workspace after migrations; safe to run again.

This seed prepares the knowledge base and published Agent used by the service
application examples. Service applications themselves are installed separately
by ``seed_service_apps`` so the application-v2 lifecycle remains independent.
"""

import asyncio

from agent_platform.applications.customer_service.runtime_composition import runtime_services
from agent_platform.business_capabilities.agent_config.service import AgentConfig, AgentDraft
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.platform_services.model_gateway.contracts import (
    Connection,
    Model,
    Profile,
)
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


async def seed_sample_workspace(settings: Settings) -> None:
    tenant, actor = settings.tenant_id, "seed"
    async with runtime_services(settings) as runtime:
        p = runtime.groups
        if settings.workspace_demo_enabled:
            from agent_platform.applications.workspace_bootstrap import bootstrap

            # Quickstart installs its historical sample agent before the API starts.
            await runtime.scope.ensure_registered(
                tenant,
                [{"id": "customer-service", "name": "Customer Service", "route_prefix": "/"}],
            )
            await bootstrap(p.runtime.engine, settings)
        # A separate session lock serializes repeated seed commands, including their commits.
        async with p.runtime.engine.connect() as lock:
            from sqlalchemy import text

            await lock.execute(text("SELECT pg_advisory_lock(71432020)"))
            try:
                bases = await p.business.knowledge.bases(tenant)
                base = next((b for b in bases if b["name"] == "示例服务知识库"), None)
                if not base:
                    base = await p.business.knowledge.create_base(tenant, actor, "示例服务知识库")
                if not await p.business.knowledge.documents(tenant, base["id"]):
                    await p.business.knowledge.save_document(
                        tenant,
                        actor,
                        base["id"],
                        DocumentInput(
                            title="配送与售后说明（演示）",
                            content="演示商店通常在付款后 48 小时内发货。配送问题请提供订单编号。"
                            "需要进一步处理时可以拟定工单，经过客服确认后创建。也可以请求转人工服务。",
                        ),
                    )
                agents = await p.business.agents.list(tenant)
                agent = next(
                    (
                        a
                        for a in agents
                        if a["name"] == "示例客服 Agent"
                        and a["is_example"]
                        and a["created_by"] == actor
                    ),
                    None,
                )
                if not agent:
                    catalog = p.runtime.gateway.catalog

                    async def ensure(kind, body):
                        rows = await catalog.list(tenant, kind)
                        existing = next((r for r in rows if r["name"] == body.name), None)
                        return existing or await catalog.save(tenant, actor, kind, body)

                    connection = await ensure(
                        "connections", Connection(name="示例模拟连接", protocol="demo")
                    )
                    model = await ensure(
                        "models",
                        Model(
                            name="示例模拟 Chat",
                            connection_id=connection["id"],
                            model_name="demo",
                            operations=["chat"],
                            tool_calling=True,
                        ),
                    )
                    profile = await ensure(
                        "profiles",
                        Profile(name="示例客服模型方案", operation="chat", model_id=model["id"]),
                    )
                    version = profile["published_version"]
                    if not version:
                        published = await catalog.publish(
                            tenant, actor, profile["id"], profile["revision"]
                        )
                        version = published["version"]
                    agent = await p.business.agents.create(
                        tenant,
                        actor,
                        AgentDraft(
                            name="示例客服 Agent",
                            description="知识问答、工单确认及人工协作演示",
                            is_example=True,
                            config=AgentConfig(
                                model_profile_id=profile["id"],
                                model_profile_version=version,
                                system_prompt="使用知识检索回答问题并说明来源。工单须等待确认。",
                                tool_names=["knowledge_search", "propose_ticket"],
                                knowledge_base_ids=[base["id"]],
                            ),
                        ),
                    )
                if agent["published_version"] is None:
                    await p.business.agents.publish(
                        tenant, actor, agent["id"], agent["draft_revision"]
                    )
                print(
                    f"示例知识库与 Agent 就绪，租户：{tenant}；"
                    "服务应用示例由 seed_service_apps 单独安装。"
                )
            finally:
                await lock.execute(text("SELECT pg_advisory_unlock(71432020)"))


async def main() -> None:
    await seed_sample_workspace(Settings())


if __name__ == "__main__":
    asyncio.run(main())
