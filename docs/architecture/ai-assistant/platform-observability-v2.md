

# NexusDesk Platform Intelligence / Observability 专项设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 平台智能观测专项设计 |
| 版本 | 2.0 |
| 状态 | Revised target design / implementation gated by Phase 0 |
| 日期 | 2026-12-04 |
| 上位文档 | [NexusDesk AI Assistant 总体设计](./nexusdesk-ai-assistant-v2.md) |
| 权限专项 | [Assistant Permission and Capability](./assistant-permission-and-capability-v2.md) |
| 统一授权基线 | [Authorization Architecture](../authorization/authorization-architecture.md) |

> 本文定义 NexusDesk 平台运行观测能力及其与 AI Assistant 的集成方式。根据当前代码评审结果，现有系统尚未具备标准 Prometheus/OpenTelemetry/独立 Logs/Traces 存储体系。因此，本设计采用渐进式建设，首期复用现有运行数据，独立观测平台作为后续平台工程。

---

# 1. 建设背景

NexusDesk AI Assistant 的一个重要目标是为平台运维人员提供统一的自然语言监控和分析入口。

例如：

- 当前平台运行是否正常？
- 有多少 Agent 正在执行？
- 哪些 Worker 已经失联？
- 最近一小时任务失败率是多少？
- 哪些 Run 执行超时？
- 模型网关是否存在请求异常？
- 当前平台是否存在明显的运行瓶颈？

如果助手只依赖业务应用自身的查询 API，那么当业务服务出现故障时，查询链路可能同时受到影响。

因此，需要逐步建设独立的平台智能观测能力。

但根据当前代码评审结果：

- 已存在基于 PostgreSQL 的聚合观测查询。
- 已存在 Agent Execution 和 Run/Worker 运行状态。
- 已存在 Model Gateway 调用记录。
- 已存在 Tool 执行账本。
- 已存在通知和部分监控能力。
- 尚未发现标准 Prometheus/OpenTelemetry 技术栈。
- 尚未发现独立 Metrics、Logs、Traces 存储。

因此，不能把未来规划的独立观测平台当作当前已经具备的基础设施。

---

# 2. 建设目标与范围

## 2.1 建设目标

1. 建立统一的平台运行观测查询入口。
2. 复用现有 Agent Execution 和运行数据。
3. 支持 AI Assistant 查询平台健康和执行状态。
4. 统一观测结果的来源、时间和可信度。
5. 逐步实现业务运行数据和基础设施数据关联。
6. 为独立 Metrics/Logs/Traces 平台保留扩展能力。
7. 保证观测查询遵循统一权限体系。

## 2.2 非目标

首期不要求：

- 部署完整 Prometheus 集群。
- 部署完整 OpenTelemetry Collector 集群。
- 部署独立 Loki/Tempo/Jaeger。
- 建立新的 Run 生命周期模型。
- 重建现有 PostgreSQL 聚合查询。
- 重建现有通知中心。
- 让 AI Assistant 成为唯一告警系统。

---

# 3. 现有能力盘点

根据 2026-11-29 静态代码评审：

| 能力 | 当前状态 | 代码位置 |
|---|---|---|
| PostgreSQL 聚合观测 | 已存在 | `core_platform/platform_services/observability/` |
| Monitoring | 已存在部分能力 | `core_platform/monitoring/` |
| Agent Execution | 已存在 | `core_platform/agent_execution/` |
| Run 状态 | 已存在 | `runtime_runs` |
| Worker/Lease | 已存在 | Agent Execution |
| Agent Events | 已存在 | Agent Execution |
| Model Gateway Ledger | 已存在 | `gateway_calls` |
| Tool Execution Ledger | 已存在 | `tool_calls` |
| 管理审计 | 已存在 | `audit_records` |
| 通知中心 | 已存在部分能力 | Monitoring / Notification |
| Prometheus | 未发现 | 需独立建设 |
| OpenTelemetry | 未发现 | 需独立建设 |
| 独立 Logs Store | 未发现 | 需独立建设 |
| 独立 Trace Store | 未发现 | 需独立建设 |

上述“未发现”是静态代码评审结论，正式实施前应再次检查目标分支和实际部署环境。

## 3.1 当前首期数据来源

首期只允许从现有可信服务获取：

- Agent Execution。
- Run。
- Worker。
- Lease。
- Agent Events。
- Model Gateway 调用记录。
- Tool 执行账本。
- 现有 PostgreSQL 聚合查询。
- 已存在的告警和通知数据。

不通过助手直接访问数据库。

---

# 4. 观测数据分类

建议分为三个数据域。

## 4.1 Business Data

业务事实数据：

- 客服工单。
- 客户信息。
- 客服会话。
- 客服统计。

来源：现有业务 Capability API。

首期客服数据由客服业务应用提供。

财务、运营和 ITSM 不纳入首期。

## 4.2 Platform Runtime Data

平台运行数据：

- Agent。
- Run。
- Worker。
- Lease。
- Queue。
- Engine。
- Tool。
- Model Gateway。
- Execution Usage。

来源：现有 Agent Execution Platform 和平台服务。

这是首期 AI 运维助手的主要数据来源。

## 4.3 Infrastructure Observability

基础设施数据：

- CPU。
- Memory。
- Disk。
- Network。
- Container。
- Database。
- Application Logs。
- Distributed Traces。
- Infrastructure Alerts。

当前不具备完整独立观测后端。

需要在后续独立工程中建设。

---

# 5. 首期观测架构

## 5.1 首期逻辑架构

```mermaid
flowchart TB
    subgraph APP["NexusDesk Existing Platform"]
        API["NexusDesk API"]
        EXEC["Agent Execution"]
        RUN["Runtime Runs"]
        WORKER["Workers / Leases"]
        MODEL["Model Gateway"]
        TOOL["Tool Gateway"]
    end

    subgraph DATA["Existing Data Sources"]
        DB["PostgreSQL"]
        EVENTS["Agent Events"]
        LEDGER["Execution Ledgers"]
        MON["Existing Monitoring"]
    end

    subgraph QUERY["Assistant Observability Access"]
        HANDLER["Platform Capability Handlers"]
        POLICY["ExecutionPolicy"]
        RESOURCE["Resource Grant (when enabled)"]
        SCOPE["Handler Scope Predicate"]
        RESULT["Structured Result Builder"]
    end

    subgraph AI["NexusDesk Assistant"]
        SKILL["Agent Config / Instructions"]
        AGENT["ReAct Engine"]
        UI["Assistant UI"]
    end

    API --> DB
    EXEC --> RUN
    EXEC --> EVENTS
    WORKER --> EVENTS
    MODEL --> LEDGER
    TOOL --> LEDGER
    RUN --> DB
    EVENTS --> DB
    LEDGER --> DB
    MON --> DB

    AGENT --> POLICY
    POLICY --> RESOURCE
    RESOURCE --> HANDLER
    HANDLER --> SCOPE
    SCOPE --> DB
    HANDLER --> RESULT
    RESULT --> AGENT
    SKILL --> AGENT
    AGENT --> UI
```

注意：

该架构并不代表所有运行数据都已经存入同一个 PostgreSQL 表或可以直接通过统一 SQL 查询。

具体数据需要通过现有模块提供的服务接口和 Repository 获取。

首期不允许 Agent 直接生成 SQL 查询。

## 5.2 当前架构限制

首期观测能力与现有业务服务和 PostgreSQL 存在一定耦合。

因此：

- PostgreSQL 故障可能同时影响观测查询。
- 业务服务故障可能影响部分统计能力。
- 历史日志检索能力有限。
- 分布式 Trace 能力尚不完整。
- 无法保证基础设施级实时监控。

助手必须如实展示这些限制。

---

# 6. 首期观测能力

## 6.1 Agent 运行状态

建议提供：

- Agent 数量。
- 启用数量。
- 当前运行数量。
- 执行成功数量。
- 执行失败数量。
- 执行取消数量。
- 执行超时数量。

数据来源：现有 Agent Config 和 Execution。

## 6.2 Run 执行状态

建议提供：

- Run 总数。
- Queued 数量。
- Running 数量。
- Completed 数量。
- Failed 数量。
- Cancelled 数量。
- Timed Out 数量。
- 执行耗时。
- 队列等待时间。

所有统计必须定义时间窗口和状态口径。

不能将 queued、running、failed 等状态混合计算。

## 6.3 Worker 运行状态

建议提供：

- Worker 总数。
- Active Worker 数量。
- Lease 有效数量。
- Lease 过期数量。
- Heartbeat 异常。
- Worker 执行任务数量。

Worker 的在线判定应复用现有 Heartbeat 和 Lease 语义。

不通过简单的数据库记录是否存在判断 Worker 在线。

## 6.4 Model Gateway

建议提供：

- 模型调用总量。
- 成功率。
- 失败率。
- 延迟。
- Token 使用量。
- 模型维度统计。
- Gateway Profile 使用情况。

数据来源：现有 `gateway_calls` 和 Model Gateway 服务。

不得将模型调用记录等同于用户完整对话记录。

## 6.5 Tool Execution

建议提供：

- Tool 调用总量。
- Tool 成功率。
- Tool 失败率。
- Tool 调用耗时。
- Tool 维度调用排行。
- 权限拒绝数量。
- 执行异常分类。

数据来源：现有 `tool_calls` 和 Tool Execution 服务。

## 6.6 客服业务指标

首期允许客服 Profile 查询：

- 工单总量。
- 工单状态分布。
- 客服会话数量。
- 处理完成数量。
- 平均响应时间。
- 客服解决率。

实际指标以当前客服业务 API 支持的字段和统计口径为准。

不得因为工作台 UI 已有指标卡片，就假设后端已经具备对应统计接口。

---

# 7. 观测查询 Tool 设计

## 7.1 首期 Tool 清单

建议优先使用现有 Tool Registry 中已注册的工具。

如缺少相应能力，再通过正常 Tool Catalog 流程补充。

建议逻辑能力：

| Tool | 用途 |
|---|---|
| platform.runtime.summary | 查询平台运行概况 |
| platform.agent.summary | 查询 Agent 统计 |
| platform.execution.summary | 查询 Run 统计 |
| platform.worker.summary | 查询 Worker 状态 |
| platform.model_gateway.summary | 查询模型调用统计 |
| platform.tool.summary | 查询 Tool 调用统计 |

具体 ID 和 Schema 应在实施阶段与现有注册定义核对。

## 7.2 Tool 查询约束

所有查询工具必须：

- 使用固定的指标和字段白名单。
- 使用受控时间窗口。
- 限制返回数量。
- 限制查询复杂度。
- 执行权限检查。
- 执行业务数据范围过滤。
- 返回结构化结果。
- 提供来源和更新时间。

不允许：

- 任意 SQL。
- 任意表名。
- 任意数据库连接。
- 任意 PromQL。
- 任意 LogQL。
- 任意 Shell。
- 任意文件系统读取。

未来高级运维查询需要独立设计专门的安全工具。

---

# 8. 统一查询结果契约

## 8.1 Result Envelope

首期统一返回：

```json
{
  "query_id": "query_001",
  "status": "available",
  "source": "runtime_runs",
  "data": {
    "total": 120,
    "running": 10,
    "completed": 100,
    "failed": 10
  },
  "time_range": {
    "from": "2026-11-29T20:00:00+08:00",
    "to": "2026-11-29T21:00:00+08:00"
  },
  "scope": {
    "business_id": "business_001",
    "workspace_id": "workspace_001"
  },
  "collected_at": "2026-11-29T21:00:00+08:00",
  "freshness": "fresh",
  "partial": false
}
```

该契约是逻辑设计，正式 API Schema 需要单独版本化。

## 8.2 数据状态

统一支持：

| 状态 | 含义 |
|---|---|
| available | 数据可用 |
| partial | 部分数据可用 |
| stale | 数据已过期 |
| unavailable | 数据源不可用 |
| no_data | 查询成功但无数据 |
| error | 查询执行失败 |

重点：

- no_data 不等于正常。
- unavailable 不等于零。
- stale 不得冒充实时数据。
- partial 必须列出缺失的数据来源。

---

# 9. AI 运维助手交互设计

## 9.1 查询流程

```mermaid
sequenceDiagram
    participant U as User
    participant A as Assistant
    participant E as ReAct Engine
    participant T as Tool Gateway
    participant P as ExecutionPolicy
    participant RG as Resource Grant (when enabled)
    participant O as Observability Handler
    participant D as Existing Data Sources

    U->>A: 当前平台运行是否正常？
    A->>E: Execute Request
    E->>T: platform.runtime.summary
    T->>P: Capability/action check
    P-->>T: Allow
    opt Resource grant enabled for this resource
        T->>RG: Principal + resource + QUERY
        RG-->>T: Allow
    end
    T->>O: Query Platform Summary
    O->>D: Read Runtime Data
    D-->>O: Structured Result
    O-->>T: Result Envelope
    T-->>E: Tool Result
    E-->>A: Analysis
    A-->>U: Evidence-based Answer
```

## 9.2 回答模板

建议采用：

```text
平台运行概况

当前状态：正常 / 异常 / 未知

一、执行情况
- Run 总数：
- Running：
- Failed：
- Timeout：

二、Worker 状态
- Active：
- Lease 异常：

三、模型网关
- 请求量：
- 成功率：
- 错误率：

四、异常提示
- 异常项目：
- 影响范围：

数据来源：
统计时间：
数据更新时间：
数据完整性：
```

具体数据必须来自工具结果。

## 9.3 事实与推断分离

例如：

事实：

```text
最近一小时 Run 失败率为 8.5%。
```

推断：

```text
失败率较前一小时有所上升，
可能与 Worker Lease 异常有关。
```

必须分别标注，不能把相关性直接当作根因。

---

# 10. 未来独立 Observability 架构

## 10.1 建设目标

独立观测平台是后续平台工程，而不是助手首期依赖。

未来应实现：

- 独立采集。
- 独立存储。
- 跨服务 Trace。
- 结构化日志。
- 标准 Metrics。
- 告警规则和通知。
- 统一受控查询 API。

## 10.2 目标架构

```mermaid
flowchart TB
    subgraph SOURCE["Data Producers"]
        API["NexusDesk API"]
        EXEC["Agent Execution"]
        WORKER["Worker"]
        MODEL["Model Gateway"]
        INFRA["Infrastructure"]
    end

    subgraph COLLECT["Collection"]
        OTEL["OpenTelemetry SDK / Collector"]
        EXP["Exporters"]
        LOGSHIP["Log Shippers"]
        EVENTS["Agent Events / Outbox"]
    end

    subgraph STORE["Independent Observability Backend"]
        METRICS["Metrics Store"]
        LOGS["Logs Store"]
        TRACES["Trace Store"]
        EVENTDB["Event Store"]
        ALERT["Alert Manager"]
    end

    subgraph ACCESS["Controlled Query Layer"]
        CATALOG["Metric Catalog"]
        QUERY["Observability Query API"]
        POLICY["IAM / ExecutionPolicy"]
        REDACT["Redaction / Scope"]
    end

    subgraph CONSUMER["Consumers"]
        DASH["Dashboards"]
        ASSIST["NexusDesk Assistant"]
        ONCALL["Independent Alert Channels"]
    end

    API --> OTEL
    EXEC --> OTEL
    WORKER --> OTEL
    MODEL --> OTEL
    INFRA --> EXP
    API --> LOGSHIP
    EXEC --> EVENTS
    WORKER --> LOGSHIP

    OTEL --> METRICS
    OTEL --> TRACES
    EXP --> METRICS
    LOGSHIP --> LOGS
    EVENTS --> EVENTDB

    METRICS --> ALERT
    METRICS --> QUERY
    LOGS --> QUERY
    TRACES --> QUERY
    EVENTDB --> QUERY
    ALERT --> QUERY

    CATALOG --> QUERY
    QUERY --> POLICY
    POLICY --> REDACT

    REDACT --> DASH
    REDACT --> ASSIST
    ALERT --> ONCALL
```

## 10.3 技术选型方向

| 能力 | 可评估方案 |
|---|---|
| Metrics | Prometheus 兼容方案 |
| Logs | Loki 或其他日志平台 |
| Traces | Tempo / Jaeger |
| Collection | OpenTelemetry |
| Visualization | Grafana |
| Events | 复用 Agent Events / Outbox |
| Alerts | 独立告警和通知服务 |

这些只是候选技术，不代表当前仓库已安装或部署。

正式选型需要评估：

- 现有部署环境。
- 数据规模。
- 存储成本。
- 保留周期。
- 查询性能。
- 运维复杂度。
- 故障恢复能力。

---

# 11. 未来 Metrics 设计

## 11.1 服务层

- HTTP 请求量。
- 请求成功率。
- 请求延迟。
- 数据库连接池。
- 数据库查询耗时。
- 外部依赖错误率。

## 11.2 Agent Execution

- Run 创建数量。
- Run 成功/失败/超时数量。
- Queue 等待时间。
- Worker 活跃数。
- Lease 过期数量。
- Engine 启动耗时。
- Tool 调用成功率。
- Model Gateway 延迟。

## 11.3 Infrastructure

- CPU。
- Memory。
- Disk。
- Network。
- Container。
- Database。
- Message Queue。

Metrics 标签应保持低基数。

禁止将 user_id、conversation_id、run_id 等高基数字段直接作为普通 Metrics Label。

---

# 12. 未来 Logs 和 Traces 设计

## 12.1 结构化日志

建议统一：

- timestamp
- level
- service
- environment
- trace_id
- span_id
- execution_id
- run_id
- worker_id
- error_code
- message

不记录：

- API Key。
- Access Token。
- Secret。
- 完整凭据。
- 未脱敏客户隐私。
- 不必要的完整 Prompt 和会话内容。

## 12.2 Trace 关联

未来支持：

```text
Assistant Request
    ↓
Assistant Orchestrator
    ↓
Execution Policy
    ↓
Agent Execution
    ↓
Worker
    ↓
Engine Adapter
    ↓
Model Gateway
    ↓
Tool Gateway
    ↓
Business Capability
```

跨异步 Worker 必须传递 Trace Context。

Trace 不应包含敏感业务字段。

---

# 13. 告警体系

## 13.1 告警职责

告警系统独立于 AI Assistant。

助手可以：

- 查询告警。
- 解释告警。
- 关联 Metrics。
- 关联 Logs。
- 关联 Trace。
- 生成排查建议。
- 后续在授权下创建工单。

助手不应成为唯一的告警通知通道。

## 13.2 告警数据

建议包含：

- alert_id
- fingerprint
- name
- severity
- status
- source
- started_at
- resolved_at
- affected_service
- resource
- runbook_url
- correlation_ids

具体契约在独立观测平台建设阶段确定。

---

# 14. 安全与权限

详细授权模型遵循：

- [统一 Authorization Architecture](../authorization/authorization-architecture.md)
- [Assistant Permission and Capability](./assistant-permission-and-capability-v2.md)

基本原则：

1. 观测数据查询遵循统一 L0–L3 授权边界：现有 IAM/RBAC、ExecutionPolicy、适用的资源级 Grant，以及 Handler 的数据范围过滤。
2. Profile 仅限制助手可用能力，不授予平台或业务数据权限。
3. 不允许运维角色默认读取所有业务敏感数据；平台运行数据与业务数据必须分别定义查询范围。
4. 当前按部署单租户处理，按可信 business/workspace/user 上下文限制业务查询；不得虚构组织、部门或团队授权。
5. 观测 Handler 必须从服务端执行上下文获取范围，不能信任 LLM 生成的 scope、时间范围、维度或过滤参数。
6. 日志必须脱敏，Trace 必须过滤敏感字段。
7. 限制时间范围、维度、聚合方式和返回记录数量；未来 Metric Catalog/Query Service 建成后，再引入指标级、维度级和聚合约束。
8. 不开放任意底层查询语言，不允许助手直接访问数据库。
9. Tool 输出必须经过统一预算、字段白名单、脱敏和大小控制。
10. 所有查询操作可审计，拒绝决策和权限版本应可关联到 Run/Tool ledger。

---

## 14.1 Authorization Context

遵循按需创建原则：登录、打开助手页面或查询能力列表时，不创建授权上下文。用户首次提交消息后，由 AI Gateway 建立会话授权基线；每个 Run 创建或刷新有效授权快照。

观测 Tool 执行时必须验证当前 Principal、Conversation/Run 绑定和相关权限版本。Context ID 仅用于关联，不是访问凭证。Worker 重启后从持久化 Run 上下文恢复必要的授权引用，并在执行资源调用前重新校验。

若 Principal、授权上下文或 Handler 所需 business/workspace scope 缺失、过期或不匹配，查询必须失败关闭，不能回退到无范围查询。

---

## 14.2 Data-scope and trust requirements

1. 首期观测查询仅复用现有 PostgreSQL 聚合查询、Run/Worker/Lease、Model Gateway 和 Tool Ledger；不得宣称具有独立 Metrics/Logs/Traces 故障域。
2. 每个观测 Handler 必须从服务端可信 Principal/Authorization Context 解析 deployment tenant、business 和 workspace 范围。当前 tenant 是部署边界，首期不支持组织/部门或跨 tenant 查询。
3. LLM 生成的过滤条件、business/workspace ID、时间范围和资源 ID 都是不可信输入。服务端必须将其与可信上下文求交集；模型参数只能进一步收窄，不能覆盖或扩大授权范围。
4. 运维 Profile 不自动拥有全部业务数据权限。平台运行数据与业务数据分别声明来源、授权要求和允许的聚合粒度；无授权时只返回平台级非敏感聚合或拒绝。
5. 所有查询经过统一 Authorization/ExecutionPolicy 与 Handler 数据范围检查，并关联 `conversation_id`、`run_id`、`tool_call_id`。拒绝和数据不可用均返回显式状态，不回退到无范围查询。

# 15. 故障与降级

| 故障 | 处理方式 |
|---|---|
| PostgreSQL 不可用 | 首期助手明确说明观测查询不可用 |
| Agent Execution 不可用 | 展示数据不可用，不推断正常 |
| Worker 失联 | 根据 Lease/Heartbeat 结果展示 |
| Model Gateway 不可用 | 展示网关状态和错误 |
| Tool 查询超时 | 返回 timeout 状态 |
| 部分查询失败 | 返回 partial 和缺失数据源 |
| 数据过期 | 标记 stale |
| Assistant 故障 | 独立仪表盘和告警仍可用（未来独立观测平台建设后） |

注意：在独立观测平台建设之前，不能保证所有故障都能在助手不可用时被独立发现。

---

# 16. 实施路线

## Phase 0：现有数据盘点（P0）

- 盘点现有 observability 模块。
- 盘点 Monitoring。
- 盘点 Agent Execution。
- 盘点 Run/Worker/Lease。
- 盘点 Model Gateway Ledger。
- 盘点 Tool Ledger。
- 确认每个指标的真实数据来源。
- 定义首期查询范围。

交付物：

- 数据源清单。
- 指标口径清单。
- Tool 清单。
- 查询契约。

## Phase 1：首期只读观测（P1）

- 复用现有聚合查询。
- 建立平台运行摘要 Tool。
- 建立 Agent/Run 查询 Tool。
- 建立 Worker 查询 Tool。
- 建立 Model Gateway 查询 Tool。
- 建立 Tool Execution 查询 Tool。
- 建立统一 Result Envelope。
- 建立数据状态和来源展示。

不建设独立 Metrics/Logs/Traces 存储。

## Phase 2：观测能力完善（P2）

- 补充平台指标口径。
- 优化历史数据聚合。
- 增加数据完整性检查。
- 统一运行事件关联。
- 评估采集和存储需求。
- 制定独立观测平台项目计划。

## Phase 3：独立观测平台（P2，独立工程）

- OpenTelemetry。
- Metrics Collection。
- Structured Logging。
- Distributed Tracing。
- Independent Storage。
- Alert Manager。
- Observability Query API。
- AI Assistant Tool 接入。

## Phase 4：智能诊断（P3）

- 多信号关联分析。
- 异常趋势分析。
- 根因候选排序。
- SLO 分析。
- 容量预测。
- 智能故障报告。
- 审批约束下的运维自动化。

---

# 17. 验收标准

## 首期

- [ ] 所有首期观测数据有明确的数据来源。
- [ ] Run、Worker、Lease 数据可查询。
- [ ] Model Gateway 数据可查询。
- [ ] Tool 执行数据可查询。
- [ ] 现有 PostgreSQL 聚合查询可以通过受控 Tool 访问。
- [ ] Agent 不允许直接执行 SQL。
- [ ] 所有查询经过权限检查。
- [ ] business/workspace 范围正确。
- [ ] 数据结果包含时间范围和更新时间。
- [ ] no_data、stale、partial、unavailable 能正确区分。
- [ ] 数值与工具原始结果一致。
- [ ] 查询失败不会返回虚构的正常状态。

## 后续独立观测平台

- [ ] 核心服务支持标准 Metrics。
- [ ] 核心服务支持结构化 Logs。
- [ ] 核心链路支持 Distributed Tracing。
- [ ] Agent Execution 与 Trace 可关联。
- [ ] Worker 和异步任务 Trace Context 可传递。
- [ ] 独立观测后端可运行。
- [ ] 告警系统不依赖 AI Assistant。
- [ ] 观测层自身具备健康监控。
- [ ] 观测查询经过统一授权和脱敏。

---

# 18. 与总体架构的关系

本文是 NexusDesk AI Assistant 的平台观测专项。

它不重新定义 Agent Execution Platform 的 Run、Worker、Lease 和 Event 生命周期。

现有执行平台继续提供运行事实数据。

现有 PostgreSQL 聚合观测能力继续作为首期数据来源。它与业务共享数据库和故障域，首期必须在 UI 和结果信封中披露该限制；独立采集、存储和查询服务作为单独平台工程立项。

未来独立 Observability Layer 负责跨服务 Metrics、Logs、Traces 和 Alerts。

NexusDesk AI Assistant 只通过受控 Tool 和 Query API 消费观测数据。

独立观测层的最终目标是降低平台故障域耦合、提高监控数据可信度和系统可观测性，而不是建立一套与 NexusDesk 身份和权限体系脱离的独立平台。
