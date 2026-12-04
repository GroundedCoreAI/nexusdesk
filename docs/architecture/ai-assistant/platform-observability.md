> [!WARNING]
> **本文件已被 V2.0 设计取代，不再作为实施基线。** 请使用 [平台智能观测 V2.0](./platform-observability-v2.md)。授权模型、身份上下文生命周期和执行安全要求以 [统一 Authorization Architecture](../authorization/authorization-architecture.md) 为准。


# NexusDesk Platform Intelligence / Observability 专项设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 平台智能观测专项设计 |
| 状态 | Proposed / 待评审 |
| 版本 | 1.0 |
| 上位文档 | [NexusDesk AI Assistant 总体设计](./nexusdesk-ai-assistant.md) |
| 执行架构 | [Agent Execution Platform v2](../agent-execution-platform-v2.md) |

> 本文定义为 NexusDesk AI Assistant 提供可信业务、平台运行和基础设施观测数据的架构方向。它不假定 Prometheus、Grafana、Loki 或 OpenTelemetry 已经部署；选型、版本、容量和现有基础设施必须在实施前盘点。

---

## 1. 背景与目标

NexusDesk AI Assistant 需要回答跨应用问题，例如：

- 当前哪些 Agent 执行异常？
- 哪些 Worker 处于不可用状态？
- 最近一小时队列是否积压？
- 模型网关延迟和错误率是否升高？
- NexusDesk 基础设施是否存在资源瓶颈？
- 某个业务指标变化是否与 Agent 执行异常相关？

如果所有监控数据都依赖被监控业务服务自己的查询 API，那么当业务 API、Worker 或数据库发生故障时，监控查询链路可能同时失效。为降低这种相关故障风险，需要建立与业务执行路径适当隔离的观测采集、存储和查询链路。

### 1.1 目标

1. 建立业务数据、平台运行数据和基础设施数据的统一观测访问入口。
2. 尽可能独立采集和保存 Metrics、Logs、Traces、Events 和 Alerts。
3. 让 AI 运维助手能够获取带来源、时间、范围和状态的可信数据。
4. 关联 Agent Execution、Run、Worker、Model Gateway 和基础设施指标。
5. 明确数据可用性、延迟、缺失和采集失败语义。
6. 对观测数据本身实施租户、角色、字段和数据范围授权。

### 1.2 非目标

- 不在本专项中重建所有业务报表。
- 不要求一次性引入完整商业 APM 套件。
- 不把 Grafana 当作所有监控数据的底层存储。
- 不让 LLM 直接连接 Prometheus、日志集群或数据库。
- 不因为“运维角色”而默认开放客户隐私、财务明细或全部业务内容。
- 不以助手可用性替代独立告警系统和人工值班流程。

---

## 2. 设计原则

- **观测链路与被监控服务适当隔离**：采集和存储不应完全依赖被监控服务的在线查询接口。
- **数据源明确**：每个指标、日志和告警都能识别来源。
- **时间语义明确**：区分事件时间、采集时间、入库时间和查询时间。
- **状态显式**：区分正常、异常、未知、过期、部分可用和不可用。
- **低侵入采集**：优先标准化埋点和基础设施采集，避免业务代码大量耦合监控实现。
- **统一关联标识**：传播 trace_id、execution_id、run_id、worker_id、tenant_id 等必要关联信息。
- **授权优先**：观测数据也可能包含敏感信息，必须经过 Policy 和数据脱敏。
- **不让 LLM 编造结论**：模型只解释查询结果，不生成缺失指标。
- **模块化渐进演进**：先建立采集和查询契约，再按实际规模选择存储和部署形态。

---

## 3. 观测范围与数据分层

### 3.1 三类数据域

| 数据域 | 典型内容 | 推荐来源 |
|---|---|---|
| Business Data | 客服工单、财务统计、运营数据 | 业务服务 API / 业务数据仓库 |
| Platform Runtime Data | Agent、Run、Worker、Queue、Engine、Model Gateway | Agent Execution 事件、平台指标和内部 API |
| Infrastructure Observability | CPU、内存、磁盘、网络、容器、数据库、日志、Trace、告警 | 独立采集器和观测后端 |

业务数据与运维观测数据可以在助手回答中关联，但必须保留各自的数据源和授权边界。

### 3.2 观测信号

| 信号 | 解决的问题 | 示例 |
|---|---|---|
| Metrics | 数值趋势和聚合状态 | CPU、请求延迟、Run 失败率 |
| Logs | 具体事件和错误上下文 | Worker 异常日志、应用错误 |
| Traces | 跨服务请求链路 | API → Orchestrator → Worker → Engine |
| Events | 领域状态变化 | Run Started、Run Failed、Worker Lost |
| Alerts | 需要关注或处理的条件 | 队列积压、错误率阈值告警 |

Metrics、Logs、Traces、Events 和 Alerts 不应被强行压缩成一种数据模型。统一查询层负责关联和规范化展示。

---

## 4. 目标逻辑架构

```mermaid
flowchart TB
    subgraph APP["被观测服务"]
        API["NexusDesk API / Business Services"]
        EXEC["Agent Execution Platform"]
        WORKER["Worker / Runtime Host"]
        MODEL["Model Gateway"]
        INFRA["Infrastructure"]
    end

    subgraph COLLECT["采集与传输层"]
        OTEL["OpenTelemetry SDK / Collector"]
        METRIC["Metrics Exporters"]
        LOG["Log Shippers"]
        EVENT["Platform Event / Outbox"]
    end

    subgraph BACKEND["独立观测后端"]
        PROM["Metrics Backend"]
        LOKI["Logs Backend"]
        TRACE["Trace Backend"]
        EVENTDB["Event Store"]
        ALERT["Alert Manager"]
    end

    subgraph QUERY["观测查询与治理"]
        INGEST["Ingestion / Normalization"]
        QUERYAPI["Observability Query API"]
        POLICY["IAM / Policy / Redaction"]
        CATALOG["Metric & Data Catalog"]
    end

    subgraph CONSUMER["消费端"]
        DASH["Dashboards"]
        ASSIST["NexusDesk AI Assistant"]
        ONCALL["On-call / Alert Channels"]
    end

    API --> OTEL
    EXEC --> OTEL
    WORKER --> OTEL
    MODEL --> OTEL
    INFRA --> METRIC
    API --> LOG
    EXEC --> EVENT
    WORKER --> LOG
    OTEL --> PROM
    OTEL --> TRACE
    METRIC --> PROM
    LOG --> LOKI
    EVENT --> EVENTDB
    PROM --> ALERT
    LOKI --> INGEST
    TRACE --> INGEST
    EVENTDB --> INGEST
    PROM --> INGEST
    ALERT --> INGEST
    INGEST --> QUERYAPI
    CATALOG --> QUERYAPI
    POLICY --> QUERYAPI
    QUERYAPI --> DASH
    QUERYAPI --> ASSIST
    ALERT --> ONCALL
```

此图是逻辑架构。具体采集器、消息传输、存储后端和部署拓扑需要根据现有基础设施选型。

---

## 5. 采集层设计

### 5.1 Metrics

优先使用标准指标和低基数标签。可评估 Prometheus 兼容采集方式及现有 exporter。

建议关注：

**服务层**
- HTTP 请求量、错误率、延迟分位数。
- 数据库连接池、查询延迟。
- 缓存命中率和连接状态。
- 外部依赖调用成功率。

**Agent Execution**
- Run 创建量、成功/失败/取消/超时数量。
- Queue 等待时间和队列深度。
- Worker 活跃数、Lease 过期和 Heartbeat 失败。
- Engine 启动时间、执行时长和错误分类。
- Tool 调用量、成功率、延迟。
- Model Gateway 请求量、延迟、错误率和用量。

**基础设施**
- CPU、内存、磁盘、网络。
- 容器/主机可用性。
- 数据库、消息队列和缓存健康状态。

不要将 user_id、conversation_id、run_id 等高基数标识直接作为 Metrics Label。此类标识适合放在日志、Trace 或事件中。

### 5.2 Logs

建议采用结构化日志，至少包含：

- timestamp
- level
- service
- environment
- trace_id
- span_id（如适用）
- tenant_id（按数据治理要求）
- execution_id / run_id（如适用）
- worker_id（如适用）
- error_code
- message

不得记录 API Key、Access Token、Secret、完整凭据、未经脱敏的客户隐私或不必要的 Prompt/对话全文。

### 5.3 Traces

使用 OpenTelemetry 等标准化 Trace 机制，贯穿：

```text
Browser/API
  -> Assistant Orchestrator
  -> Policy Decision
  -> Agent Execution Orchestrator
  -> Worker
  -> Engine Adapter
  -> Model Gateway
  -> Tool Gateway
  -> Business / Observability API
```

Trace Context 应跨异步队列和 Worker 传递。异步执行应记录消息生产和消费之间的关联关系。不要把敏感业务数据放入 Span Attribute。

### 5.4 Platform Events

Agent Execution Platform v2 已定义统一 AgentEvent 外层结构并保留 Engine 原生事件的方向。平台应复用已有事件机制，避免为 Observability 重建一套 Run 生命周期。

需要关注的领域事件：

- Run Created / Started / Completed / Failed / Cancelled / Timed Out。
- Worker Claimed / Heartbeat / Lease Lost。
- Engine Started / Exited。
- Tool Invoked / Completed / Failed。
- Model Request / Response Summary。
- Approval Requested / Approved / Rejected。

事件需要具备版本、发生时间、生产时间、关联 ID、租户上下文（按授权要求）和去重标识。关键事件应考虑可靠投递、Outbox、重放和幂等消费。

---

## 6. 数据存储与隔离

### 6.1 存储职责

| 存储类别 | 适合的数据 | 说明 |
|---|---|---|
| Metrics Store | 时间序列指标 | 适合聚合、趋势和告警规则 |
| Logs Store | 结构化日志 | 适合文本检索和错误上下文 |
| Trace Store | Trace/Span | 适合分布式链路分析 |
| Event Store | 领域事件 | 适合状态变化、审计关联和重放 |
| Business Store/Warehouse | 业务事实数据 | 继续由业务系统负责 |

Grafana 可作为统一可视化入口，但它不是 Metrics、Logs、Traces 的统一底层存储。可根据现有环境评估 Prometheus、Loki、Tempo/Jaeger 或已有兼容后端，不应在未评估容量和运维成本前固定技术选型。

### 6.2 独立性的边界

“独立观测层”不要求每个组件都部署在独立集群。首要目标是降低故障域耦合：

- 采集器尽量独立于业务请求主链路。
- 指标和日志缓冲允许短时业务服务不可用。
- 观测查询不依赖被观测业务 API 才能获取基础健康信息。
- 观测后端凭据和权限独立管理。
- 关键告警可以通过独立通知通道发送。

### 6.3 保留与容量

Metrics、Logs、Traces、Events 的数据量和保留需求不同，应分别制定保留周期、采样、压缩、冷热分层和成本预算。具体保留周期必须根据法规、业务要求和容量测算确定，不在本基线中虚构固定天数。

---

## 7. 数据目录与查询契约

### 7.1 Metric Catalog

建议建立可机器查询的指标目录：

| 字段 | 说明 |
|---|---|
| metric_id | 稳定标识 |
| name | 指标名称 |
| description | 业务含义 |
| unit | 单位 |
| type | Counter/Gauge/Histogram 等 |
| source | 数据源 |
| labels | 允许的标签 |
| aggregation | 支持的聚合方式 |
| default_window | 默认时间窗口 |
| freshness_slo | 新鲜度目标 |
| owner | 责任团队 |
| classification | 数据敏感等级 |

指标名称、单位和聚合语义必须统一。例如成功率需要定义分子、分母和时间窗口，避免不同页面使用不同口径。

### 7.2 查询 API

Assistant 不直接访问 Prometheus、Loki 或 Trace Store。通过 Observability Query API 暴露受控查询能力，例如：

- `observability.metric.query`
- `observability.log.search`
- `observability.trace.get`
- `observability.alert.list`
- `observability.service.health`
- `observability.agent.execution.summary`

查询 API 应限制：
- 允许的指标和字段。
- 时间范围上限。
- 查询复杂度和结果行数。
- 标签过滤范围。
- 日志敏感字段。
- 用户可见的租户、环境和服务范围。

禁止提供任意 PromQL、任意 LogQL 或任意底层数据库查询作为普通 Agent Tool。确有高级诊断需求时，应通过受控模板、参数白名单和独立运维授权开放。

### 7.3 统一结果信封

建议返回统一结果信封：

```json
{
  "query_id": "query_001",
  "status": "available",
  "source": "prometheus",
  "metric": "worker.failure_rate",
  "value": 3.5,
  "unit": "%",
  "time_range": {
    "from": "2026-11-29T20:00:00+08:00",
    "to": "2026-11-29T21:00:00+08:00"
  },
  "collected_at": "2026-11-29T21:00:00+08:00",
  "freshness": "fresh",
  "scope": {
    "environment": "production",
    "services": ["worker"]
  },
  "partial": false
}
```

此结构是建议契约示例，需结合现有 API 规范进一步定义。对于 Logs/Traces/Alerts，应使用对应的 records 或 references 字段，而不是强行使用单个 value。

### 7.4 数据状态

至少区分：

- `available`：数据可用。
- `partial`：部分数据可用。
- `stale`：数据超过新鲜度目标。
- `unavailable`：数据源不可用。
- `no_data`：查询成功但没有匹配数据。
- `error`：查询本身失败。

`no_data` 不等于正常，`unavailable` 不等于零，`stale` 不得伪装成实时数据。

---

## 8. 告警设计

### 8.1 告警职责

告警规则和通知应由专门的告警系统负责。AI Assistant 可以查询、解释、关联和协助处置告警，但不应成为唯一告警通道。

### 8.2 告警数据

建议包含：

- alert_id / fingerprint
- name / description
- severity
- status（firing/resolved 等）
- source
- started_at / resolved_at
- affected_service / resource
- labels / annotations（过滤敏感字段）
- runbook_url
- correlation_ids
- acknowledgement / owner（如支持）

### 8.3 AI 辅助分析

助手可执行：
1. 获取告警详情。
2. 查询关联时间窗口内的 Metrics。
3. 检索相关 Logs。
4. 获取相关 Trace。
5. 关联 Agent/Worker/Run 事件。
6. 形成带证据的可能原因和排查建议。
7. 在权限允许时创建工单或发起审批。

必须区分“观测到的事实”和“模型推断的可能原因”。未经证据支持的根因不能表述为确定结论。

---

## 9. AI 助手与 Skill 接入

### 9.1 运维 Skill

示例 Skill：`platform-observability`

```yaml
name: platform-observability
version: 1.0.0
description: 查询 NexusDesk 平台和基础设施运行状态
instructions:
  - 优先使用有明确来源和时间范围的数据
  - 先查询指标，再按需关联日志和 Trace
  - 对每个结论标注证据和置信限制
  - 数据缺失时说明未知，不推断为正常
  - 区分事实、相关性和根因假设
tools:
  - observability.metric.query
  - observability.log.search
  - observability.trace.get
  - observability.alert.list
  - observability.agent.execution.summary
```

Skill 的 Tool 声明不授予权限。Tool Gateway 仍需调用权限专项定义的 Policy 机制。

### 9.2 回答规范

AI 运维回答建议采用：

1. 结论摘要。
2. 影响范围。
3. 关键指标及时间窗口。
4. 证据来源（Metric/Log/Trace/Event/Alert）。
5. 已确认事实。
6. 可能原因（明确标记推断）。
7. 建议的下一步。
8. 数据缺失和不确定性说明。

### 9.3 运维角色的数据边界

AI 运维员工可以按岗位授权查看平台健康指标、Agent/Worker 状态和必要的运行日志，但不自动获得客户对话全文、财务明细或其他业务敏感数据。对日志中的用户标识、请求内容和业务字段应进行最小化和脱敏。

---

## 10. 可用性、故障域与降级

### 10.1 关键原则

观测层自身也需要被监控。应监控采集延迟、采集丢失、存储容量、查询错误率、告警投递失败和后端健康状态。

### 10.2 故障场景

| 故障 | 期望行为 |
|---|---|
| NexusDesk API 故障 | 尽可能通过独立 Metrics/Logs/Alerts 查看服务故障 |
| Worker 故障 | 通过外部采集器和平台事件识别 Worker 不健康 |
| Metrics 后端不可用 | 助手明确说明指标暂不可用，不返回虚构值 |
| Logs 后端不可用 | 不声称已完成日志排查 |
| Trace 不完整 | 标记链路证据不完整 |
| 告警通道故障 | 通过独立告警通道监控投递失败 |
| 采集器故障 | 监控采集延迟、队列积压和丢失 |
| Assistant 故障 | 独立仪表盘和告警仍然可用 |

### 10.3 降级策略

- 先返回可用的部分证据，并明确缺失数据域。
- 对过期数据标记采集时间。
- 不以缓存数据冒充实时数据。
- 不以空结果推断系统正常。
- 高风险自动处置在观测数据不完整时默认禁止。

---

## 11. 安全与治理

- 观测查询经过统一 IAM/Policy。
- 对租户、环境、服务和资源实施范围限制。
- 日志和 Trace 进行敏感字段脱敏。
- 限制查询时间窗口、返回行数和并发量。
- Metrics Label 避免高基数和个人敏感信息。
- 观测后端凭据不得注入普通 LLM 上下文。
- Tool 返回只包含完成任务所需的最小数据。
- 查询和导出操作记录审计。
- 数据保留和删除策略与合规要求一致。

---

## 12. 实施路线

### Phase 0：现状盘点（P0）

- 盘点现有日志、指标、Trace 和告警设施。
- 盘点部署拓扑、服务列表、数据库、队列和 Worker。
- 盘点 Agent Execution 现有 Run/Event/Usage/Audit 数据。
- 确定需要独立采集的关键服务和故障场景。
- 建立指标命名和标签规范。

### Phase 1：基础平台可观测性（P0）

- 统一服务日志结构。
- 为 API、Worker、Execution 和 Model Gateway 建立基础 Metrics。
- 建立 Trace Context 传播。
- 建立 Agent/Run/Worker 领域事件关联。
- 建立最小可用仪表盘和告警。
- 为采集链路本身添加健康指标。

### Phase 2：独立观测查询层（P1）

- 评估并部署 Metrics/Logs/Traces 后端。
- 建立 Observability Query API。
- 建立 Metric Catalog。
- 建立查询范围、脱敏和限流策略。
- 将查询能力注册为 Tool Catalog 工具。

### Phase 3：AI 运维助手接入（P1）

- 发布 `platform-observability` Skill。
- 接入指标、日志、Trace、告警和 Agent Execution 查询 Tool。
- 支持告警关联分析和证据展示。
- 建立事实/推断区分和数据完整性提示。
- 评估 AI 运维助手在监控后端故障时的降级效果。

### Phase 4：高级诊断与运营（P2）

- 业务指标与平台指标关联分析。
- 异常模式识别。
- 根因候选排序。
- 自动生成事件报告。
- 受审批约束的运维操作。
- SLO、错误预算和容量趋势分析。

---

## 13. 验收标准

- [ ] 业务、平台运行和基础设施数据域边界明确。
- [ ] 关键服务具备基础 Metrics、Logs 和 Trace 关联。
- [ ] Agent Execution 的 Run、Worker、Engine 和 Tool 事件可关联。
- [ ] 观测采集和查询不完全依赖被监控业务 API。
- [ ] Metrics/Logs/Traces 的数据来源和时间语义明确。
- [ ] 查询 API 有时间范围、结果量和并发限制。
- [ ] 普通 Agent Tool 不允许任意底层查询语言执行。
- [ ] 观测数据经过 IAM/Policy 和脱敏。
- [ ] 告警系统不依赖 AI 助手作为唯一通知通道。
- [ ] 助手能够区分 no_data、stale、partial 和 unavailable。
- [ ] 助手回答可以展示数据来源、时间窗口和证据。
- [ ] 观测层自身具备健康监控和告警。
- [ ] AI 运维角色不能因运维身份自动访问所有业务敏感数据。

---

## 14. 与总体架构和执行平台的关系

本文是 `nexusdesk-ai-assistant.md` 的观测专项。它复用 Agent Execution Platform v2 的 Run、AgentEvent、Worker、Usage、Audit 和 Trace 关联方向，不重新定义 Agent 执行生命周期。

业务服务继续拥有业务事实数据；Agent Execution Platform 提供平台运行状态和领域事件；独立 Observability Layer 提供跨服务 Metrics、Logs、Traces 和 Alerts。Assistant 只通过受控 Observability Query API 访问这些数据。

独立观测层的目标是降低故障域耦合、提高数据可用性和可验证性，而不是绕过 NexusDesk 的权限治理或建立一套与业务系统完全无关的身份体系。
