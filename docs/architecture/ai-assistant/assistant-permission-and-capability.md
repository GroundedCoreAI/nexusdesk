> [!WARNING]
> **本文件已被 V2.0 设计取代，不再作为实施基线。** 请使用 [权限与能力治理 V2.0](./assistant-permission-and-capability-v2.md)。授权模型、身份上下文生命周期和执行安全要求以 [统一 Authorization Architecture](../authorization/authorization-architecture.md) 为准。


# NexusDesk AI Assistant 权限与能力治理专项设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 权限与能力治理专项设计 |
| 状态 | Proposed / 待评审 |
| 版本 | 1.0 |
| 上游设计 | [AI Assistant 总体设计](./nexusdesk-ai-assistant.md) |
| 目标目录 | `docs/architecture/ai-assistant/` |

> 本文定义 AI Assistant 的身份上下文、角色映射、Profile 能力、Skill/Tool 授权、数据范围、执行审批和审计机制。所有授权决策必须由服务端可信组件完成，LLM、Skill、Memory 和前端均不得成为权限事实来源。

---

## 1. 建设目标与范围

### 1.1 建设目标

1. 复用 NexusDesk 当前 IAM、用户、角色、应用和租户权限体系。
2. 登录后预加载有效权限上下文，避免用户提问后才发现明显无权限。
3. 通过 Assistant Profile 实现岗位化能力配置。
4. 通过 Skill 和 Tool 的分层治理，实现能力复用与最小授权。
5. 在 Tool 实际执行前进行实时授权，避免权限快照过期。
6. 支持数据范围约束、敏感数据保护、高风险操作审批。
7. 建立 Assistant Session、Execution、Tool 调用的完整审计链路。

### 1.2 非目标

- 不在 Assistant 内重新实现一套用户、角色和组织管理系统。
- 不允许 LLM 自行判断或生成用户权限。
- 不将 Skill 绑定等同于用户授权。
- 不通过隐藏前端菜单实现安全控制。
- 不允许 Tool 直接使用固定管理员身份绕过当前用户权限。
- 不将会话历史、Memory 或页面上下文作为授权依据。

---

## 2. 权限治理总体模型

### 2.1 核心设计

采用：

**现有 IAM + RBAC + ABAC + Profile 能力白名单 + Tool 执行时实时授权。**

| 层次 | 负责内容 | 权威来源 |
|---|---|---|
| Identity | 用户身份、登录状态 | IAM |
| Tenant | 当前租户及租户范围 | IAM / Tenant |
| RBAC | 角色与基础权限 | IAM |
| ABAC | 资源属性、组织、数据范围和上下文条件 | Policy |
| Profile | 助手岗位体验和能力组合 | Assistant Config |
| Skill | 任务指导和工具依赖 | Skill Center |
| Tool | 实际 API/操作执行 | Tool Catalog / Gateway |
| Approval | 高风险操作审批 | Workflow / Approval |
| Audit | 授权和执行记录 | Audit |

Profile、Skill 和 Tool 配置只决定候选能力范围，最终访问权限必须由 Policy Engine 判断。

### 2.2 授权关系

用户可执行某个 Tool，需要同时满足：

1. 用户身份有效。
2. 当前租户有效。
3. 用户具备相应业务角色或权限。
4. 当前 Assistant Profile 允许使用该 Tool。
5. Skill 声明了该 Tool 依赖。
6. Policy Engine 判断当前资源和操作范围允许。
7. 高风险操作满足审批和确认要求。

可理解为：

```text
Effective Permission
    = Identity Valid
    AND Tenant Valid
    AND IAM Permission
    AND Profile Capability
    AND Skill Dependency
    AND Policy Decision
    AND Approval Requirement
```

任何一项不满足，都不能执行对应 Tool。

---

## 3. 登录权限上下文设计

### 3.1 为什么采用登录预加载

不建议仅在用户提问后才通过 Skill 调用内部权限 API。

这种方式会造成：

- 用户发起请求后才发现无权限。
- Agent 需要先完成意图识别和 Skill 路由。
- 权限查询增加额外网络调用和模型执行耗时。
- 欢迎语、快捷入口无法提前按角色展示。
- 用户可能看到不应该出现的能力入口。

因此采用“登录预加载 + 请求预判 + 执行时实时授权”。

### 3.2 登录初始化流程

```mermaid
sequenceDiagram
    participant U as User
    participant W as Workspace
    participant IAM as IAM
    participant A as Assistant
    participant P as Policy

    U->>W: 登录
    W->>IAM: 获取用户身份、角色、租户
    IAM-->>W: 返回基础身份上下文
    W->>A: 初始化助手
    A->>P: 查询当前用户有效能力
    P-->>A: 返回授权能力摘要
    A->>A: 解析 Assistant Profile
    A-->>W: 返回 Profile、欢迎语和快捷入口
    W-->>U: 展示助手
```

助手初始化失败不能影响正常登录和工作台使用。

### 3.3 Execution Context 示例

以下为逻辑示例，不代表现有 API 契约：

```json
{
  "user_id": "user_001",
  "tenant_id": "tenant_001",
  "roles": [
    "customer_service"
  ],
  "application": "ai-customer-service",
  "assistant_id": "nexusdesk-assistant",
  "profile_id": "customer-service",
  "permissions": [
    "ticket:read",
    "ticket:create",
    "customer:read"
  ],
  "data_scope": {
    "type": "assigned_only"
  },
  "context_version": "v1",
  "issued_at": "2026-11-29T21:00:00+08:00"
}
```

需要注意：

- 此上下文由服务端构建。
- 前端不能自行修改后提交作为可信权限。
- 不应将完整权限列表无限制注入 LLM。
- 只向执行链路提供必要的授权摘要。
- 真正执行 Tool 时仍然需要重新授权。

### 3.4 权限缓存与刷新

建议权限上下文支持：

- TTL 有效期。
- 用户角色变化主动失效。
- 租户切换主动刷新。
- 应用切换重新解析 Profile。
- 权限撤销后禁止继续使用旧权限。
- 高风险操作不依赖缓存决策。

缓存仅优化读取性能，不能替代最终授权。

---

## 4. Assistant Profile 权限设计

### 4.1 Profile 定位

Profile 是岗位化助手配置，不是 IAM Role。

例如：

| Profile | 对应场景 | 能力方向 |
|---|---|---|
| customer-service | AI 客服 | 工单、客户、客服知识 |
| customer-manager | 客服主管 | 团队工单、服务质量统计 |
| finance | AI 财务 | 财务报表、对账 |
| operations | AI 运营 | 运营指标、增长分析 |
| devops | AI 运维 | Agent、Worker、基础设施监控 |
| platform-admin | 平台管理 | 助手配置和平台治理 |

### 4.2 Profile 解析规则

建议解析顺序：

1. 获取当前登录用户。
2. 获取当前租户和应用上下文。
3. 获取用户有效角色。
4. 根据应用和角色匹配 Profile。
5. 查询 Profile 是否启用。
6. 解析 Profile 允许绑定的 Skill、Tool 和 Engine。
7. 与用户实际权限进行交集计算。
8. 返回最终有效能力。

如果用户存在多个角色：

- 不默认将多个 Profile 的全部能力无条件合并。
- 优先使用当前应用上下文匹配。
- 必要时允许用户在已授权 Profile 之间切换。
- 切换 Profile 时重新计算有效能力。

### 4.3 Profile 配置示例

```yaml
profile:
  id: customer-service
  name: AI 客服
  enabled: true

  role_mapping:
    - customer_service

  application_mapping:
    - ai-customer-service

  welcome_message: >
    你好，我是你的企业 AI 助手，
    可以帮助你查询业务数据、处理待办任务、
    解答产品问题和查看本周客服数据。

  skills:
    - customer-service
    - customer-analytics

  tools:
    - ticket.query
    - ticket.create
    - customer.query
    - customer.statistics

  engine:
    provider: react

  model:
    gateway_profile: default-chat
```

上述配置仅声明允许的能力集合，不代表对应用户自动获得全部权限。

---

## 5. Skill 与 Tool 的权限边界

### 5.1 Skill 权限原则

Skill 负责：

- 描述任务目标。
- 提供领域知识。
- 提供执行步骤。
- 声明依赖哪些 Tool。
- 约束回答格式和数据解释方式。

Skill 不负责：

- 创建用户权限。
- 绕过 IAM。
- 保存长期 API Key。
- 直接访问数据库。
- 自行决定数据范围。
- 授权高风险操作。

### 5.2 Tool 权限原则

Tool 是真正访问业务资源和执行操作的入口。

每个 Tool 必须定义：

| 属性 | 说明 |
|---|---|
| Tool ID | 唯一标识 |
| Description | 工具用途 |
| Input Schema | 输入参数约束 |
| Output Schema | 输出结构 |
| Required Permission | 所需权限 |
| Data Scope | 数据范围约束 |
| Risk Level | 风险等级 |
| Handler | 内部 API 或执行处理器 |
| Timeout | 超时约束 |
| Retry Policy | 重试策略 |
| Audit Policy | 审计要求 |
| Status | 启用状态 |

### 5.3 Skill 与 Tool 授权关系

```mermaid
flowchart TD
    U[登录用户] --> IAM[IAM / RBAC]
    IAM --> P[Policy Engine]
    A[Assistant Profile] --> S[Skill Center]
    S --> T[Tool Catalog]
    P --> D{最终授权判断}
    T --> D
    D -->|允许| G[Tool Gateway]
    D -->|拒绝| R[拒绝执行]
    G --> API[业务 API / 平台 API]
```

Skill 只声明依赖，Profile 只提供能力白名单，Policy Engine 决定当前用户能否执行。

---

## 6. Tool Gateway 授权机制

### 6.1 设计目标

所有 Assistant Tool 调用统一经过 Tool Gateway，避免不同 Skill 各自实现授权逻辑。

### 6.2 执行流程

```mermaid
sequenceDiagram
    participant E as Agent Engine
    participant G as Tool Gateway
    participant P as Policy Engine
    participant API as Business API
    participant AU as Audit

    E->>G: Tool Call
    G->>G: 校验参数 Schema
    G->>P: 请求授权决策
    P-->>G: Allow / Deny + Data Scope
    alt Allow
        G->>API: 携带可信用户上下文执行
        API-->>G: 返回数据
        G->>AU: 记录执行结果
        G-->>E: 返回结构化结果
    else Deny
        G->>AU: 记录拒绝事件
        G-->>E: 返回权限拒绝
    end
```

### 6.3 授权请求示例

```json
{
  "subject": {
    "user_id": "user_001",
    "tenant_id": "tenant_001"
  },
  "action": "ticket.read",
  "resource": {
    "type": "ticket",
    "id": "ticket_001"
  },
  "context": {
    "assistant_id": "nexusdesk-assistant",
    "profile_id": "customer-service",
    "skill_id": "customer-service",
    "tool_id": "ticket.query",
    "session_id": "session_001",
    "execution_id": "execution_001"
  }
}
```

### 6.4 授权结果示例

```json
{
  "decision": "ALLOW",
  "reason": "USER_HAS_PERMISSION",
  "data_scope": {
    "type": "assigned_only",
    "owner_id": "user_001"
  },
  "policy_version": "v1"
}
```

授权结果示例不代表已有接口。最终契约需要结合现有 Policy/IAM 实现确定。

### 6.5 数据范围强制执行

不能仅在 LLM Prompt 中要求模型只查询自己的数据。

例如客服员工只能查看自己负责的工单，必须由服务端在 API 查询层执行过滤：

```sql
SELECT *
FROM support_ticket
WHERE tenant_id = :tenant_id
  AND assignee_id = :current_user_id;
```

其中 `tenant_id` 和 `current_user_id` 必须来自可信服务端上下文，而不是直接信任模型生成的 SQL 或请求参数。

---

## 7. 数据敏感级别

建议建立统一数据分类：

| 级别 | 类型 | 示例 | 默认策略 |
|---|---|---|---|
| Public | 公开信息 | 产品帮助文档 | 可按公开策略访问 |
| Internal | 内部数据 | 一般运营统计 | 登录授权后访问 |
| Confidential | 敏感业务数据 | 客户信息、财务数据 | 细粒度权限和数据范围 |
| Restricted | 高敏感数据 | 凭据、密钥、核心安全信息 | 默认禁止通过助手直接读取 |

敏感字段应考虑：

- 脱敏。
- 最小字段返回。
- 查询结果数量限制。
- 导出限制。
- 数据访问审计。
- 敏感内容进入模型上下文前的过滤。

---

## 8. 高风险操作与人工审批

### 8.1 风险分级

| 等级 | 操作类型 | 示例 | 执行策略 |
|---|---|---|---|
| L0 | Read | 查询、统计、查看 | 授权后自动执行 |
| L1 | Low Write | 创建工单、添加备注 | 根据业务策略确认 |
| L2 | High Write | 修改配置、批量操作 | 二次确认或人工审批 |
| L3 | Privileged | Shell、重启服务、删除数据 | 强审批、隔离执行和完整审计 |

### 8.2 审批流程

```mermaid
flowchart TD
    A[用户提出操作请求] --> B[Assistant 意图识别]
    B --> C[Policy 授权检查]
    C --> D{是否需要审批}
    D -->|否| E[执行 Tool]
    D -->|是| F[创建审批任务]
    F --> G[人工审批]
    G --> H{审批通过}
    H -->|是| I[再次检查权限和参数]
    I --> E
    H -->|否| J[拒绝执行]
    E --> K[记录审计]
    J --> K
```

### 8.3 确认和审批原则

- 模型不能代替用户确认。
- 用户确认必须绑定具体操作参数。
- 参数发生变化时需要重新确认。
- 审批通过不代表可以跳过执行时授权。
- 审批应有超时和撤销机制。
- 高风险操作应支持幂等控制。
- 不允许重复执行已经完成的危险操作。

---

## 9. AI 助手管理后台权限

### 9.1 菜单权限

在系统管理下新增 AI 助手 Tab。

仅 Admin 可以：

- 创建和编辑 Assistant。
- 创建和编辑 Profile。
- 绑定 Skill。
- 绑定 Tool。
- 选择 Engine Provider。
- 绑定 Model Gateway 配置方案。
- 发布和回滚配置。
- 查看全局会话和执行记录。
- 修改安全策略和默认行为。

普通主管和员工不能看到配置入口，也不能调用管理 API。

### 9.2 管理权限矩阵

| 操作 | Admin | 主管 | 员工 |
|---|---:|---:|---:|
| 查看助手 | 是 | 是 | 是 |
| 使用助手 | 是 | 是 | 是 |
| 查看个人会话 | 是 | 是 | 是 |
| 查看团队会话 | 按策略 | 按策略 | 否 |
| 查看全局执行记录 | 是 | 否 | 否 |
| 修改助手配置 | 是 | 否 | 否 |
| 绑定 Skill | 是 | 否 | 否 |
| 绑定 Tool | 是 | 否 | 否 |
| 配置 Engine | 是 | 否 | 否 |
| 修改模型方案 | 是 | 否 | 否 |
| 发布配置 | 是 | 否 | 否 |

主管可以查看哪些团队数据，应由现有组织和数据权限决定，不能简单根据主管身份开放全部数据。

---

## 10. 会话、记忆与权限隔离

### 10.1 基本原则

Memory 和 Conversation 不能成为权限事实来源。

例如用户之前曾经成功查询某个客户，不代表当前仍然拥有查询该客户的权限。

### 10.2 会话隔离

建议至少保证：

- 用户之间会话隔离。
- 租户之间会话隔离。
- 团队会话访问受组织权限控制。
- Memory 按用户/租户范围隔离。
- 不将一个用户的敏感 Memory 注入另一个用户会话。
- Engine Session 不允许跨用户意外复用。

### 10.3 执行时上下文

每次 Execution 都应关联：

- User ID。
- Tenant ID。
- 当前 Role。
- Assistant Profile。
- Session ID。
- Execution ID。
- Skill Version。
- Tool ID。
- Policy Version。
- Data Scope。
- Trace ID。

---

## 11. 审计与安全事件

### 11.1 审计范围

至少记录：

1. 用户登录和 Assistant 初始化。
2. Profile 解析和切换。
3. Skill 加载和使用。
4. Tool 调用和执行结果。
5. Policy Allow / Deny。
6. 数据访问范围。
7. 高风险操作审批。
8. 用户确认和执行。
9. Admin 配置修改、发布和回滚。
10. 敏感数据访问和导出。

### 11.2 审计事件示例

```json
{
  "event_type": "assistant.tool.execution",
  "user_id": "user_001",
  "tenant_id": "tenant_001",
  "session_id": "session_001",
  "execution_id": "execution_001",
  "profile_id": "customer-service",
  "skill_id": "customer-service",
  "tool_id": "ticket.query",
  "resource_type": "ticket",
  "resource_id": "ticket_001",
  "decision": "ALLOW",
  "result": "SUCCESS",
  "timestamp": "2026-11-29T21:00:00+08:00"
}
```

### 11.3 审计数据保护

- 不记录 API Key、Token、密码等凭据。
- 对敏感输入输出进行脱敏。
- 审计记录具备访问控制。
- 重要审计事件不允许普通用户删除或修改。
- 具体保留期限遵循平台数据治理要求。

---

## 12. 异常与边界场景

| 场景 | 处理方式 |
|---|---|
| 登录后角色变化 | 刷新权限上下文 |
| 用户切换租户 | 重新解析 Profile 和能力 |
| 用户切换应用 | 重新解析当前 Profile |
| 权限被管理员撤销 | 后续 Tool 执行立即重新授权 |
| Skill 引用了无权限 Tool | 不执行该 Tool，明确提示 |
| Tool 参数越权 | Gateway 拒绝 |
| Memory 包含过期权限信息 | 忽略权限信息，以 IAM/Policy 为准 |
| 审批超时 | 操作失效，不执行 |
| 审批后参数变化 | 重新审批 |
| 管理员禁用 Skill | 新执行不可加载该 Skill |
| 助手配置发布 | 新 Execution 使用新版本快照 |

---

## 13. 实施路线

### Phase 0：现有权限体系盘点（P0）

- 盘点当前用户、角色、租户模型。
- 盘点应用级权限模型。
- 盘点接口级权限校验。
- 盘点数据范围过滤机制。
- 盘点是否已有 Policy Engine。
- 确定 Assistant 如何复用现有权限 API。

交付物：

- IAM / Policy 能力盘点。
- 角色与 Profile 映射表。
- 业务数据权限清单。
- Tool 权限分类表。

### Phase 1：基础授权（P0）

- 登录权限上下文预加载。
- Profile Resolver。
- Skill 能力白名单。
- Tool 权限定义。
- Tool Gateway 统一授权。
- 基础审计。

### Phase 2：数据范围与敏感数据（P0）

- 租户隔离。
- 用户和团队数据范围。
- 敏感数据分类。
- 字段脱敏。
- 查询数量限制。
- 数据访问审计。

### Phase 3：审批与高级治理（P1）

- 高风险 Tool 分级。
- 审批流程。
- 二次确认。
- 配置发布和回滚审计。
- 权限变更事件和缓存失效。

---

## 14. 验收标准

- [ ] 复用现有 IAM，不新建身份体系。
- [ ] 登录后可以预加载有效角色和权限上下文。
- [ ] 用户能够看到符合当前应用和角色的 Profile。
- [ ] Profile 不等同于 IAM Role。
- [ ] Skill 不能自行授予权限。
- [ ] Tool 调用必须经过统一 Gateway。
- [ ] Tool 执行前必须实时授权。
- [ ] 数据范围由服务端强制执行。
- [ ] 用户无法通过 Prompt 或参数绕过权限。
- [ ] 不同用户和租户的会话及 Memory 隔离。
- [ ] 高风险操作支持审批和二次确认。
- [ ] Admin 配置 API 有服务端权限校验。
- [ ] 关键权限决策和 Tool 执行可审计。
- [ ] 权限撤销后旧权限上下文不会继续授权执行。

---

## 15. 与总体架构的关系

本专项只定义权限与能力治理，不重新定义 Assistant、Skill Center、Tool Catalog、Agent Execution Platform 的职责边界。

总体架构仍遵循：

- Assistant 负责交互和任务编排。
- IAM 负责身份和基础角色权限。
- Policy 负责动态授权和数据范围决策。
- Profile 负责岗位化能力配置。
- Skill 负责任务指导。
- Tool Gateway 负责实际工具执行和授权。
- Audit 负责记录权限和执行事件。

如需引入新的 Policy 服务或审批服务，应先评估当前 Core Platform 是否已有可复用能力，优先扩展现有模块，避免重复建设。
