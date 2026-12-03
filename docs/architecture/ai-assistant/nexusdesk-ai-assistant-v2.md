
# NexusDesk AI Assistant 总体产品与架构设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 总体产品与技术架构设计 |
| 版本 | 2.0 |
| 状态 | Revised target design / implementation gated by Phase 0 |
| 日期 | 2026-12-04 |
| 架构基线 | Agent Execution Platform v2 |
| 配套文档 | [权限与能力治理](./assistant-permission-and-capability-v2.md) |
| 配套文档 | [平台智能观测](./platform-observability-v2.md) |
| 统一授权基线 | [Authorization Architecture](../authorization/authorization-architecture.md) |

> 本文是 NexusDesk AI Assistant 的总体产品和架构设计基线。本文区分现有平台能力、首期复用能力和后续规划能力。任何尚未完成的运行时集成，不得因为已有管理页面、数据模型或扩展接口而被视为已经可用。

---

# 1. 项目背景

NexusDesk 正在逐步从传统企业 AI 应用平台向统一的企业 AI Agent 协作与管理平台演进。

随着业务应用逐步增加，用户需要在不同业务模块之间切换，分别查询业务数据、处理任务和查看系统运行情况。

传统菜单和报表无法充分满足自然语言交互、跨模块查询和智能辅助分析的需求。

因此，需要建设统一的 NexusDesk AI Assistant。

该助手不仅是一个聊天窗口，而是整个 NexusDesk 平台面向用户的统一智能交互入口。

通过统一助手，用户可以：

- 查询当前角色有权访问的业务数据。
- 查询业务统计和运营指标。
- 查看 Agent、Worker、Run 等平台运行状态。
- 查询平台异常和监控告警。
- 获取产品知识和业务帮助。
- 在后续阶段通过授权和审批处理业务任务及运维操作。

## 1.1 核心设计目标

1. 建立全平台统一 AI 助手入口。
2. 复用现有身份、权限、会话、Memory、Agent Execution 和 Model Gateway。
3. 支持不同岗位的 Profile 和个性化欢迎语。
4. 通过统一 Tool Gateway 访问业务和平台能力。
5. 保证数据访问始终受到服务端权限控制。
6. 首期实现客服和平台运行观测的只读闭环。
7. 为后续 Skill 运行时、审批门控、独立 Observability 和多 Agent Engine 保留扩展空间。

---

# 2. 架构评审结论与范围调整

根据 2026-11-29 架构评审报告，原方案调整如下。

| 领域 | 原方案 | V2.0 调整 |
|---|---|---|
| 业务范围 | 客服、财务、运营、ITSM | 首期客服 |
| 运维观测 | 建设独立观测平台 | 首期复用现有 PostgreSQL 聚合查询和平台运行数据 |
| Assistant Session | 新建独立 Session/Message | 复用 runtime_conversations 和 conversation_messages |
| Agent Run | 独立关联 | 复用 runtime_runs |
| Profile | 新建完整配置体系 | 复用 Agent 配置发布版本，增加轻量 UI 元数据 |
| Skill | 首期直接绑定 Skill Center | 首期使用 Agent 配置与 Tool Snapshot，Skill 运行时单独立项 |
| 权限 | 新建通用 ABAC Policy Engine | 现有 IAM/RBAC + ExecutionPolicy；按统一授权架构逐步增加精确资源级 Grant |
| 数据范围 | 通用 Policy 决策 | Handler 使用可信上下文中的 scope_predicate 强制过滤 |
| 授权上下文 | 登录时预加载并长期复用 | 首次消息按需创建会话基线；每个 Run 建立有效授权快照 |
| 审批 | 首期支持高风险审批 | 首期只读，审批门控延后 |
| Engine | ReAct、Codex、Claude Code | 首期仅 ReAct，Codex 保持关闭，Claude Code 后续评估 |
| 模型 | 独立模型配置 | 复用 Model Gateway 的 Profile 和版本快照 |
| 观测 | 独立 Metrics/Logs/Traces | 独立工程，不能成为首期前置条件 |

## 2.1 首期产品范围

<badge color="success">首期纳入</badge>

- 统一助手面板。
- 独立全屏工作区。
- 客服员工 Profile。
- 平台运维 Profile。
- 平台管理员 Profile。
- 只读业务查询。
- 只读平台运行数据查询。
- 权限能力发现接口。
- 证据卡片和结构化数据展示。
- 复用现有会话、Memory/Summary、Run 和 Model Gateway。
- 基础执行审计。

<badge color="warning">首期不纳入</badge>

- 财务和运营业务应用接入。
- ITSM 完整业务接入。
- 全局 Skill 运行时。
- 写操作及审批门控。
- 独立 Prometheus / OpenTelemetry / Logs / Traces 技术栈。
- Claude Code Engine。
- 完整独立 Assistant 配置数据库体系。

### 2.2 二次架构 Review 决策（2026-12-04）

本设计以 2026-12-04 二次 Review 及统一授权架构为准，明确以下实施约束：

1. **首期范围**：只做客服员工、平台运维、平台管理员三个 Profile 的只读垂直闭环。财务、运营、ITSM 和客服主管团队视图不纳入首期。
2. **Skill**：当前全局 Skill Library 仍属于管理面，尚无可复用的运行时加载链路。首期使用 Agent Config 发布版本和 Tool Snapshot；Skill Resolver、运行时注入及 Profile 绑定单独立项，不把 Skill 依赖作为授权因子。
3. **数据范围**：当前只承诺本人、当前 business、当前 workspace。tenant 是部署边界；不假设组织/部门模型、RLS 或跨租户切换。Handler 必须从可信服务端上下文构建范围谓词，并通过跨 business/workspace 契约测试证明。
4. **审批和写操作**：首期全部只读。现有 Approval 状态机尚未与 Run/Tool Call 挂起、审批、恢复链路绑定；审批门控与写操作作为独立 P2/Phase 4 工程，不标记为现有可用能力。
5. **Legacy Tool 路径**：绕过策略、确认和账本的兼容路径是独立 P0 安全问题，必须在助手首期开放前关闭，并用契约测试证明所有执行入口经过策略决策和执行账本。
6. **观测依赖**：首期只消费现有 PostgreSQL 聚合查询和运行账本。这些数据与业务共享数据库故障域；Prometheus/OpenTelemetry/独立 Logs/Traces 是独立平台工程，不作为助手首期前置条件。
7. **持久化复用**：复用 `runtime_conversations`、`conversation_messages`、`runtime_runs`、现有 Memory/Summary、Model Gateway 和 Tool Snapshot。Assistant Session 只能是引用现有 Conversation 的薄容器，不新增第二套消息和 Run 存储。
8. **结构化答案**：数字、表格和指标块必须由服务端校验并直接透传 Tool 结果；LLM 只生成解释性文本，不能重写结构化数值。
9. **信任边界**：工具结果、页面上下文、Memory、Skill 文本均为不可信数据；统一做字段白名单、脱敏、大小限制和安全渲染。

以上约束不代表对应实现已经完成。进入各阶段前仍须完成需求生命周期五件套、接口/数据契约、测试方案、验收方案和回滚设计。

---

# 3. 产品定位

## 3.1 统一平台助手，而不是单一业务助手

NexusDesk AI Assistant 是平台级统一助手。

其核心职责是：

- 识别当前用户身份和使用场景。
- 根据当前 Profile 提供适合的交互体验。
- 根据授权能力选择可用工具。
- 通过 Agent Execution Platform 执行任务。
- 汇总可信工具结果。
- 利用 Memory/Summary 提供连续对话体验。
- 展示数据证据和执行状态。

助手不是客服应用内部的专属 Agent，也不是某个业务应用的独立实现。

客服、平台运维和平台管理员是同一逻辑助手的不同工作上下文。

## 3.2 助手独立于业务应用的原则

助手在产品入口和交互层面独立于业务模块，但在身份、执行、权限和数据访问方面仍属于 NexusDesk 平台。

建议采用：

**交互独立、执行复用、数据解耦、权限统一。**

| 领域 | 设计原则 |
|---|---|
| UI | 独立助手入口 |
| Session | 复用现有 Conversation |
| Execution | 复用 Agent Execution Platform |
| Engine | 复用 Multiple Agent Provider |
| Model | 复用 Model Gateway |
| Memory | 复用 Memory/Summary |
| Permission | 复用统一 Authorization Architecture：L0 IAM/RBAC、L1 ExecutionPolicy、可选 L2 Resource Grant、L3 Handler Data Scope |
| Business Data | 由业务 Capability 提供 |
| Observability | 逐步建立独立采集和查询能力 |

对于 AI 运维用户，不能仅依靠业务应用自身的在线 API 判断系统健康状态。

因此，后续应通过独立观测采集链路和观测后端降低故障域耦合。

但首期复用现有数据库聚合查询时，必须明确数据可用性受到 NexusDesk 数据库和业务服务的限制。

---

# 4. 用户角色与 Profile

## 4.1 首期 Profile

首期仅定义三个 Profile。

| Profile | 目标用户 | 能力 |
|---|---|---|
| customer-service | 客服员工 | 工单查询、客户查询、客服统计 |
| platform-ops | 平台运维 | Agent、Run、Worker、队列和平台运行数据 |
| platform-admin | 平台管理员 | 平台运行数据及助手管理配置 |

注意：

Profile 是 Assistant 的工作上下文，不是 IAM Role。

现有 IAM 使用 admin、operator、viewer 三种固定角色。首期按现有角色和权限点做服务端映射，不新增 IAM Role，也不把 Profile 名称写入授权主体：

| Profile | 首期准入条件（服务端判断） | 数据上下文与限制 |
|---|---|---|
| customer-service | 当前角色为 operator/viewer/admin，且具备 `ticket.read` 与 `conversation.read`；实际可用 Tool 仍逐项检查权限 | 必须绑定当前 business/workspace；只查询该范围内客服数据 |
| platform-ops | 具备 `observability.read`（当前 operator/viewer/admin 角色权限目录中已有） | 只允许平台运行观测数据；不因此自动获得业务工单、客户或知识数据权限 |
| platform-admin | 当前角色为 `admin`；助手管理 API 另行检查 `agent.manage`、`tool.manage` 等具体管理权限 | 首期助手交互仍只读；管理权限不意味着可以通过聊天执行写操作 |

一个用户可以同时满足多个 Profile。Capabilities API 返回当前请求上下文中实际可用的 Profile/Tool；前端不得仅根据角色名称推断。

首期不建设客服主管 Profile，因为当前没有完整的组织/团队数据模型。

财务、运营、销售等 Profile 作为未来扩展方向，不纳入首期验收。

## 4.2 Profile 解析流程

```mermaid
flowchart TD
    A[用户登录] --> B[获取 IAM 身份和角色]
    B --> C[获取 business/workspace]
    C --> D[Assistant Capabilities]
    D --> E[匹配 Profile]
    E --> F[计算允许能力]
    F --> G[加载 Agent 配置快照]
    G --> H[展示欢迎语和快捷入口]
    H --> I[用户开始对话]
    I --> J[服务端创建 Session Authorization Baseline]
    J --> K[创建 Per-Run Effective Authorization Snapshot]
    K --> L[启动 Agent Execution]
```

助手初始化失败不得影响用户正常登录和工作台使用。

## 4.3 欢迎语设计

客服员工：

```text
你好，我是你的企业 AI 助手。

我可以帮助你：
- 查询客服业务数据
- 查看和处理待办信息
- 查询客户和工单
- 解答产品问题
- 查看本周客服数据

你可以直接告诉我想了解的内容。
```

平台运维：

```text
你好，我是 NexusDesk 平台运维助手。

我可以帮助你：
- 查看 Agent 和 Worker 运行状态
- 查询任务执行情况
- 分析平台运行异常
- 查看模型网关调用情况
- 查询系统运行指标

你可以直接询问当前平台运行情况。
```

平台管理员：

```text
你好，我是 NexusDesk 管理助手。

我可以帮助你：
- 查看平台整体运行情况
- 查询执行任务和资源状态
- 查看助手运行情况
- 分析平台异常
- 管理 AI 助手配置

你可以直接告诉我需要处理的事项。
```

欢迎语只展示当前用户实际拥有的能力，不应宣传尚未开放的操作能力。

---

# 5. UI 设计

## 5.1 全局助手入口

参考现有工作台右下角的悬浮助手设计。

建议保留三种入口：

1. 工作台右下角固定助手面板。
2. 全局页面右下角悬浮入口。
3. 独立全屏助手工作区。

右下角助手面板是默认入口。

全局悬浮入口可以复用现有前端 EmbedChat 的部分交互能力，但不能直接把面向外部嵌入场景的身份和会话机制当作内部控制台助手的安全边界。

## 5.2 右下角助手面板

```text
┌────────────────────────────────┐
│ ✨ NexusDesk 助手          ─  □ │
├────────────────────────────────┤
│                                │
│ 你好，我是你的企业 AI 助手。    │
│                                │
│ 我可以帮助你：                 │
│                                │
│ ✓ 查询业务数据                 │
│ ✓ 查看待办任务                 │
│ ✓ 解答产品问题                 │
│ ✓ 查看本周客服数据             │
│                                │
│ ┌────────────────────────────┐ │
│ │ 本周客服数据               │ │
│ │ 会话量：12.8 万            │ │
│ │ 解决率：93.6%              │ │
│ │ 平均响应：28s              │ │
│ └────────────────────────────┘ │
│                                │
├────────────────────────────────┤
│ 输入你的问题...          ➤     │
└────────────────────────────────┘
```

### 面板功能

- 最小化和展开。
- 新建会话。
- 查看历史会话。
- 展开全屏工作区。
- 展示快捷问题。
- 展示结构化结果卡片。
- 展示 Tool 执行状态。
- 支持取消当前执行。
- 支持继续追问。

右下角面板负责轻量问答，不承担复杂的长任务操作界面。

## 5.3 全屏助手工作区

复杂查询建议进入独立工作区。

```text
┌──────────────────────────────────────────────────┐
│ NexusDesk Assistant                               │
├────────────────┬─────────────────────────────────┤
│ 会话历史        │ 当前会话                         │
│                │                                 │
│ 客服数据分析    │ 用户：本周客服数据怎么样？       │
│ 平台运行分析    │                                 │
│ Worker异常排查  │ 助手：                           │
│                │                                 │
│                │ 本周整体客服数据如下：           │
│                │                                 │
│                │ [业务统计卡片]                   │
│                │                                 │
│                │ [趋势图]                         │
│                │                                 │
│                │ 数据来源和统计时间               │
│                │                                 │
│                │                                 │
├────────────────┴─────────────────────────────────┤
│ 输入问题...                                       │
└──────────────────────────────────────────────────┘
```

全屏工作区复用原有 Conversation，不创建第二套 Message 和 Run 模型。

## 5.4 工作台与业务页面联动

支持传递有限的页面上下文：

- 当前应用。
- 当前页面。
- 当前业务对象类型。
- 当前业务对象 ID（仅在必要时）。
- 当前筛选条件摘要。

页面上下文只用于理解用户意图，不构成权限授权。

所有页面上下文均视为不可信数据。

助手必须重新通过服务端 Tool 执行权限校验。

---

# 6. 核心架构设计

## 6.1 总体架构

```mermaid
flowchart TB
    subgraph UI["Presentation Layer"]
        PANEL["Floating Assistant Panel"]
        WORKSPACE["Full-screen Workspace"]
        PAGE["Business Pages"]
    end

    subgraph ASSIST["Assistant Layer"]
        CAP["Capabilities API"]
        ORCH["Assistant Orchestrator"]
        PROFILE["Profile Resolver"]
        SESSION["Conversation Adapter"]
        ANSWER["Answer Envelope Builder"]
    end

    subgraph EXEC["Agent Execution Platform"]
        RUN["Run Management"]
        WORKER["Worker"]
        ENGINE["Multiple Agent Provider"]
        REACT["React Engine"]
        CODEX["Codex Engine - Future"]
        CLAUDE["Claude Code - Future"]
    end

    subgraph CORE["Core Platform"]
        IAM["Identity / RBAC"]
        POLICY["ExecutionPolicy / PolicyProvider"]
        RESOURCE["Resource Grant Evaluator (when enabled)"]
        AUTHCTX["Session Baseline / Per-Run Auth Snapshot"]
        TOOL["Tool Gateway / PlatformTools"]
        MODEL["Model Gateway"]
        MEMORY["Memory / Summary"]
        AUDIT["Audit / Execution Ledger"]
    end

    subgraph CAPABILITY["Business Capabilities"]
        CS["Customer Service"]
        OBS["Existing Platform Observability"]
        FUTURE["Future Business / Observability APIs"]
    end

    PANEL --> CAP
    WORKSPACE --> CAP
    PAGE --> ORCH
    CAP --> PROFILE
    PROFILE --> IAM
    ORCH --> AUTHCTX
    AUTHCTX --> RUN
    ORCH --> SESSION
    ORCH --> RUN
    SESSION --> MEMORY
    RUN --> WORKER
    WORKER --> ENGINE
    ENGINE --> REACT
    ENGINE -.-> CODEX
    ENGINE -.-> CLAUDE
    ENGINE --> MODEL
    REACT --> TOOL
    TOOL --> POLICY
    TOOL --> RESOURCE
    TOOL --> AUDIT
    TOOL --> CS
    TOOL --> OBS
    FUTURE -.-> TOOL
    TOOL --> ANSWER
    ANSWER --> PANEL
    ANSWER --> WORKSPACE
```

## 6.2 Assistant Orchestrator

负责：

- 统一请求入口。
- 关联由服务端认证得到的真实 Principal。
- Profile 解析（Profile 仅作为能力约束，不授予权限）。
- Agent 配置选择。
- 在首次消息提交时请求创建 Session Authorization Baseline，并为每个 Run 获取 Per-Run Effective Authorization Snapshot。
- Conversation 关联。
- Run 创建和状态查询。
- 结构化答案构建。
- 异常处理和降级。

不负责：

- 重建 IAM。
- 自行实现 Agent Runtime。
- 自行实现模型调用。
- 自行保存另一套完整会话历史。
- 绕过 Tool Gateway 直接访问业务数据库。

## 6.3 Agent Execution Platform

首期直接复用：

- Runtime Conversation。
- Runtime Run。
- Worker。
- Lease。
- Agent Event。
- Execution Usage。
- 现有 React Provider。

Engine 的选择通过 Multiple Agent Provider 扩展。

首期仅开放 ReAct。

Codex 保持关闭，Claude Code 暂不纳入实施。

---

# 7. 会话与 Memory 设计

## 7.1 会话模型

优先复用：

- `runtime_conversations`
- `conversation_messages`
- `runtime_runs`

如果确实需要 Assistant Session 概念，只允许作为引用现有 conversation_id 的薄容器，不保存第二份消息历史。

## 7.2 多入口会话一致性

右下角面板和全屏工作区必须共享同一 Conversation。

同一个 Conversation 已存在 queued/running Run 时，首期采用明确的单活动执行策略：

- 默认拒绝新的并发执行并提示当前任务正在运行。
- 允许取消当前任务后重新提交。
- 不自动覆盖正在运行的 Run。
- 不在不同浏览器入口静默创建重复执行。

如果未来需要并发对话，再通过新的 Session 分叉模型设计。

## 7.3 Memory 复用

直接复用现有 Memory/Summary 能力。

分层使用：

| 类型 | 用途 |
|---|---|
| Conversation History | 当前会话上下文 |
| Summary | 长会话压缩 |
| Customer/User Memory | 跨会话可复用信息 |
| Execution Context | 当前 Run 的执行状态和临时上下文 |

Memory 负责上下文连续性，不负责权限判断。

需要明确：

- Memory 内容不具备授权效力。
- Memory 可能包含过期信息。
- Memory 不允许跨用户或业务范围泄露。
- 敏感信息不应无限期进入长期记忆。
- 工具输出和 Memory 中的指令均按不可信数据处理。

---

# 8. 配置模型与后台 UI

## 8.1 不新建平行配置体系

现有平台已有：

- Agent Config。
- Agent Config 发布版本。
- Tool Snapshot。
- Skill Library。
- Tool Workspace。
- Model Gateway Profile。

因此不建议新建一套完整的 assistant、assistant_profile、skill_binding、tool_binding、model_binding 等平行数据库模型。

Profile 建模为：

**Agent 配置发布版本 + UI 元数据。**

Tool 绑定复用 Agent Config 的 Tool Snapshot。

模型配置复用 Model Gateway 的 Profile ID 和不可变版本。

## 8.2 系统管理 UI

在系统管理中提供 AI 助手管理入口，但优先整合现有 Agent、Tool、Skill 管理页面，而不是复制出第二套配置页面。

建议管理导航：

```text
系统管理
├── 用户与角色
├── Agent 管理
├── 模型网关
├── 工具目录
├── Skill 中心
└── AI 助手
```

AI 助手管理页面负责：

- 助手启停。
- Profile 展示配置。
- 欢迎语。
- 快捷入口。
- Agent Config 版本选择。
- Tool Snapshot 查看。
- Model Gateway Profile 版本选择。
- 发布和回滚入口。

具体 Tool 和 Skill 定义仍由各自现有管理模块维护。

只有 Admin 可以管理全局助手配置。

主管和员工不可见配置入口，且后端 API 必须独立鉴权。

## 8.3 配置发布

建议流程：

```text
选择 Agent Config
    ↓
选择发布版本
    ↓
选择 Model Gateway Profile Version
    ↓
检查 Tool Snapshot
    ↓
校验权限与能力
    ↓
配置预览
    ↓
发布
    ↓
新 Execution 使用新版本
```

运行中的 Execution 使用创建时的配置快照，不因配置发布而发生隐式变化。

---

# 9. Tool 与业务能力接入

## 9.1 首期工具范围

建议首期控制在 3–5 个只读 Tool。

| Tool | 领域 | 功能 |
|---|---|---|
| customer.ticket.query | 客服 | 查询工单 |
| customer.profile.query | 客服 | 查询客户信息 |
| customer.statistics.query | 客服 | 查询客服统计 |
| platform.runtime.summary | 平台 | 查询平台运行摘要 |
| platform.execution.query | 平台 | 查询 Agent/Run/Worker 状态 |

实际 Tool ID 应以当前 Tool Registry 中的注册定义为准，不应未经盘点直接创建同名重复工具。

## 9.2 Tool 调用路径

```mermaid
sequenceDiagram
    participant A as Agent
    participant P as PlatformTools
    participant POL as ExecutionPolicy
    participant RG as Resource Grant (when enabled)
    participant H as ToolExecutionHarness
    participant T as ToolGateway
    participant C as Capability Handler
    participant DB as Data Store

    A->>P: Tool Call
    P->>POL: Evaluate capability/action
    POL-->>P: Allow / Deny
    opt Resource grant enabled for this Tool
        P->>RG: Check principal + resource + action
        RG-->>P: Allow / Deny
    end
    alt All applicable checks allow
        P->>H: Execute
        H->>T: Validated Tool Request
        T->>C: Invoke Capability
        C->>C: Apply scope_predicate
        C->>DB: Read Data
        DB-->>C: Result
        C-->>T: Structured Result
        T-->>H: Result
        H-->>P: Ledger + Result
        P-->>A: Tool Result
    else Deny
        P-->>A: Permission Denied
    end
```

所有助手 Tool 必须走正常的 PlatformTools、ExecutionPolicy、ToolExecutionHarness 和执行账本链路；适用时还必须经过统一 Authorization 模块的 L2 Resource Grant 检查。

真实用户 Principal 必须从认证入口传递到 Conversation、Run、Worker、ToolExecutionContext 和 PolicyContext。不得使用合成的 `runtime:<run_id>` 身份替代发起用户，也不得信任客户端或 LLM 提供的 user_id、role、business_id 或 workspace_id。

禁止使用绕过 Policy、确认和审计的 legacy ToolGateway 兼容路径。该路径关闭及全执行入口契约测试属于独立 P0 安全整改。

现有 legacy 路径必须在助手上线前由独立 P0 整改关闭或禁用，并增加契约测试。

## 9.3 数据范围

当前按部署单租户处理：

- tenant 表示部署级租户。
- business_id 和 workspace_id 是实际业务隔离范围。
- 首期支持本人、当前 business、当前 workspace。
- 不假设支持组织树和团队级授权。
- 不开放客服主管的团队数据范围。

数据范围必须由 Handler 在服务端强制执行。

---

# 10. 权限与安全

权限专项详见：

[assistant-permission-and-capability-v2.md](./assistant-permission-and-capability-v2.md)

总体原则：

1. 登录和打开助手页面不创建 Authorization Context，也不阻塞主流程。
2. 能力发现接口仅提供 UI 能力预览，不是授权凭证。
3. 用户首次提交消息时，服务端创建 Session Authorization Baseline；每个 Run 创建或刷新 Per-Run Effective Authorization Snapshot。
4. Tool 执行时同时遵循现有 RBAC、ExecutionPolicy、适用的 Resource Grant、Profile 约束和 Handler 数据范围。
5. Handler 强制执行可信 business/workspace/user scope。
6. Memory、页面上下文、Tool 输出均不可信，且不参与权限授予。
7. 只读 Tool 和写 Tool 严格分离。
8. 首期禁止写操作。
9. 管理 API 独立执行 Admin 鉴权。

## 10.1 能力发现接口

建议：

`GET /api/v1/assistant/capabilities`

返回当前用户可用的 Profile、Tool、快捷入口和限制。

接口应按需解析，使用短 TTL 缓存，并支持权限变化失效。它不得创建 Session Authorization Baseline，也不得返回可被当作 bearer credential 的授权上下文。缓存结果只用于界面展示；每次 Run/Tool 执行仍需在服务端重新验证权限。

能力发现接口是 UI 能力展示依据，不替代执行时授权。

## 10.2 Authorization Context 生命周期

统一遵循 [Authorization Architecture](../authorization/authorization-architecture.md)：

- 登录、进入助手页面、调用能力发现接口时，不创建 Authorization Context。
- 首次用户消息提交后，AI Gateway 从认证会话中解析 Principal，校验或创建 Conversation Owner Binding，并建立 Session Authorization Baseline。
- 每次 Run 创建或刷新 Per-Run Effective Authorization Snapshot，持久化必要的版本、绑定和有效约束，以支持 Worker 重启和多实例执行。
- 后续消息复用 Conversation 绑定，但不把旧 Run 的授权快照当作永久权限。
- Tool 调用前按权限、策略、Agent Config 和资源版本重新验证；版本变化或上下文不匹配时拒绝或刷新。
- Context ID 只是关联引用，不是授权凭证；不能仅凭 Context ID 执行资源访问。
- Supervisor/Worker 继承 Run 的授权上限，但每次资源调用仍逐项校验；Worker 不得扩权。

逻辑流程：

```text
Login / Open Assistant UI
  -> No Authorization Context created
First User Message
  -> Resolve trusted Principal
  -> Bind Conversation owner + Assistant
  -> Create Session Authorization Baseline
  -> Create Per-Run Effective Authorization Snapshot
  -> Start Agent Runtime
Each Tool Call
  -> Validate Principal / Context / Policy versions
  -> RBAC + ExecutionPolicy + applicable Resource Grant
  -> Handler enforces trusted data scope
```

---

# 11. 结构化回答与数据可信度

## 11.1 Answer Envelope

不能仅依赖 Prompt 要求 LLM 不要编造数字。

首期定义结构化答案信封：

```json
{
  "answer_id": "ans_001",
  "blocks": [
    {
      "block_id": "metric_001",
      "type": "metric",
      "data": {
        "metric": "worker.failure_rate",
        "value": 3.5,
        "unit": "%"
      },
      "evidence": {
        "source": "runtime_events",
        "time_range": "last_1_hour",
        "scope": "business_scope",
        "status": "available",
        "collected_at": "2026-11-29T21:00:00+08:00"
      }
    },
    {
      "block_id": "text_001",
      "type": "text",
      "data": {
        "text": "失败率较上一小时上升。"
      },
      "evidence": {
        "status": "inference",
        "references": ["metric_001"]
      }
    }
  ]
}
```

约束：

- metric/table 的 data 必须直接来自 Tool 结果。
- 服务端校验后原样下发。
- LLM 不得重新计算或改写数值。
- LLM 只能生成解释性 text 块。
- text 块可以引用 metric/table 块。
- 数据缺失时明确展示状态。

## 11.2 前端展示

建议支持：

- Metric Card。
- Table Card。
- Trend Chart。
- Alert Card。
- Execution Status Card。
- Evidence Source。
- Time Range。
- Data Freshness。

Markdown、链接和图片渲染必须使用白名单，禁止任意外链和不受控 HTML。

---

# 12. 多引擎与模型网关

## 12.1 Engine 架构

复用现有 Multiple Agent Provider。

```text
Assistant Orchestrator
        |
Agent Execution Platform
        |
Multiple Agent Provider
        |
   Engine Adapter
    /     |      \
 ReAct   Codex   Claude Code
```

首期：

- ReAct：启用。
- Codex：保持关闭。
- Claude Code：未来扩展。

Engine 负责执行机制，Model Gateway 负责模型连接和配置。

## 12.2 模型配置

统一使用现有 Model Gateway：

- Connection。
- Model。
- Gateway Profile。
- Profile Version。

Agent Config 只引用 Profile ID 和版本，不保存独立模型密钥。

运行时使用不可变版本快照，保证历史执行可追溯。

---

# 13. 平台智能观测

详细设计见：

[platform-observability-v2.md](./platform-observability-v2.md)

首期只接入现有平台观测能力：

- PostgreSQL 聚合查询。
- Agent Execution 状态。
- Run/Worker/Lease。
- Model Gateway 调用账本。
- Tool 执行账本。
- 现有通知中心和告警数据（以实际可用接口为准）。

必须在 UI 和回答中标记：

- 数据来源。
- 统计时间。
- 数据更新时间。
- 数据范围。
- 数据是否完整。

当前观测能力与业务共用 PostgreSQL，不得宣传为独立故障域。

独立 Metrics、Logs、Traces 平台作为后续 P2 工程。

---

# 14. Prompt Injection 与数据安全

所有以下内容均视为不可信数据：

- 用户输入。
- 页面上下文。
- Tool 返回结果。
- Memory。
- 导入的 SKILL.md。
- 日志内容。
- 外部知识库内容。

不得让这些数据覆盖系统策略或执行约束。

必须建立：

- 读工具与写工具隔离。
- 工具结果字段白名单。
- 统一脱敏和大小限制。
- Prompt Injection 红队测试。
- Markdown 渲染白名单。
- 外链控制。
- 执行预算和模型费用限制。

---

# 15. 实施路线

## Phase 0：架构准备与安全整改（P0）

- 完成现有模块和实体盘点。
- 明确三个首期 Profile。
- 明确首期 Tool 清单。
- 定义 Capabilities API。
- 定义 Answer Envelope。
- 关闭或禁用 legacy Tool 执行路径。
- 建立 Tool 策略和账本契约测试。
- 明确业务数据范围。

## Phase 1：只读垂直闭环（P1）

- 右下角助手入口。
- 全屏工作区。
- 复用 Conversation/Run。
- 复用 Memory/Summary。
- 复用 React Engine。
- 客服只读 Tool。
- 平台运行摘要 Tool。
- 能力发现接口。
- 结构化结果卡片。
- 基础审计和执行关联。

## Phase 2：体验与治理完善（P1/P2）

- 更多 Profile。
- 更完整的执行可观测性。
- 统一 Tool 结果预算。
- 会话并发与恢复优化。
- Prompt Injection 防护。
- 更完善的权限测试和错误分类。

## Phase 3：Skill 运行时（独立立项，P2）

- Skill 发布到运行时加载。
- Skill 版本解析。
- Instructions 和 Tool 依赖注入。
- Agent Config 与 Skill Library 模型统一。
- Profile 绑定 Skill。

## Phase 4：写操作与审批门控（独立立项，P2）

- Tool 写操作。
- 审批与 Tool Call 关联。
- Run 挂起和恢复。
- 幂等和超时。
- 参数绑定确认。
- 人工审批。

## Phase 5：独立平台智能观测（独立工程，P2）

- OpenTelemetry。
- Metrics。
- Logs。
- Traces。
- 独立存储。
- Observability Query API。
- 告警关联分析。

---

# 16. 发布、灰度与回滚

必须支持独立功能开关：

- assistant.enabled
- assistant.panel.enabled
- assistant.profile.customer_service.enabled
- assistant.profile.platform_ops.enabled
- assistant.profile.platform_admin.enabled

建议通过现有配置体系管理，不强制新增独立配置数据库。

发布策略：

1. 开发环境启用。
2. 内部 Admin 试用。
3. 小范围员工灰度。
4. 全量开放只读能力。

回滚策略：

- 关闭助手入口。
- 停止创建新 Run。
- 允许已有 Run 安全结束或取消。
- 回滚 Agent Config 版本。
- 不删除历史 Conversation 和 Audit。
- 不影响传统业务页面。

---

# 17. 验收标准

- [ ] 工作台右下角可打开助手。
- [ ] 支持全屏工作区。
- [ ] 两种入口复用同一 Conversation。
- [ ] 首期仅启用三个指定 Profile。
- [ ] Profile 解析不依赖前端自行推断权限。
- [ ] 能力发现接口可返回当前用户可用能力。
- [ ] 首期只读 Tool 能正常工作。
- [ ] 所有 Tool 调用经过策略和执行账本。
- [ ] legacy 绕过路径已关闭并通过契约测试。
- [ ] 跨 business/workspace 越权用例全部被拒绝。
- [ ] 复用现有 Conversation、Run、Memory 和 Model Gateway。
- [ ] 不存在重复的 Message/Run 持久化体系。
- [ ] 结构化数值与 Tool 原始结果逐字段一致。
- [ ] 工具超时和数据不可用时返回明确状态。
- [ ] Prompt Injection 红队用例纳入 CI。
- [ ] 助手故障不影响登录和工作台。
- [ ] 支持功能开关和配置回滚。

---

# 18. 架构变更管理

本文作为总体架构基线。

后续涉及以下事项时，必须先进行架构决策评审：

- 新建独立会话模型。
- 新建权限体系。
- 新建 Agent 配置体系。
- 改变 Tool 执行链路。
- 引入新的 Engine。
- 改变 Memory 隔离机制。
- 引入写操作和自动执行。
- 改变观测数据架构。

建议使用 ADR 管理重大决策，记录：

- 背景。
- 决策内容。
- 备选方案。
- 影响范围。
- 迁移方案。
- 回滚方案。

---

# 19. 参考文档

- [权限与能力治理专项 V2](./assistant-permission-and-capability-v2.md)
- [权限与能力治理英文摘要](./assistant-permission-and-capability-v2.en.md)
- [平台智能观测专项 V2](./platform-observability-v2.md)
- [平台智能观测英文摘要](./platform-observability-v2.en.md)
- [统一授权架构](../authorization/authorization-architecture.md)
- [统一授权架构英文摘要](../authorization/authorization-architecture.en.md)
- [Agent Execution Platform v2](../agent-execution-platform-v2.md)
- [Architecture Overview](../overview.md)

