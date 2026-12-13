# NexusDesk 架构与能力规划索引

平台采用 Python 模块化单体、异步 LangGraph Runtime、PostgreSQL 与 React 管理台。当前代码按四层组织：Core Platform、Extension Contracts、Business Capabilities 和 Applications。本文件描述当前架构和能力规划；目标演进见 [Agent 执行平台 v2](agent-execution-platform-v2.md)，目录重构的过程与验收证据见[架构重构需求文档](../requirement/architecture-refactor/README.md)。

## 四层架构

```text
agent_platform/
├── core_platform/
│   ├── agent_runtime/
│   ├── tool_gateway/
│   ├── policy_harness/
│   ├── extension_platform/
│   └── platform_services/
├── extension_contracts/
├── business_capabilities/
│   └── sample_operations/  # 示例能力实现
└── applications/
```

- **Core Platform**：Runtime、Tool Gateway、Policy、插件生命周期和共享平台服务。
- **Extension Contracts**：工具、能力、策略、事件、UI Extension 和 Runtime Binding 契约。
- **Business Capabilities**：客服、审批、知识、记忆及其他领域能力。
- **Applications**：API、Worker、Seed 和依赖组合入口。平台运行时接口集中在 `applications/platform_runtime/api/`（`routes` 路由面、`schemas` 请求响应模型、`deps` 服务组访问器、`authorization` 平台面属主校验、`execution_credentials` 执行凭据生命周期），业务接口在各自 `applications/<business>/` 下；`application_factory` 在挂业务面之前一次性挂平台面（含通知中心与执行凭据），`BusinessRegistry` 只挂各业务面，因此同一套平台接口在单业务入口与多业务入口下都只出现一次。

## 基础平台能力是标配，不设开关闸门

基础平台能力属于系统最低可用标准，不是可选项。授权判定、执行编排、记忆循环、知识检索、Skill 执行、流式投递、观测与事件落库等能力随进程启动即装配、恒定生效；**不存在任何环境变量、配置字段或运营开关可以把它们关闭、降级或改成"只记录不生效"**。

- **异常必须暴露，不得屏蔽**。基础能力不可用是严重系统问题，应让启动失败或让 Run 以稳定错误码失败，由人修复；不允许用开关跳过故障路径，让系统"看起来能用"。
- **不设准入闸门**。不存在 `off / shadow / enforce` 之类的分阶段模式，也不存在 readiness、kill-switch、rollback flag 之类可让已生效能力退回未生效状态的运营闸门。灰度与回滚通过发布和迁移完成，不通过配置。
- **Settings 只描述部署形态与调参**。端点、凭据、作用域、限额、超时、保留期、供应商选择属于此类；区分业务数据与演示数据的种子开关（`seed_*`）也属于此类。它们决定能力如何接线、可用多少资源，不决定能力是否存在。权威表述见 `Settings` 类文档字符串。
- **退役键有护栏**。`backend/tests/test_platform_settings.py` 固定了已删除的 `AGENT_*` 键；由于 `Settings` 使用 `extra="ignore"`，遗留模板行会被静默吞掉，因此新增字段时不得以任何形式把已删除的开关加回。

新增配置字段的评审标准只有一条：**它是否能让某个基础能力不工作、晚工作或只记录不生效？** 只要答案是"能"，这个字段就不允许存在。

## 规划索引

| 模块 | 名称 | 文档 |
|---|---|---|
| agent_config | Agent 配置与发布 | [详细规划](../../backend/src/agent_platform/business_capabilities/agent_config/README.md) |
| agent_runtime | Agent Runtime | [详细规划](../../backend/src/agent_platform/core_platform/agent_runtime/README.md) |
| channel | 渠道接入 | [详细规划](../../backend/src/agent_platform/business_capabilities/channel/README.md) |
| conversation | 会话管理 | [详细规划](../../backend/src/agent_platform/business_capabilities/conversation/README.md) |
| customer_service | 客服业务与流程 | [详细规划](../../backend/src/agent_platform/business_capabilities/customer_service/README.md) |
| human_handoff | 人工客服协同 | [详细规划](../../backend/src/agent_platform/business_capabilities/human_handoff/README.md) |
| knowledge | 知识服务 | [详细规划](../../backend/src/agent_platform/business_capabilities/knowledge/README.md) |
| memory | 客户记忆 | [需求与阶段文档](../requirement/agent-memory/README.md) |
| approval | 审批与待确认动作 | [模块源码](../../backend/src/agent_platform/business_capabilities/approval/) |
| tool_gateway | 工具网关 | [详细规划](../../backend/src/agent_platform/core_platform/tool_gateway/README.md) |
| policy | 策略与权限 | [详细规划](../../backend/src/agent_platform/core_platform/policy_harness/README.md) |
| authorization | 平台统一授权架构 | [架构基线](authorization/authorization-architecture.md) · [English summary](authorization/authorization-architecture.en.md) |
| ai_assistant | AI Assistant 总体与专项设计 | [总体设计](ai-assistant/nexusdesk-ai-assistant-v2.md) · [English summary](ai-assistant/nexusdesk-ai-assistant-v2.en.md) · [权限专项](ai-assistant/assistant-permission-and-capability-v2.md) · [English summary](ai-assistant/assistant-permission-and-capability-v2.en.md) · [平台智能观测](ai-assistant/platform-observability-v2.md) · [English summary](ai-assistant/platform-observability-v2.en.md) |
| access_control | 员工账号与访问控制 | [使用说明](../guides/access-control.md) |
| integrations | 共享集成服务 | [模块源码](../../backend/src/agent_platform/core_platform/platform_services/integrations/) |
| tenant_isolation | 租户隔离与上下文 | [模块源码](../../backend/src/agent_platform/core_platform/platform_services/tenant_isolation/) |
| observability | 运行观测与审计 | [详细规划](../../backend/src/agent_platform/core_platform/platform_services/observability/README.md) |
| evaluation | 质量评测 | [详细规划](../../backend/src/agent_platform/business_capabilities/evaluation/README.md) |
| model_gateway | 模型网关 | [详细规划](../../backend/src/agent_platform/core_platform/platform_services/model_gateway/README.md) |
| open_platform | 开放平台 | [详细说明](../guides/open-platform.md) |
| platform_settings | 平台设置（规划中） | [详细规划](../../backend/src/agent_platform/core_platform/platform_services/platform_settings/README.md) |

每个能力或平台服务规划包含现状、功能优先级、数据归属、接口契约、依赖边界、设计约束、管理台、阶段与验收。模型网关保留详细配置层级设计。platform_settings 按当前范围仅保留配置层级与继承、工单模式与停用两节，不扩展为其他模块的配置中心。

统一契约、共享事务演进及独立交付规则见[模块独立开发与扩展规范](../development/module-development.md)。

## 协作关系

```mermaid
flowchart TD
    Settings[平台设置 · 规划] -. 层级与继承规则 .-> Config
    Settings -. 工单模式与停用规则 .-> Customer
    Channel[渠道接入] --> Customer[客服业务与流程]
    Channel --> Conversation[会话管理]
    Customer --> Conversation
    Customer --> Config[Agent 配置与发布]
    Customer --> Runtime[Agent Runtime]
    Customer --> Handoff[人工客服协同]
    Handoff --> Conversation
    Handoff --> Runtime
    Runtime --> Model[模型网关]
    Runtime --> Tools[受控工具端口]
    Tools --> Gateway[工具网关]
    Tools --> Knowledge[知识服务]
    Tools --> Proposal[业务动作提案端口]
    Eval[质量评测] --> Runtime
    Eval --> Mocks[模拟工具]
    Config -. 发布证据 .-> Eval
```

此图表示职责协作，不能理解为引擎应直接导入所有领域实现。模型及工具经组合入口注入，业务动作提案实现属于 customer_service。authorization 统一定义身份、执行策略、资源授权和数据范围边界；policy_harness 提供现有 ExecutionPolicy 实现，observability 消费各模块事实。评测执行时用模拟工具替换真实执行端口。

平台设置规划仅保留平台／租户／Agent 配置层级与继承规则、工单模式及停用流程。各模块继续拥有自身配置；authorization 统一定义身份、能力/动作、资源授权和数据范围的授权边界，policy_harness 提供现有 ExecutionPolicy 实现，customer_service 负责工单事实及业务执行；不另建通用配置发布中心。

## 状态按领域区分

| 领域 | 当前状态 | 扩展注意事项 |
|---|---|---|
| Run | queued/running/completed/failed/cancelled | 等待输入与检查点恢复为未来设计 |
| 会话 | bot/waiting/human/closed | 人工接管必须约束自动结果提交 |
| 工单 | open/in_progress/resolved/closed | 外部办理的结果未知需独立操作状态 |
| 待确认动作 | pending/confirmed/rejected | 超期目前按 expires_at 判断 |

会话等待人工、业务待确认和 Run 暂停不是同一状态机。当前工单确认在 Run 之外完成，不是 LangGraph 节点级暂停恢复。

## 建设顺序

1. 稳定可信上下文、错误/事件契约及现有会话与运行事务边界。
2. 模型网关在线配置、版本方案及 Agent 绑定已落地首版；继续完善供应商联调、全局额度及工具版本和执行契约。
3. 知识索引、渠道适配、人工坐席、观测查询按各自端口独立扩展。
4. 建立业务操作账本和幂等核查后，建设外部写入及 Runtime 检查点恢复。
5. 完善异步评测、发布门禁、全局额度和运营能力。

先定义端口、数据所有权与假实现，不要求立即拆为微服务。普通 API 调用无需沙箱；未来代码执行应设计独立沙箱边界。Applications 只负责组合，不承载平台或领域实现。

操作说明见[平台使用说明](../guides/platform.md)和 [Runtime 文档](runtime.md)。当前实现以代码和各模块 README 第 1 节为准，测试覆盖以 CI 实际运行结果为准；规划文档不新增可调用接口，也不改变现有数据库。

早期模块交付、实施进度和阶段验证记录见[历史文档归档](../archive/README.md)，不代表当前交付或测试状态。

工单目标结构见 [通用工单设计 v1](../../backend/src/agent_platform/business_capabilities/customer_service/TICKETING.md)：固定主表、JSONB 业务详情、独立过程记录；直接切换迁移已准备，现有工单读写已接入；类型设计器及自定义字段编辑仍待实现。
