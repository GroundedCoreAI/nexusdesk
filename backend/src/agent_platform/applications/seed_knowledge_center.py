"""Initialize an optional fictional knowledge center dataset in the configured local workspace."""

import asyncio
import hashlib

from sqlalchemy import text

from agent_platform.applications.customer_service.runtime_composition import runtime_services
from agent_platform.business_capabilities.knowledge.center import ApplicationInput, KnowledgeCenter
from agent_platform.business_capabilities.knowledge.service import DocumentInput
from agent_platform.core_platform.platform_services.persistence.store import execute, one
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

CASES = {
    "产品资料知识库（案例）": {
        "产品使用手册": "首次使用时在工作台打开设置，确认时区与通知。管理员可在资源中心添加知识库。",
        "产品定价与套餐策略": "本案例分为基础套餐和团队套餐。套餐变更需要管理员确认，实际价格以订单页为准。",
        "新品发布会材料": "案例发布会依次介绍主要功能、现场演示和问答。会后将资料归档至产品资料目录。",
    },
    "售后服务知识库（案例）": {
        "售后维修流程说明": "收集订单编号和故障现象后创建维修工单。评估完成后向用户说明预计处理时间。",
        "常见问题 FAQ": "忘记密码时可在登录页面发起重置。账号信息变更需要先验证身份。",
        "物流配送时效说明": "案例订单通常在两个工作日内发出。物流异常时先核对运单号，再联系承运方。",
    },
    "运营管理知识库（案例）": {
        "会员权益规则": "案例会员可查询积分余额和权益有效期。退订后已使用权益按活动说明结算。",
    },
}


LIBRARY_DOCUMENTS = {
    "产品知识库": {
        "产品使用手册": CASES["产品资料知识库（案例）"]["产品使用手册"],
        "产品退换政策（v2.0）": "案例订单可在签收后十五天内申请退换。请提交订单编号和退换原因。",
        "产品使用注意事项": "首次配置前请核对版本和权限。涉及客户数据的操作需先核对访问范围。",
    },
    "售后知识库": {
        "售后维修流程说明": CASES["售后服务知识库（案例）"]["售后维修流程说明"],
        "售后服务规范": "收到报修后先记录故障、设备和联系方式，确认处理时限后反馈给用户。",
    },
    "FAQ 知识库": {
        "常见问题 FAQ（补充）": CASES["售后服务知识库（案例）"]["常见问题 FAQ"],
    },
    "服务知识库": {
        "物流配送时效说明": CASES["售后服务知识库（案例）"]["物流配送时效说明"],
    },
    "制度规范库": {"审批指引": "在工作台提交申请，补充用途和审批人，审批完成后归档。"},
    "技术文档库": {"故障排查指南": "先核对服务状态及最近一次发布，再检查错误日志。"},
    "销售工具库": {
        "产品定价与套餐策略": CASES["产品资料知识库（案例）"]["产品定价与套餐策略"],
    },
    "办公指南": {"办公申请流程": "提交申请后在工作台查看处理进度，补充材料时保留原单号。"},
    "物流运营库": {"物流异常处理": "核对运单和签收状态后联系承运方，并记录处理结果。"},
    "会员权益库": {
        "会员权益规则": CASES["运营管理知识库（案例）"]["会员权益规则"],
    },
    "培训资料库": {
        "新品发布会材料": CASES["产品资料知识库（案例）"]["新品发布会材料"],
    },
    "研发知识库": {"研发交接流程": "交接时记录变更范围、验证结果和回滚步骤。"},
}


LIBRARY_CASES = (
    (
        "产品知识库",
        "管理公司产品介绍、功能说明、版本更新、使用指南等资料。",
        "产品服务",
        "产品知识",
    ),
    (
        "售后知识库",
        "售后政策、故障排查、维修流程、退换货等售后服务知识。",
        "客户服务",
        "服务知识",
    ),
    (
        "FAQ 知识库",
        "高频问题与标准解答，覆盖产品咨询、使用、售后等常见问题。",
        "客户服务",
        "FAQ 问答",
    ),
    (
        "服务知识库",
        "客户服务流程、服务话术、工单处理规范等运营知识。",
        "运营服务",
        "流程规范",
    ),
    (
        "制度规范库",
        "公司管理制度、业务规范、合规要求、操作指引等内部知识。",
        "企业管理",
        "制度规范",
    ),
    (
        "技术文档库",
        "系统架构、技术方案、接口文档、部署运维等技术资料。",
        "技术支持",
        "技术文档",
    ),
    (
        "销售工具库",
        "销售话术、客户案例、产品对比与方案模板。",
        "运营服务",
        "产品知识",
    ),
    (
        "办公指南",
        "内部办公操作、申请流程和常见问题。",
        "企业管理",
        "流程规范",
    ),
    (
        "物流运营库",
        "发货、配送、签收和物流异常说明。",
        "运营服务",
        "服务知识",
    ),
    (
        "会员权益库",
        "会员等级、权益和积分使用政策。",
        "客户服务",
        "产品知识",
    ),
    (
        "培训资料库",
        "内部培训、员工手册与学习资料。",
        "企业管理",
        "技术文档",
    ),
    (
        "研发知识库",
        "工程规范、研发流程和技术实践。",
        "技术支持",
        "技术文档",
    ),
)


async def main() -> None:
    settings = Settings()
    if not settings.workspace_demo_enabled:
        return
    tenant, actor = settings.tenant_id, "knowledge-center-seed"
    async with runtime_services(settings) as runtime:
        groups = runtime.groups
        service = groups.business.knowledge
        workspace = groups.business.knowledge_workspace
        engine = groups.runtime.engine
        center = KnowledgeCenter(engine)
        async with engine.connect() as lock:
            await lock.execute(text("SELECT pg_advisory_lock(71432021)"))
            try:
                bases = {
                    row["name"]: row
                    for row in await service.bases(tenant)
                    if row["business_id"] == "customer-service" and row["workspace_id"] == "default"
                }
                for name, description, business, category in LIBRARY_CASES:
                    if name not in bases:
                        bases[name] = await service.create_base(
                            tenant,
                            actor,
                            name,
                            spec={
                                "description": description,
                                "business": business,
                                "category": category,
                            },
                        )
                folders = {
                    row["name"]: row
                    for row in await workspace.folders(tenant)
                    if row["parent_id"] is None
                    and row["business_id"] == "customer-service"
                    and row["workspace_id"] == "default"
                }
                library_ids = []
                for name, samples in (CASES | LIBRARY_DOCUMENTS).items():
                    base = bases.get(name) or await service.create_base(tenant, actor, name)
                    folder = folders.get(name) or await workspace.create_folder(
                        tenant, actor, name, None
                    )
                    if name in CASES:
                        library_ids.append(str(base["id"]))
                    for title, content in samples.items():
                        source = f"# {title}\n\n【虚构案例资料，仅供演示】\n\n{content}\n"
                        raw = source.encode()
                        digest = hashlib.sha256(raw).hexdigest()
                        reuse_id = None
                        async with engine.begin() as connection:
                            existing = await one(
                                connection,
                                """SELECT d.id FROM knowledge_documents d JOIN knowledge_links l ON l.document_id=d.id
                                WHERE d.tenant_id=:t AND l.kb_id=:k AND d.title=:title""",
                                t=tenant,
                                k=base["id"],
                                title=title,
                            )
                            if existing:
                                continue
                            reusable = await one(
                                connection,
                                """SELECT id FROM knowledge_documents WHERE tenant_id=:t AND content_hash=:digest
                                AND business_id=:business AND workspace_id=:workspace AND processing='ready' AND enabled""",
                                t=tenant,
                                digest=digest,
                                business=base["business_id"],
                                workspace=base["workspace_id"],
                            )
                            if reusable:
                                reuse_id = reusable["id"]
                            else:
                                row = await service.save_document(
                                    tenant,
                                    actor,
                                    base["id"],
                                    DocumentInput(title=title, content=source),
                                    connection=connection,
                                )
                                await execute(
                                    connection,
                                    """UPDATE knowledge_documents SET filename=:filename, file_size=:size,
                                    original=:raw, content_hash=:digest, folder_id=:folder, processing='ready'
                                    WHERE id=:id""",
                                    filename=title + ".md",
                                    size=len(raw),
                                    raw=raw,
                                    digest=digest,
                                    folder=folder["id"],
                                    id=row["id"],
                                )
                        if reuse_id is not None:
                            await workspace.link(tenant, actor, base["id"], [reuse_id])
                application_name = "产品与服务知识问答（案例）"
                if not any(
                    app["name"] == application_name
                    for app in (await center.applications(tenant))["items"]
                ):
                    await center.create_application(
                        tenant,
                        actor,
                        ApplicationInput(
                            name=application_name,
                            description="基于虚构资料的知识检索案例。",
                            knowledge_base_ids=library_ids,
                            retrieval={"mode": "keyword"},
                        ),
                    )
                print("Knowledge center case data initialized.")
            finally:
                await lock.execute(text("SELECT pg_advisory_unlock(71432021)"))


if __name__ == "__main__":
    asyncio.run(main())
