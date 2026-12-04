> [!WARNING]
> **本文件已被 V2.0 设计取代，不再作为实施基线。** 请使用 [总体产品与技术架构 V2.0](./nexusdesk-ai-assistant-v2.md)。授权模型、身份上下文生命周期和执行安全要求以 [统一 Authorization Architecture](../authorization/authorization-architecture.md) 为准。


# NexusDesk AI Assistant 总体产品与技术架构设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 总体产品与技术架构基线 |
| 状态 | Proposed / 待评审 |
| 版本 | 1.0 |
| 目标目录 | `docs/architecture/ai-assistant/` |
| 上游架构 | [`agent-execution-platform-v2.md`](../agent-execution-platform-v2.md) |
| 专项设计 | [权限与能力治理](./assistant-permission-and-capability.md) · [平台智能观测](./platform-observability.md) |

> 本文定义 NexusDesk AI 助手的产品定位、交互体验、模块职责、架构边界和演进路线。文中目标组件不代表均已实现；实施前必须基于目标分支重新盘点现有代码、接口和数据模型。

---

## 1. 背景与建设目标

NexusDesk 正在从单一 Agent 应用向可扩展的企业级 Agent 平台演进。平台包含多个业务应用和公共能力，典型应用包括 AI 客服、AI 财务、AI 运营、AI 运维等。不同岗位需要访问不同业务数据、运营指标和平台运行信息。

传统导航和报表可以提供固定视图，但用户在跨应用查询、异常分析、指标解释和任务协作时，仍需要理解多个页面和业务接口。NexusDesk AI Assistant 旨在提供统一的自然语言入口，使用户能够在其授权范围内查询、分析和处理平台任务。

### 1.1 建设目标

1. 提供平台级、跨业务应用的统一智能交互入口。
2. 根据登录用户、当前应用和有效角色，提供差异化欢迎语、快捷入口、Skill 和 Tool 能力。
3. 支持业务数据、运营统计、Agent 执行数据及基础设施观测数据查询。
4. 复用现有 Skill Center、Tool Catalog、Model Gateway 和 Agent Execution Platform。
5. 复用已有会话摘要和 Memory 注入能力，通过上下文适配层支持不同 Engine。
6. 提供可追溯的数据来源、采集时间、查询范围、工具执行记录和审计信息。
7. 将权限治理和平台观测作为独立专项设计，避免助手内部形成重复的权限或监控体系。

### 1.2 非目标

首期不建设新的 Agent Runtime，不重写 Worker/Lease/Run，不建设第二套 Model Gateway 或 Memory Engine，不让 LLM 直接访问业务数据库，不允许助手绕过现有身份权限系统，也不默认开放自动化高风险运维操作。

---

## 2. 产品定位与设计原则

### 2.1 Platform Intelligence Assistant

NexusDesk AI Assistant 是 Core Platform 上的横向智能交互能力，不隶属于某一个业务应用。它可以被工作台和其他业务页面调用，负责理解用户请求、组织上下文、选择可用 Skill、发起 Agent Execution，并将结果以文本、指标卡片、表格、图表或受控操作的形式呈现。

它不是一个新的业务应用，也不是独立于 NexusDesk 身份、权限、审计和执行治理体系之外的旁路系统。

### 2.2 三层产品关系

| 层次 | 职责 | 示例 |
|---|---|---|
| Platform Intelligence | 跨应用智能入口和平台级能力 | NexusDesk AI Assistant、Assistant Orchestrator |
| Business Applications | 具体岗位和业务流程 | AI 客服、AI 财务、AI 运营、AI 运维 |
| Shared Platform Capabilities | 所有应用共享的基础能力 | IAM、Policy、Skill、Tool、Model Gateway、Agent Execution、Audit |

业务应用继续负责业务页面、业务流程和业务 API。助手通过受治理的 Tool 接口访问这些能力，不替代业务应用本身。

### 2.3 设计原则

- **平台级入口，业务能力分域**：统一交互入口，但不将所有业务逻辑塞入 Assistant。
- **身份和权限由平台决定**：LLM、Skill 和 Memory 都不能授予权限。
- **Skill 指导任务，Tool 执行操作**：Skill 不直接承载 API 凭证和授权逻辑。
- **执行平台复用**：复用 Agent Execution Platform v2 的 Execution Contract、Provider、Worker、Run、Session 等概念。
- **模型调用统一治理**：复用 Model Gateway，不在助手内维护独立模型凭证。
- **记忆能力复用**：优先复用已有 Summary / Memory 注入能力，新增适配层而非另造 Memory Engine。
- **数据可验证**：重要数据回答附带来源、范围、时间和状态。
- **只读优先**：先完成查询和分析，再逐步开放受审批约束的写操作。
- **模块化单体优先**：先建立清晰模块边界，不以助手建设为理由提前拆微服务。

---

## 3. 用户、角色与使用场景

### 3.1 典型角色

| Profile | 典型角色 | 主要关注内容 | 典型能力 |
|---|---|---|---|
| Customer Service | 客服员工 | 我的工单、客户服务、待办 | 工单查询、客户服务知识 |
| Customer Manager | 客服主管 | 团队效率、服务质量、团队工单 | 团队统计、服务分析 |
| Finance | 财务人员 | 收入、支出、对账、财务待办 | 财务报表查询、对账分析 |
| Operations | 运营人员 | 用户增长、业务转化、Agent 使用情况 | 运营统计、趋势分析 |
| DevOps | 运维人员 | Agent、Worker、Queue、服务和基础设施状态 | 平台监控、告警分析、诊断 |
| Platform Admin | 平台管理员 | 平台配置和运行治理 | 管理能力；仍受高风险操作策略约束 |

Profile 是助手体验和能力组合的配置，不是新的身份角色。Profile 与现有角色、应用、租户的映射由权限专项定义。

### 3.2 角色化欢迎语和快捷入口

登录后，助手根据服务端返回的有效 Profile、允许使用的能力和当前应用上下文，展示欢迎语及快捷入口。例如客服员工可以看到：

- 查询业务数据
- 处理待办任务
- 解答产品知识
- 查看本周客服数据

快捷入口必须由服务端授权结果驱动，不允许仅凭前端隐藏菜单或 LLM 自行推断权限。

---

## 4. UI 与交互设计

### 4.1 入口形态

采用“工作台右下角常驻面板 + 全局悬浮入口 + 可展开完整对话工作区”的组合模式。

1. **工作台**：参考现有工作台右下角助手卡片，默认展示简短欢迎语、能力介绍、快捷提问和输入框。
2. **其他业务页面**：右下角固定悬浮入口，点击展开相同助手面板。
3. **全屏/完整对话**：从面板进入独立聊天工作区，适合长对话、复杂分析和多任务查看。
4. **窄屏设备**：展开为大尺寸抽屉或全屏页面。

工作台嵌入卡片不应挤压关键业务指标；展开面板不应遮挡关键业务操作。面板支持最小化、关闭和会话恢复。

### 4.2 页面上下文

前端可以向 Assistant Session 提供当前页面的上下文，例如：

```json
{
  "application": "AI Operations",
  "page": "Agent Detail",
  "resource_type": "Agent",
  "resource_id": "agent_001"
}
```

页面上下文仅作为意图理解的辅助信息。服务端必须重新验证资源访问权限，不能将客户端传入的 resource_id 视为授权证明。

### 4.3 工作台改造

工作台继续展示业务应用自己的首页内容，并增加或调整：

- 顶部全局搜索、通知和用户信息。
- 当前业务应用切换入口。
- 当前应用的 KPI、趋势图和业务概览。
- 待办事项。
- AI 员工/Agent 工作状态。
- 系统运行概况。
- 右下角 NexusDesk 助手面板。

不同应用显示不同业务首页。静态工作台数据和助手查询必须复用同一套业务服务和权限规则，避免页面与助手返回不同的数据范围。

### 4.4 助手面板组成

| 区域 | 内容 |
|---|---|
| Header | 助手名称、当前 Profile/应用、连接状态、展开/最小化 |
| Welcome | 角色化欢迎语和能力介绍 |
| Quick Actions | 当前用户可用的快捷查询和操作 |
| Conversation | 对话消息、表格、指标卡片、图表、执行状态 |
| Evidence | 数据来源、统计周期、更新时间、数据范围 |
| Input | 文本输入、附件（如后续支持）、发送和停止 |

### 4.5 结构化回答

回答业务指标或监控指标时，尽量返回结构化数据，而不是让 LLM 自由编造数字。建议展示：

- 指标名称、数值和单位。
- 统计周期或时间窗口。
- 数据来源。
- 采集时间或更新时间。
- 数据范围/租户范围。
- 查询状态：成功、部分成功、超时、不可用或无数据。
- 适用时提供进入原始业务页面或监控页面的链接。

如果数据源不可用或数据过期，必须明确说明，不能将“未查询到”解释为“系统正常”。

---

## 5. Assistant 配置与 Profile

### 5.1 单一逻辑助手，多 Profile

首期采用一个逻辑助手标识，例如 `nexusdesk-assistant`，通过多个 Assistant Profile 提供岗位化体验。避免为每个岗位创建完全独立的助手实例，导致配置、会话、监控和维护重复。

Profile 可配置：

- 显示名称、描述、头像、欢迎语。
- 适用应用和角色映射。
- 允许使用的 Skill。
- 允许使用的 Tool（作为配置白名单，不代替实时授权）。
- Engine Provider / Runtime 配置引用。
- Model Gateway 配置方案引用。
- 上下文策略和记忆策略引用。
- 快捷提问和推荐操作。
- 启用状态、版本和发布状态。

一个用户可能拥有多个角色。Profile 选择应基于当前应用、有效角色和显式映射规则，不能简单无条件合并所有角色权限。

### 5.2 管理后台

在“系统管理”下新增“AI 助手”管理 Tab，仅 Admin 级别可见和配置。服务端 API 仍必须执行 Admin 授权，不能只依赖前端菜单隐藏。

建议子页面：

| 子页面 | 内容 |
|---|---|
| 概览 | 助手状态、调用量、成功率、耗时和错误 |
| 基本配置 | 名称、描述、欢迎语、全局行为约束 |
| Engine 配置 | Runtime Provider、Engine/Protocol、能力要求 |
| 模型方案 | 引用现有 Model Gateway 配置 |
| Skill 绑定 | Skill 选择、版本、状态和兼容性 |
| Tool 绑定 | Tool 白名单、风险等级和策略引用 |
| Profile 管理 | 角色/应用映射、欢迎语、快捷入口 |
| 会话与执行 | 会话、Execution、工具调用详情 |
| 审计与监控 | 操作审计、安全事件和运行指标 |

### 5.3 配置发布

配置修改应支持草稿、校验、发布和回滚。发布时记录配置版本快照。正在运行的 Execution 应使用创建时解析出的配置和策略快照；新任务使用新版本。不得静默修改历史执行记录的配置含义。

---

## 6. 核心模块与职责边界

### 6.1 Assistant Orchestrator

负责接收用户请求、读取有效会话上下文、进行意图/能力路由、选择 Skill、创建 Agent Execution、组织结果和返回前端。它不实现具体 Engine 的推理循环，也不直接查询业务数据库。

### 6.2 Assistant Session

表示用户与 NexusDesk Assistant 的产品级会话。负责会话标题、消息、当前 Profile、页面上下文引用、摘要和生命周期。

### 6.3 Agent Execution Platform

复用 `agent-execution-platform-v2.md` 中的 Execution Contract、Engine/Protocol/Adapter Registry、Orchestrator、Worker、Run、Engine Session、Runtime Host 等能力。

概念关系：

| 实体 | 职责 |
|---|---|
| Assistant Session | 用户与平台助手之间的长期交互会话 |
| Agent Execution | 为处理某个用户请求发起的一次执行 |
| Run | 当前 v2 基线中一次 Execution 尝试的运行时记录 |
| Engine Session | 特定 Engine 持有的原生会话，可选且 Engine-specific |
| Tool Execution | 一次具体 Tool 调用的记录 |

一个 Assistant Session 可以产生多个 Agent Execution；一次 Agent Execution 对应一次或按平台执行模型产生的多个 Run；Engine Session 是否持久化取决于 Engine 能力。不要把 Assistant Session 和 Engine Session 混为一谈。

### 6.4 Skill Center

维护版本化的任务指导、领域知识和工具依赖声明。Skill 不保存长期凭证、不决定用户授权，也不直接连接业务数据库。

### 6.5 Tool Catalog 与 Tool Gateway

Tool Catalog 管理工具定义、输入输出 Schema、处理器/API 绑定、风险等级、必需权限、数据范围策略、超时和重试约束。

Tool Gateway 是工具调用的统一执行入口，负责身份传播、授权校验、参数约束、限流、执行、审计、结果规范化和错误映射。

### 6.6 Context Builder / Memory Adapter

把当前用户上下文、Assistant Session 历史/摘要、已有 Memory 能力和页面上下文组装成执行上下文。通过 Engine-specific Adapter 将上下文转换为目标 Engine 可接受的形式。

### 6.7 Model Gateway

继续复用现有模型网关。Assistant/Profile 仅引用配置方案，不复制 API Key、模型供应商凭证或网关路由实现。

---

## 7. Skill 与 Tool 设计

### 7.1 Skill 分类

| 领域 | Skill 示例 | 目标 |
|---|---|---|
| 客服 | `customer-service`、`customer-analytics` | 工单、客户服务、满意度分析 |
| 财务 | `finance-analysis`、`reconciliation-query` | 财务统计、对账查询 |
| 运营 | `operations-analysis`、`agent-usage-analysis` | 运营指标、Agent 使用情况 |
| 运维 | `platform-observability`、`agent-diagnostics` | 运行指标、告警、异常分析 |

### 7.2 Skill 定义建议

```yaml
name: platform-observability
version: 1.0.0
description: 查询平台运行状态、Agent/Worker/Queue 指标及告警
instructions:
  - 优先使用指定数据源和时间窗口
  - 对异常指标进行关联分析
  - 必须展示来源、采集时间和查询范围
  - 不允许编造监控数据
  - 数据不可用时明确说明
tools:
  - agent.execution.query
  - worker.status.query
  - queue.metrics.query
  - system.alert.query
```

`tools` 是 Skill 的依赖声明，不是授权凭证。最终可用 Tool 由 Policy Engine 根据用户、租户、角色、Profile、资源范围和当前操作实时决定。

### 7.3 Tool 分类

- Business API：客服工单、财务报表、运营统计等。
- Platform API：Agent、Run、Worker、Queue、Model Gateway 状态等。
- Infrastructure API：Metrics、Logs、Traces、Alerts 等外部观测数据。

工具定义应包括 Tool ID、描述、Input/Output Schema、Handler/API、Required Permissions、Data Scope Policy、Risk Level、Timeout/Retry、Audit Policy 和 Status。

---

## 8. 权限与安全边界

总体采用“登录预加载 + 请求预判 + 执行时实时授权”的模式：

1. 登录后获取用户身份、租户、角色、应用访问范围和授权上下文。
2. 初始化 Assistant Session 和 Profile，计算可用能力，用于欢迎语和快捷入口。
3. 提问时根据有效权限上下文预判可用 Skill/Tool，尽早提示明显无权限请求。
4. Tool Gateway 执行前重新授权，并由服务端强制数据范围过滤。
5. 高风险写操作进入审批/确认流程。
6. 记录用户、会话、Execution、Skill、Tool、资源范围和结果审计。

登录时权限快照仅用于体验和预判，不能作为长期授权凭证。权限撤销、角色切换、租户切换和应用切换应触发上下文刷新。详细规则见 [权限与能力治理专项设计](./assistant-permission-and-capability.md)。

### 8.1 操作风险分级

| 风险 | 示例 | 默认策略 |
|---|---|---|
| Read | 查询、统计、查看日志/告警 | 授权后自动执行 |
| Low Write | 创建工单、添加备注 | 按业务策略确认或自动执行 |
| High Write | 重启服务、删除数据、修改生产配置、批量操作 | 人工审批/二次确认，强审计 |
| Privileged Execution | Shell、代码执行、凭据访问 | 隔离运行环境、最小权限、显式策略 |

---

## 9. 记忆与上下文管理

### 9.1 三类上下文

| 类型 | 内容 | 用途 |
|---|---|---|
| Conversation Context | 当前会话消息、摘要、任务进度 | 维持多轮对话连续性 |
| Agent Memory | 用户偏好、经确认的长期背景、可复用经验 | 减少重复沟通 |
| Execution Context | 当前用户、租户、角色、权限快照、页面上下文、Run 状态 | 约束本次执行 |

三者必须分离。Memory 不授予权限；历史对话不代表当前数据；实时指标必须查询实时数据源。

### 9.2 复用现有 Memory 能力

Agent Execution Platform v2 已将现有 Context / Summary / Memory 注入适配列为演进内容，并提及现有运行路径中的 `summary_message`、`customer_memory`。Assistant 应优先复用这些能力，通过 Context Builder 和 Memory Context Adapter 统一组装，不新建平行 Memory Engine。

但不能据此假定完整的长期记忆服务、生命周期 API、跨租户治理和管理 UI 已经存在。实施前必须盘点当前实现；缺失的部分以增强现有能力的方式补齐。

### 9.3 Memory 使用规则

- 用户偏好可作为候选长期记忆，例如默认按自然周统计。
- 业务知识和操作步骤优先放在 Skill/Knowledge，不混入用户个人记忆。
- 实时指标、告警和财务数值必须实时查询，不作为长期事实记忆。
- 敏感信息默认不写入长期记忆。
- Memory 读取仍受租户和用户隔离策略控制。
- Memory 召回内容视为上下文数据，不是系统指令；不得覆盖系统策略或权限规则。
- 支持来源、更新时间、过期、纠错和删除策略。

### 9.4 多 Engine 适配

不同 Engine 对上下文、摘要、原生 Session 和 Memory 的支持可能不同。上层只依赖 Context Builder 契约，Engine Adapter 负责映射到具体引擎支持的机制。不得假定 ReAct、Codex、Claude Code 使用完全相同的 Memory Injection 方式。

---

## 10. 数据访问与平台智能观测

### 10.1 数据来源分层

| 数据域 | 来源 | 访问方式 |
|---|---|---|
| 业务数据 | 客服、财务、运营业务服务 | 受权限约束的 Business API |
| 平台运行数据 | Agent、Run、Worker、Queue、Model Gateway | 平台内部 API / 事件 / 指标 |
| 基础设施数据 | Metrics、Logs、Traces、Alerts 后端 | 独立 Observability API |

助手不直接访问业务数据库。基础设施观测采集和存储应与被监控业务服务适当隔离，降低系统故障时监控链路同时失效的风险。

### 10.2 数据可信度

每个指标结果尽可能携带：

```json
{
  "metric": "worker.failure_rate",
  "value": 3.5,
  "unit": "%",
  "source": "prometheus",
  "collected_at": "2026-11-29T21:00:00+08:00",
  "time_range": "last_1_hour",
  "scope": "authorized_scope",
  "status": "available"
}
```

此结构为建议示例，不是现有 API 契约。详细采集、存储、查询、告警和可用性要求见 [平台智能观测专项设计](./platform-observability.md)。

---

## 11. 端到端交互流程

### 11.1 登录初始化

```mermaid
sequenceDiagram
    participant U as User
    participant W as Workspace
    participant IAM as IAM/Policy
    participant A as Assistant Service
    participant C as Config/Profile

    U->>W: 登录
    W->>IAM: 获取身份、角色、租户和应用范围
    IAM-->>W: 返回可信身份上下文
    W->>A: 初始化 Assistant Session
    A->>C: 加载助手配置和 Profile
    A->>IAM: 解析当前可用能力
    IAM-->>A: 返回授权结果
    A-->>W: 欢迎语、快捷入口、会话信息
    W-->>U: 展示工作台和助手
```

助手初始化失败不得阻断用户登录或工作台基本功能。

### 11.2 用户提问与 Tool 执行

```mermaid
sequenceDiagram
    participant U as User
    participant A as Assistant
    participant P as Policy Engine
    participant E as Agent Execution
    participant S as Skill Center
    participant T as Tool Gateway
    participant D as Data Source

    U->>A: 提出问题
    A->>P: 预判当前可用能力
    P-->>A: 可用 Skill/Tool 和限制
    A->>E: 创建 Execution
    E->>S: 加载匹配 Skill
    S-->>E: 返回任务指导和 Tool 依赖
    E->>T: 调用 Tool
    T->>P: 执行时实时授权
    P-->>T: 允许/拒绝及数据范围策略
    T->>D: 查询或执行
    D-->>T: 结构化结果
    T-->>E: 返回结果和执行证据
    E-->>A: 返回 Execution 结果
    A-->>U: 展示答案、图表、来源和状态
```

### 11.3 异常处理

- 权限不足：在执行前尽早提示，不调用被禁止的 Tool。
- Tool 超时：返回部分结果或明确失败，不伪造完整答案。
- 数据源不可用：标记不可用，不将空结果解释为正常。
- Engine 失败：按执行平台错误分类和重试策略处理。
- 用户取消：取消当前 Execution，并保留会话历史。
- 权限变化：重新评估当前会话后续执行能力。

---

## 12. 核心数据模型建议

以下为逻辑模型，不代表当前数据库已有这些表。具体字段、主键和迁移方式由实施阶段结合现有 Schema 决定。

| 实体 | 职责 |
|---|---|
| assistant | 逻辑助手基础配置 |
| assistant_profile | 岗位/场景配置 |
| assistant_profile_binding | Profile 与角色、应用映射 |
| assistant_skill_binding | Profile 与 Skill 版本绑定 |
| assistant_tool_binding | Profile 与 Tool 白名单配置 |
| assistant_engine_binding | Profile 与 Engine/Protocol 配置引用 |
| assistant_model_binding | Profile 与 Model Gateway 方案引用 |
| assistant_session | 用户与助手的会话 |
| assistant_message | 会话消息 |
| assistant_execution | 助手请求与 Agent Execution 的关联 |
| assistant_execution_tool | Tool 调用关联与执行摘要 |
| assistant_audit_log | 助手相关安全审计 |

不在 Assistant 模块重复存储权威角色权限。用户、租户、角色和授权决策由现有 IAM/Policy 服务负责。

---

## 13. API 与模块契约建议

初期可以在模块化单体内部定义服务接口，不要求立即拆成独立 HTTP 微服务。

| 契约 | 方向 | 主要职责 |
|---|---|---|
| `AssistantSessionService` | UI → Assistant | 创建/恢复会话、更新页面上下文 |
| `AssistantMessageService` | UI → Assistant | 提交消息、停止执行、获取响应 |
| `AssistantProfileResolver` | Assistant → IAM/Config | 解析当前 Profile 和有效能力 |
| `ContextBuilder` | Assistant → Context/Memory | 组装执行上下文 |
| `SkillResolver` | Assistant → Skill Center | 解析可用 Skill 和版本 |
| `ToolGateway` | Engine → Tools | 受控工具执行 |
| `PolicyDecisionService` | Gateway → Policy | 实时授权和数据范围决策 |
| `AgentExecutionService` | Assistant → Execution Platform | 创建/查询/取消 Agent Execution |
| `ModelGateway` | Engine → Model Gateway | 统一模型调用 |
| `ObservabilityQueryService` | Tool → Observability | 查询指标、日志、链路和告警 |

接口必须传播可信的用户、租户、会话、Trace 和审计上下文。客户端不得自行指定最终权限、Effective Capability 或内部凭据。

---

## 14. 可观测性、审计与运行治理

Assistant 自身也需要被观测：

- 会话创建量、活跃会话量。
- 请求量、响应耗时、成功率、失败率。
- Skill 路由命中率和加载失败率。
- Tool 调用量、耗时、错误率。
- Engine / Model Gateway 用量与成本。
- 用户取消、超时和重试。
- 权限拒绝和审批等待。
- 上下文/Memory 召回耗时和异常。

日志不得记录不必要的敏感消息正文、凭据或完整客户隐私数据。审计事件应记录谁在何时通过哪个 Profile、Skill 和 Tool 访问了什么资源，以及授权和执行结果。

---

## 15. 非功能性要求

| 领域 | 要求 |
|---|---|
| 安全 | 身份可信、租户隔离、最小权限、工具执行授权 |
| 可用性 | Assistant 故障不影响核心工作台和业务页面 |
| 可追溯 | 会话、Execution、Run、Tool、Trace 可关联 |
| 可扩展 | Skill、Tool、Engine Provider 可独立演进 |
| 可维护 | 模块化单体、稳定契约、配置版本化 |
| 性能 | 登录初始化异步；Skill 按需加载；权限缓存有失效策略 |
| 成本 | Token、模型调用和 Tool 调用可统计 |
| 正确性 | 数据源、时间范围和数据缺失状态明确 |
| 可恢复 | 取消、超时、重试和会话恢复语义明确 |

具体 SLO、保留周期和容量指标由专项设计及实际负载测试确定，不在总体文档中虚构固定数值。

---

## 16. 分阶段实施路线

### Phase 0：基线盘点与契约确认（P0）

- 盘点当前 IAM、角色、应用权限和数据范围接口。
- 盘点 Skill Center、Tool Catalog 和现有工具执行路径。
- 盘点现有 Memory、`summary_message`、`customer_memory` 和会话模型。
- 盘点 Agent Execution Platform v2 的实际实现状态。
- 明确 Assistant Session 与现有 Conversation 的关系。
- 形成模块依赖图和兼容性清单。

### Phase 1：基础助手（P0）

- 工作台常驻助手面板和全局悬浮入口。
- 单一逻辑 Assistant。
- Assistant Profile。
- 登录权限上下文初始化。
- ReAct Engine 接入现有 Execution Platform。
- Model Gateway 方案引用。
- 会话、消息、执行关联。
- 只读 Tool Gateway 与基础审计。
- 基础 Session Summary / Memory Adapter。

### Phase 2：业务能力接入（P0）

- Skill Center 绑定和版本管理。
- Tool Catalog 业务 API 接入。
- 客服、财务、运营只读 Skill。
- 结构化指标卡片、表格和图表。
- 数据来源、更新时间和数据范围展示。
- 角色差异化快捷入口。

### Phase 3：平台运维观测（P1）

- 接入 Agent、Worker、Run、Queue 运行数据。
- 建立独立 Metrics / Logs / Traces / Alerts 查询链路。
- 运维 Skill 和告警分析。
- 关联业务事件与平台运行指标。
- 监控数据完整性和失效提示。

### Phase 4：高级执行（P2）

- 根据 Execution Platform 能力和安全成熟度接入其他 Engine。
- 人工审批和受控写操作。
- 多 Agent 协作和复杂任务规划。
- 自动报告和受控运维自动化。

### 首期范围建议

首期只实现一个逻辑 Assistant、少量 Profile、ReAct Engine、只读 Skill/Tool、统一权限校验、会话与审计、基础结构化展示。Codex/Claude Code 的助手场景、自动运维、多 Agent 协作和长期记忆增强不应阻塞首期。

---

## 17. 验收标准

- [ ] 工作台右下角可显示角色化助手面板。
- [ ] 其他业务页面可通过全局悬浮入口调用助手。
- [ ] 页面切换不会意外丢失 Assistant Session。
- [ ] Profile 根据当前应用和有效角色解析。
- [ ] 助手初始化失败不阻断工作台。
- [ ] 助手只暴露当前用户可用的 Skill/Tool。
- [ ] Tool 执行时进行实时授权和数据范围过滤。
- [ ] 助手复用现有 Agent Execution Platform 和 Model Gateway。
- [ ] 不新建平行 Memory Engine。
- [ ] Assistant Session、Engine Session 和 Run 生命周期分离。
- [ ] 结构化数据包含来源、时间范围和状态。
- [ ] 助手不直接访问业务数据库。
- [ ] 高风险操作需要人工审批/确认。
- [ ] Assistant、Execution 和 Tool 调用可审计。
- [ ] 业务观测链路与被监控业务服务适当隔离。

---

## 18. 相关专项文档与维护规则

- [权限与能力治理专项设计](./assistant-permission-and-capability.md)：定义身份、RBAC/ABAC、Profile 授权、Skill/Tool 权限、数据范围、审批和审计。
- [平台智能观测专项设计](./platform-observability.md)：定义业务/平台/基础设施数据采集、存储、查询、告警和隔离。
- [Agent Execution Platform v2](../agent-execution-platform-v2.md)：定义 Engine、Protocol、Adapter、Execution Contract、Worker、Run、Session、Runtime Host 等底层执行架构。

当专项文档与总体文档发生冲突时，应先提出架构决策变更并同步更新引用，不得在专项中静默改变总体模块边界。所有实施任务必须在开发前核验目标分支当前实现，区分“已存在”“待增强”和“规划新增”。
