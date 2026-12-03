
# NexusDesk AI Assistant 权限与能力治理专项设计

| 项目 | 内容 |
|---|---|
| 项目 | NexusDesk |
| 文档类型 | 权限与能力治理专项 |
| 版本 | 2.0 |
| 状态 | Revised target design / implementation gated by Phase 0 |
| 日期 | 2026-12-04 |
| 上位文档 | [AI Assistant 总体设计](./nexusdesk-ai-assistant-v2.md) |
| 统一权限基线 | [Authorization Architecture](../authorization/authorization-architecture.md) |

> 本文定义 NexusDesk AI Assistant 的身份上下文、Profile、能力发现、Tool 授权、业务数据范围和审计机制。设计优先复用现有 IAM、RBAC、ExecutionPolicy、PolicyProvider、Tool Gateway 和执行账本，不重复建设权限体系。

---

# 1. 设计目标

1. 复用现有 IAM 和 RBAC。
2. 建立助手专用能力发现接口。
3. 根据当前用户身份和业务上下文解析 Profile。
4. 通过现有 ExecutionPolicy 实现 Tool 粗粒度授权。
5. 通过业务 Capability Handler 强制执行数据范围过滤。
6. 统一 Tool 执行链路和审计。
7. 实现 Memory、Conversation、Tool 结果的数据隔离。
8. 为未来组织级数据权限和审批门控预留扩展。

## 1.1 首期原则

首期只读。

不建设新的 ABAC Policy Engine，不建设团队组织树，不开放写操作，不将 Skill 运行时作为授权前置条件。

---

# 2. 现有权限能力盘点

根据 2026-11-29 架构评审报告，现有实现情况如下：

| 能力 | 当前状态 | 代码位置 |
|---|---|---|
| Identity | 已存在 | `core_platform/platform_services/identity/` |
| RBAC | 已存在，固定 3 个角色、36 个权限点 | `identity/permissions.py` |
| Access Control | 已存在 | `core_platform/platform_services/access_control/` |
| Tenant Isolation | 部分存在 | `core_platform/platform_services/tenant_isolation/` |
| ExecutionPolicy | 已存在，固定角色与操作矩阵 | `core_platform/policy_harness/` |
| PolicyProvider | 已存在扩展点 | `core_platform/policy_harness/` |
| Tool Registry | 已存在 | `core_platform/tool_gateway/registry.py` |
| ToolExecutionHarness | 已存在 | `core_platform/tool_gateway/harness.py` |
| Execution Ledger | 已存在 | `core_platform/tool_gateway/ledger.py` |
| Approval | 已存在审批状态机，尚未接入执行门控 | `business_capabilities/approval/` |
| Audit | 已存在管理审计和执行账本 | `persistence/store.py`、`tool_gateway/ledger.py` |

以上是静态代码盘点结论，实施前需要在目标分支进行二次核验。

---

# 3. 权限模型

## 3.1 与平台统一授权架构的关系

本专项不再独立定义一套权限引擎，统一遵循 [Authorization Architecture](../authorization/authorization-architecture.md) 的 L0–L3 分层。AI Assistant 只定义助手侧的身份绑定、Profile 约束、能力发现和执行接入方式。

| 层次 | 职责 | 实现 / 责任边界 |
|---|---|---|
| L0 — Identity / RBAC | 解析真实登录用户、现有角色和权限点 | 现有 IAM / Access Control |
| L1 — Capability / Action | 判断当前能力和操作是否允许执行 | 现有 ExecutionPolicy / PolicyProvider |
| L2 — Resource Grant | 对适用资源执行精确资源级授权 | 平台统一 Authorization 模块；按阶段启用，不由 Assistant 自行实现 |
| Profile Constraint | 限制当前助手可展示、选择的能力 | Agent Config 发布版本 + UI Metadata；只能收窄权限 |
| L3 — Data Scope | 限制具体业务数据行和字段 | Capability Handler / Repository 的可信 scope predicate |

不建设通用 ABAC Policy Engine，不把 Profile 当成 IAM Role，也不把 Handler 的业务数据范围逻辑迁移到通用策略层。

## 3.2.1 Tool resource identity

Tool 授权资源 ID 必须由现有 Tool Registry 注册名确定，不得另造 hyphenated key。统一格式为 `tool:{registered_tool_name}`，例如现有注册名 `customer.ticket.query` 对应 `tool:customer.ticket.query`。授权执行时去除 `tool:` 前缀后必须能解析到同一个 Registry 项；新增契约测试验证每条 Tool Grant 都能解析。Tool 重命名必须作为授权数据迁移处理。

L2 Grant 的唯一数据模型、字段、唯一索引、审计、迁移和回滚要求统一定义在 [Authorization Architecture §6.2](../authorization/authorization-architecture.md)。本专项不再重复定义 Grant 表，也不允许 Assistant 自建 Grant 存储。

## 3.2 有效执行条件

```text
Can Execute Tool
    =
    Authenticated Principal
    AND Existing RBAC Permission
    AND ExecutionPolicy Allows Capability/Action
    AND Resource Grant Allows Resource/Action (when enabled for this resource)
    AND Assistant Profile / Agent Config Allows Tool
    AND Handler Data Scope Is Valid
    AND Runtime Constraints Allow Execution
```

说明：

- Profile / Agent Config 是助手能力白名单，只能缩小用户可用能力，不能授予权限。
- RBAC 与 ExecutionPolicy 继续承担现有职责。
- Resource Grant 是统一授权架构中的可选 L2，不等于新建通用 ABAC 引擎；只有完成映射、Shadow 验证和安全评审后才启用。
- Handler 使用可信上下文执行数据范围过滤；模型参数只能进一步缩小范围，不能覆盖服务端范围。
- Skill 依赖只作为候选能力/指令元数据，不参与最终授权判断，也不授予权限。

---

# 4. Identity 与业务范围

## 4.1 Tenant 语义

当前系统按部署单租户设计。

必须统一以下术语：

| 概念 | 含义 |
|---|---|
| Tenant | 部署级租户 |
| Business | 业务主体 |
| Workspace | 工作空间 |
| User | 当前登录用户 |
| Role | 当前 IAM 角色 |

不应在助手设计中默认支持用户在多个 Tenant 之间切换。

当前需要处理的是 business/workspace 上下文变化。

## 4.2 当前数据范围

首期只支持：

1. 当前用户本人。
2. 当前 business。
3. 当前 workspace。

暂不支持：

- 团队树。
- 部门层级。
- 跨业务主体查询。
- 跨 workspace 默认访问。
- 客服主管团队级数据授权。

如未来引入团队管理，需要先建立组织模型，再扩展数据范围。

## 4.3 Execution Context

建议服务端统一构建执行上下文：

```json
{
  "user_id": "user_001",
  "role": "operator",
  "tenant_id": "deployment_001",
  "business_id": "business_001",
  "workspace_id": "workspace_001",
  "assistant_id": "nexusdesk-assistant",
  "profile_id": "customer-service",
  "conversation_id": "conversation_001",
  "run_id": "run_001"
}
```

该结构是逻辑示例，实际字段应映射到现有认证和上下文对象。

原则：

- 不信任前端传入的角色和权限。
- 不允许 LLM 自行生成可信身份字段。
- Tool Gateway 从服务端上下文获取身份。
- business/workspace 必须由可信上下文确定。
- Execution Context 不作为长期授权凭据。
- `user_id`、角色、权限、business/workspace 范围只能由服务端认证和上下文解析产生。
- Agent、Worker、Runtime Provider 和 LLM 不得自行构造或扩大 Principal。
- 会话授权基线在用户首次提交消息时按需建立；每次 Run 使用独立、可持久化的有效授权快照。
- Context ID 只是服务端关联标识，不是 bearer token；每次执行仍需校验调用者身份、绑定关系和权限版本。


---

# 5. Profile 设计

## 5.1 首期 Profile

| Profile | 用户场景 | 允许能力 |
|---|---|---|
| customer-service | 客服员工 | 客户、工单、客服统计 |
| platform-ops | 平台运维 | Agent、Run、Worker、平台运行摘要 |
| platform-admin | 平台管理员 | 平台运行查询、助手配置管理 |

Profile 不等于 IAM Role。

当前 IAM 只有 admin、operator、viewer 三个固定角色。首期服务端映射规则如下：

| Profile | 角色/权限准入 | 数据范围 |
|---|---|---|
| customer-service | operator/viewer/admin 且同时具有 `ticket.read`、`conversation.read` | 当前 business/workspace；Tool 仍逐项授权 |
| platform-ops | 具有 `observability.read` | 仅平台运行观测数据，不自动获得业务数据权限 |
| platform-admin | admin；管理 API 还需检查 `agent.manage`、`tool.manage` 等权限点 | 首期聊天仍只读，不因 admin Profile 开放写操作 |

一个用户可以满足多个 Profile；Capabilities API 返回当前上下文实际可用集合。不得仅根据角色名称在前端推断 Profile。

## 5.2 Profile 配置方式

优先复用 Agent Config 发布版本。

Profile 作为轻量 UI 元数据：

```yaml
profile:
  id: customer-service
  name: AI 客服
  enabled: true

  welcome_message: >
    你好，我是你的企业 AI 助手，
    可以帮助你查询工单、客户信息和客服统计。

  agent_config:
    id: customer-service-agent
    version: 1

  allowed_tools:
    - customer.ticket.query
    - customer.profile.query
    - customer.statistics.query

  model_gateway:
    profile_id: default-chat
    version: 1
```

示例仅用于表达配置关系，实际 Agent Config ID、Tool ID 和 Model Profile 必须来自现有注册数据。

## 5.3 多角色情况

用户具备多个角色时：

1. 先确定当前 business/workspace。
2. 根据现有 IAM 权限计算可用 Profile。
3. 仅展示用户当前具备权限的 Profile。
4. 切换 Profile 时重新计算有效能力。
5. Profile 切换不改变 IAM 权限。

不能因为用户切换 Profile 就获得额外业务权限。

---

# 6. 登录和能力发现

## 6.1 登录和打开助手页面不创建授权上下文

登录流程和打开助手页面均不创建 Session Authorization Baseline 或 Per-Run Authorization Snapshot，也不预加载完整授权上下文。

能力发现 API 可以在助手页面打开时进行轻量、无副作用的查询，用于展示当前用户可用的 Profile、欢迎语和能力入口；该查询结果只是 UI 提示，不是授权凭证，也不能被 Run 或 Tool Gateway 直接信任。

**只有用户提交第一条消息时，AI Gateway 才创建会话授权基线；每次新 Run 再创建或刷新 Per-Run Effective Authorization Snapshot。**

助手能力发现失败不影响用户登录和工作台。

## 6.2 Capabilities API

建议：

`GET /api/v1/assistant/capabilities`

功能：

- 获取当前用户身份摘要。
- 匹配可用 Profile。
- 返回可用 Tool 能力。
- 返回欢迎语。
- 返回快捷入口。
- 返回只读限制。
- 返回能力版本和缓存有效期。

示例：

```json
{
  "assistant_id": "nexusdesk-assistant",
  "enabled": true,
  "capability_version": "v1",
  "profiles": [
    {
      "id": "customer-service",
      "name": "AI 客服",
      "default": true,
      "capabilities": [
        "customer.ticket.query",
        "customer.profile.query",
        "customer.statistics.query"
      ]
    }
  ],
  "restrictions": {
    "read_only": true,
    "write_enabled": false
  }
}
```

上述字段是建议契约，不是已存在 API。响应不得返回可被当作授权凭证的 Context ID、可伪造的角色声明或可直接执行的策略结果。

该接口的职责是能力预览和 UI 渲染，不创建 Authorization Context。首次消息提交时由服务端创建 Context；每次 Tool 调用仍在真实执行边界重新鉴权。

## 6.3 缓存机制

- 使用短 TTL。
- 用户角色变更时失效。
- business/workspace 变化时刷新。
- Agent Config 发布时更新能力版本。
- Profile 禁用时立即阻止新执行。
- 执行时仍然重新授权。

能力缓存不能代替 Tool 执行授权。

---

# 7. ExecutionPolicy 与 Tool 授权

## 7.1 分层授权与现有 Policy 复用

继续使用：

- `ExecutionPolicy`
- `PolicyProvider`
- 现有 IAM / RBAC 权限点
- Capability Handler 的 `scope_predicate`

统一资源授权架构可能为明确需要资源级授权的 Tool 增加 L2 Resource Grant。该能力必须由平台 Authorization 模块统一提供，不允许 Assistant 专项自行实现另一套 evaluator。初期先完成权限点映射和 Shadow Mode，再按统一授权架构的质量门禁启用。

当前 ExecutionPolicy 是固定角色到操作的授权矩阵，不应将其描述成已经支持通用 ABAC。不得引入通用 ABAC DSL、策略脚本或第二套 IAM。

## 7.2 Tool 执行流程

```mermaid
sequenceDiagram
    participant A as Agent
    participant P as PlatformTools
    participant POL as ExecutionPolicy
    participant RG as Resource Grant (when enabled)
    participant H as ToolExecutionHarness
    participant T as ToolGateway
    participant C as Capability Handler
    participant DB as Database

    A->>P: Tool Request
    P->>POL: Evaluate capability/action
    POL-->>P: Allow / Deny
    opt Resource grant enabled for this Tool
        P->>RG: Check principal + resource + action
        RG-->>P: Allow / Deny
    end
    alt All applicable checks allow
        P->>H: Execute
        H->>T: Validated Request
        T->>C: Invoke Handler
        C->>C: Validate Data Scope
        C->>DB: Query
        DB-->>C: Result
        C-->>T: Structured Result
        T-->>H: Result
        H-->>P: Write Execution Ledger
        P-->>A: Tool Result
    else Deny
        P-->>A: Permission Denied
    end
```

所有助手 Tool 必须经过正常的执行链路。

禁止直接调用绕过策略、确认和账本的 legacy ToolGateway 兼容路径。

## 7.3 B-04 独立 P0 整改

现有 `runtime_composition.py` 中存在 legacy 兼容路径。

整改要求：

1. 关闭或显式禁用绕过策略、确认和审计的路径。
2. 所有执行入口统一经过 PlatformTools / ToolExecutionHarness 的受控执行边界。
3. 从已认证请求建立可信 Principal，并将其持久化、传播到 Conversation、Run、Worker、ToolExecutionContext 和 PolicyContext。
4. 执行前完成现有 ExecutionPolicy 判断；适用时再执行 L2 Resource Grant 判断。
5. Handler 从可信上下文解析 business/workspace scope，不能信任模型或客户端传入的范围。
6. 执行后写入 Tool Ledger；拒绝决策也应按审计策略留痕。
7. 增加覆盖所有可达执行入口的契约测试。
8. 验证无法通过兼容入口、Worker 或 Runtime Provider 绕过授权。

这是助手项目之外的独立安全整改，不应等到助手上线时才处理。

---

# 8. 数据范围与 Handler 强制过滤

## 8.1 设计原则

L1 ExecutionPolicy 负责现有能力/操作级 Allow/Deny；适用时 L2 Resource Grant 负责精确资源级 Allow/Deny。二者均不替代 L3 数据范围控制。

具体数据过滤由业务 Capability Handler 完成。Handler 必须使用从服务端可信上下文解析的 business/workspace/user 范围。

不允许只在 Prompt 中告诉 LLM：

“只能查询自己负责的数据”。

## 8.2 Handler 示例

```python
async def query_tickets(context, filters):
    scope = build_scope_predicate(
        user_id=context.user_id,
        business_id=context.business_id,
        workspace_id=context.workspace_id,
    )

    return await ticket_repository.query(
        filters=filters,
        scope=scope,
    )
```

示例用于表达调用关系，实际实现应复用现有 `scope_predicate` 和 Repository 接口。

## 8.3 强制测试

每一个业务查询 Tool 都必须验证：

- 是否携带 business_id。
- 是否携带 workspace_id。
- 是否遵循当前用户可见范围。
- 是否拒绝跨 business 查询。
- 是否拒绝跨 workspace 查询。
- 是否存在通过参数覆盖 scope 的风险。

建议建立 Tool Scope Contract Test。

不要求首期引入数据库 RLS，但必须证明 Handler 范围过滤有效。

---

# 9. Skill 与 Tool 的权限关系

## 9.1 首期不依赖 Skill 运行时

当前 Skill Library 已有管理、定义、版本和发布能力，但全局 Skill 库尚未接入 Agent/Application 运行时。

因此首期不使用 Skill 作为运行时授权依赖。

首期通过：

- Agent Config。
- Tool Snapshot。
- 现有 Agent Runtime。

实现工具能力选择。

## 9.2 后续 Skill 运行时

独立立项完成以下链路：

```text
Skill Definition
    ↓
Skill Publish
    ↓
Runtime Skill Resolver
    ↓
Instructions / Tool Dependency Injection
    ↓
Agent Execution
```

只有运行时真正能够加载已发布 Skill，才允许在助手管理后台提供正式的 Skill 绑定能力。

Skill 只声明任务指导和 Tool 依赖，不参与最终权限授权。

---

# 10. 数据敏感级别

| 等级 | 类型 | 示例 | 策略 |
|---|---|---|---|
| Public | 公开 | 产品帮助信息 | 按公开规则访问 |
| Internal | 内部 | 一般运行统计 | 授权后访问 |
| Confidential | 敏感 | 客户信息、财务信息 | 细粒度权限、字段过滤 |
| Restricted | 高敏感 | Token、密钥、凭据 | 禁止通过助手直接读取 |

必须实现：

- 字段白名单。
- 敏感信息脱敏。
- 查询结果数量限制。
- 统一结果大小限制。
- 日志和 Tool 输出脱敏。
- 敏感数据访问审计。

---

# 11. 会话与 Memory 权限隔离

复用：

- `runtime_conversations`
- `conversation_messages`
- `memory_customers`
- `memory_items`
- `runtime_conversations.summary`

不新建第二套 Session/Message 持久化模型。

安全要求：

1. 用户之间会话隔离。
2. 按当前 business/workspace 隔离。
3. Memory 不跨授权范围共享。
4. Memory 不参与权限判断。
5. 过期的权限信息不得继续使用。
6. Tool 输出不可信。
7. 页面上下文不可信。
8. 导入 Skill 文本不可信。

Memory 的具体读写仍遵循现有 Memory 服务边界。

---

# 12. 高风险操作与审批

## 12.1 首期限制

首期只开放 Read Tool。

不允许：

- 创建业务记录。
- 修改客户信息。
- 修改平台配置。
- 删除数据。
- 执行 Shell。
- 重启服务。
- 批量执行运维命令。

## 12.2 审批能力现状

当前 Approval 域已有状态机、乐观锁、幂等和审计能力。

但尚未与 Tool Execution 绑定：

- 缺少 run_id / tool_call_id 的执行关联。
- 缺少 Tool 执行挂起。
- 缺少审批完成后的执行恢复。
- 缺少跨执行链路的完整幂等控制。

因此审批门控不能作为首期已有能力直接使用。

## 12.3 后续审批架构

```text
User Request
    ↓
Policy Evaluation
    ↓
Create Approval Request
    ↓
Suspend Execution
    ↓
Human Approval
    ↓
Revalidate Permission
    ↓
Resume Execution
    ↓
Write Execution Ledger
```

审批与写操作作为独立 P2 工程。

审批通过后仍然必须重新验证权限。

---

# 13. 审计设计

当前有三类记录：

| 记录 | 用途 |
|---|---|
| audit_records | 管理操作审计 |
| tool_calls | 工具执行账本 |
| gateway_calls | 模型网关调用账本 |

必须明确各自职责，避免重复建设第四套审计表。

建议：

| 事件 | 记录位置 |
|---|---|
| 助手配置修改 | audit_records |
| Profile 发布 | audit_records |
| Tool 调用 | tool_calls |
| Tool 拒绝 | 执行安全审计/现有账本扩展 |
| 模型调用 | gateway_calls |
| Run 生命周期 | runtime_runs / Agent Events |
| 管理配置回滚 | audit_records |

未来如需统一查询，可建立只读审计视图或聚合查询服务。

## 13.1 关联标识

建议关联：

- conversation_id
- run_id
- execution_id（如已有对应标识）
- tool_call_id
- trace_id
- user_id
- business_id
- workspace_id

具体字段应以现有数据库和执行事件契约为准。

---

# 14. 工具结果预算与输出治理

所有 Tool 返回必须经过统一结果治理：

- 字段白名单。
- 最大返回记录数。
- 最大字节数。
- 超长文本截断。
- 大结果分页。
- 敏感字段脱敏。
- 结构化摘要。
- 模型上下文预算。

优先复用现有 Execution Usage Ledger 和 Model Gateway 额度控制能力。

不允许通过一次 Tool 调用将大批量客户记录或完整日志直接注入模型上下文。

---

# 15. 安全测试

至少包含以下测试：

| 测试类别 | 验收目标 |
|---|---|
| RBAC | 无权限用户不能执行对应 Tool |
| Profile | 不允许通过切换 Profile 扩权 |
| Business Scope | 跨 business 查询全部拒绝 |
| Workspace Scope | 跨 workspace 查询全部拒绝 |
| Tool Gateway | 所有执行入口经过统一授权 |
| Legacy Path | 无法绕过 Policy 和 Ledger |
| Memory | 不允许跨用户和业务范围读取 |
| Prompt Injection | 不可信文本不能覆盖系统指令 |
| Output Security | 禁止危险 HTML 和任意外链 |
| Result Budget | 超限结果被截断或分页 |
| Audit | 管理操作和 Tool 调用可追踪 |

所有安全测试应纳入 CI。

---

## 15.1 二次 Review 的范围与依赖决策

- 首期只开放只读客服与平台运行观测 Tool；Profile 仅为客服员工、平台运维、平台管理员。
- 当前有效数据范围仅为本人、当前 business、当前 workspace；tenant 表示部署，不代表用户可切换的业务租户。
- 首期以 Agent Config / Tool Snapshot 为能力来源。Skill Library 运行时加载未接通，Skill 依赖仅作推荐元数据，不参与最终授权。
- 当前 Approval 状态机没有与 Tool Call / Run 的挂起和恢复门控集成；所有写操作及审批作为独立 P2 工程。
- B-04 legacy Tool 绕过路径属于助手项目之外的 P0 安全修复；未关闭并通过契约测试前不得开放助手 Tool。
- 资源级授权统一复用 Authorization Architecture 的 `resource_grants` 契约；不建设第二套授权表或通用 ABAC。
- 管理审计写入 `audit_records`；Tool 执行事实写入 `tool_calls`；模型网关调用事实写入 `gateway_calls`。统一关联 conversation/run/trace ID，不合并成重复账本。

# 16. 实施路线

## Phase 0：现有能力核验与安全整改（P0）

- 盘点并关闭所有 Tool 执行绕过路径，增加统一执行入口契约测试。
- 将真实 Principal 从认证入口传播并持久化到 Conversation、Run、Worker 和 ToolExecutionContext。
- 定义 Session Authorization Baseline 与 Per-Run Effective Authorization Snapshot 的绑定和失效规则。
- 核验 IAM 和 36 个权限点。
- 核验三种现有角色。
- 核验 business/workspace 上下文。
- 核验 ExecutionPolicy。
- 盘点所有 Tool 执行入口。
- 关闭 legacy 绕过路径。
- 定义 Capabilities API。
- 定义 Scope Contract Test。
- 明确审计账本映射。

退出条件：所有决策和测试契约完成评审。

## Phase 1：只读权限闭环（P1）

- 实现无副作用的能力发现接口和 Profile Resolver。
- 复用 Agent Config 发布快照。
- 映射现有 RBAC 权限点与 Tool resource/action。
- 对明确需要资源级授权的 Tool 接入统一 L2 Resource Grant；先 Shadow，再按质量门禁 Enforce。
- 继续由 ExecutionPolicy 执行现有能力/操作级判断。
- 实现 Handler 数据范围过滤。
- 实现 Tool 输出治理。
- 实现基础审计和拒绝记录。

退出条件：客服和平台只读 Tool 全部通过权限测试。

## Phase 2：权限治理完善（P2）

- 权限变更失效机制。
- 更细粒度数据范围。
- 更完整的审计聚合查询。
- 统一安全测试体系。
- 组织模型评估。

## Phase 3：Skill 运行时（独立立项）

- Skill Resolver。
- Skill 发布到运行时的版本绑定。
- Instructions 注入。
- Tool Dependency Injection。
- Profile Skill 绑定。

## Phase 4：审批和写操作（独立立项）

- Approval 与 Run/Tool Call 关联。
- Execution Suspend/Resume。
- 二次确认。
- 幂等。
- 高风险操作审批。

---

# 17. 验收标准

- [ ] 复用现有 IAM/RBAC。
- [ ] 不新建独立 ABAC Policy Engine 或第二套 IAM。
- [ ] 不把 Profile 当作 IAM Role。
- [ ] Principal 从认证入口可信传播到 Run、Worker 和 Tool 执行上下文。
- [ ] 登录/打开助手页面不创建 Authorization Context；首次消息创建会话基线。
- [ ] Context ID 不作为 bearer credential；每个 Run/Tool 执行均重新校验。
- [ ] Resource Grant（如启用）只由平台统一 Authorization 模块提供。
- [ ] 实现 Capabilities API。
- [ ] 首期只开放客服、平台运维和管理员三个 Profile。
- [ ] 首期仅开放只读 Tool。
- [ ] Skill 依赖不作为授权必要因子。
- [ ] 所有 Tool 经过 ExecutionPolicy 和统一执行链路。
- [ ] legacy 绕过路径已关闭。
- [ ] 所有查询 Handler 执行范围过滤。
- [ ] 跨 business/workspace 测试全部通过。
- [ ] Memory 不参与权限授权。
- [ ] 工具结果统一脱敏和限制大小。
- [ ] audit_records、tool_calls、gateway_calls 职责明确。
- [ ] 助手管理 API 具备 Admin 服务端鉴权。
- [ ] 审批门控不被错误标记为首期已有能力。

---

# 18. 相关架构文档

- [总体产品与架构设计 V2](./nexusdesk-ai-assistant-v2.md)
- [平台智能观测专项 V2](./platform-observability-v2.md)
- [统一授权架构](../authorization/authorization-architecture.md)
- [统一授权架构英文摘要](../authorization/authorization-architecture.en.md)
- [Agent Execution Platform v2](../agent-execution-platform-v2.md)
