# NexusDesk 统一权限架构设计（Authorization Architecture）

> **文档定位**：NexusDesk 平台统一权限体系架构设计基线  
> **设计版本**：V1.0  
> **适用范围**：NexusDesk Core、AI Assistant、Tool Center、Skill Center、Knowledge Center、Application、Metric Center  
> **设计原则**：统一授权模型、按需权限计算、最小权限原则、运行时强制鉴权、与 Agent Runtime 解耦  
> **当前实施范围**：以只读资源访问权限为主，预留写操作权限扩展能力。

---

# 一、设计背景

## 1.1 项目背景

随着 NexusDesk 从传统业务工作台逐步演进为 AI Agent 工作平台，原有权限体系已经无法完全满足 AI Assistant 的资源访问和执行安全需求。

传统系统权限主要关注：

- 用户可以访问哪些菜单和页面。
- 用户属于哪些角色。
- 用户可以执行哪些业务操作。
- 用户可以访问哪些业务数据。

但在 AI Assistant 场景中，权限控制对象进一步扩展。

例如，用户进入 AI 客服助手并发起对话：

> 帮我查询本周客服工单处理情况，并分析当前未解决工单数量较多的原因。

LLM 在处理请求时，可能需要：

1. 使用客服工单查询 Tool。
2. 使用客服工单分析 Skill。
3. 检索客服业务知识库。
4. 查询客服业务统计指标。
5. 读取相关业务数据。

此时，仅仅知道用户属于客服角色是不够的。

系统还必须知道：

- 用户可以使用哪些 Tool。
- 用户可以使用哪些 Skill。
- 用户可以访问哪些知识库。
- 用户可以检索知识库中的哪些 Collection 和 Document。
- 用户可以访问哪些 Application 和 Tab。
- 用户可以查询哪些 Metric。
- 用户可以查询哪些组织、部门和业务范围的数据。

此外，还需要确保 LLM 无法通过 Prompt Injection、错误规划或异常 Tool 调用绕过权限控制。

因此，NexusDesk 需要从传统 RBAC 权限体系逐步演进为面向 AI Agent 的统一资源授权体系。

## 1.2 设计目标

本次权限体系重构主要解决以下问题：

1. 建立统一的资源授权模型，支持不同业务模块的资源权限管理。
2. 保留现有 RBAC 身份和角色体系，在其基础上扩展资源级权限。
3. 支持 Tool、Skill、Knowledge、Application、Tab、Metric 等资源的统一授权。
4. 支持知识库精确到 Document 级别的权限控制。
5. 支持组织、部门、用户等不同维度的数据范围控制。
6. 在 AI Assistant 发起对话时，按需创建 AI Authorization Context。
7. 使 LLM 能够感知当前用户实际可以使用的资源。
8. 在 Tool、RAG、Metric 等实际执行入口进行服务端强制鉴权。
9. 不改变现有 Multi-Agent Engine 的执行模式。
10. 为后续 Codex CLI、其他 Agent Runtime 和沙箱执行机制预留扩展能力。
11. 当前优先实现只读权限，预留创建、修改、删除和审批等操作权限。

## 1.3 非目标

当前阶段不计划建设：

- 独立部署的 Resource Registry 微服务。
- 独立部署的 Authorization Context Service。
- 完整的企业级动态策略管理平台。
- AI 自动写入、修改、删除业务数据的能力。
- 复杂的审批工作流。
- 独立的沙箱权限管理系统。
- 全量资源自动发现和复杂资源生命周期管理。

以上能力可以根据后续业务规模和实际需求逐步扩展。

---

# 二、总体架构设计

## 2.1 核心设计原则

本次权限体系遵循以下原则。

### 原则一：保留 RBAC，扩展资源授权

继续使用现有 RBAC 体系管理用户、角色和基础权限。

在此基础上增加资源级授权、数据范围授权和 Assistant 级约束。

不另起一套与现有用户、角色体系割裂的权限系统。

### 原则二：统一授权语义，不建设重量级基础设施

Tool、Skill、Knowledge、Application、Tab、Metric 等资源使用统一的资源标识和授权模型。

Resource Registry 作为 Authorization Module 内部的轻量资源索引，不单独部署微服务。

各业务模块仍然负责自身资源的创建、更新、发布和生命周期管理。

### 原则三：LLM 感知权限，但不决定权限

LLM 可以根据当前授权资源进行任务规划、资源选择和 Tool 调用。

但真正的权限判定必须由 NexusDesk 后端完成。

不允许将权限判断交给 Prompt、LLM 或 Agent 自身实现。

### 原则四：按需创建权限上下文

不在用户登录或进入 AI Assistant 页面时预加载 AI 权限。

只有用户真正发起 AI 对话时，才创建 Authorization Context。

后续对话复用上下文引用，并通过权限版本、缓存失效和运行时鉴权确保权限有效性。

### 原则五：所有执行入口强制鉴权

Tool Gateway、Knowledge Retrieval、Metric Query Service 等执行组件必须执行最终授权检查。

不能因为 LLM 已经获取授权资源清单，就认为后续调用天然合法。

### 原则六：权限体系与 Agent Runtime 解耦

Authorization Context 作为 Agent Execution Context 的组成部分。

不改变现有 Multi-Agent Engine。

未来切换 ReAct、Codex CLI 或引入沙箱时，继续复用统一授权模型。

### 原则七：最小权限原则

用户只能访问当前用户、当前 Assistant 和当前 Session 共同允许的资源。

资源依赖关系不代表权限继承关系。

---

## 2.2 总体架构

```text
NexusDesk
│
├── Identity & RBAC
│   ├── User
│   ├── Role
│   ├── Organization
│   └── Department
│
├── Authorization Module
│   │
│   ├── Identity Resolver
│   │
│   ├── Role / Policy Resolver
│   │
│   ├── Resource Model
│   │
│   ├── Resource Permission
│   │
│   ├── Document ACL
│   │
│   ├── Data Scope Resolver
│   │
│   ├── Assistant Profile
│   │
│   ├── Authorization Context Manager
│   │
│   └── Runtime Policy Evaluator
│
├── AI Assistant Gateway
│   │
│   ├── Assistant Manager
│   ├── Session Manager
│   └── Conversation Manager
│
├── Agent Execution Platform
│   │
│   ├── Agent Execution Context
│   │
│   ├── Multi-Agent Engine
│   ├── ReAct Runtime
│   └── Runtime Provider
│
├── Resource Modules
│   │
│   ├── Tool Center
│   ├── Skill Center
│   ├── Knowledge Center
│   ├── Application
│   └── Metric Center
│
└── Runtime Enforcement
    │
    ├── Tool Gateway
    ├── Skill Runtime
    ├── Knowledge Retrieval
    ├── Metric Query Service
    └── Business Services
```

Authorization Module 是统一权限能力的逻辑边界，当前不要求独立部署。

---

# 三、统一权限模型

## 3.1 权限模型组成

采用 RBAC + ABAC + Resource Policy 的组合。

| 模型 | 职责 | 示例 |
|---|---|---|
| RBAC | 角色授权 | 客服人员拥有客服角色 |
| ABAC | 属性条件授权 | 只能访问所属部门的数据 |
| Resource Policy | 资源级授权 | 可以访问指定客服知识库 |
| Execution Policy | 执行行为限制 | 只允许查询，不允许写入 |

概念上：

```text
Effective Permission
    =
User Permission
    ∩ Assistant Policy
    ∩ Session Constraint
    ∩ Runtime Policy
```

其中：

- User Permission：用户通过角色、组织、部门和特殊授权获得的权限。
- Assistant Policy：当前 AI Assistant 允许访问的资源范围。
- Session Constraint：当前会话的额外执行限制。
- Runtime Policy：当前执行请求的最终安全约束。

需要注意：

用户通过多个角色获得的授权应支持合理的授权组合，不能简单地对角色权限取交集。

显式 DENY 优先于 ALLOW，未匹配授权规则时默认 DENY。

## 3.2 统一资源类型

首期统一支持以下资源类型：

| Resource Type | 说明 | 示例 |
|---|---|---|
| TOOL | AI 可调用工具 | 客服工单查询 |
| SKILL | Agent 技能 | 客服工单分析 |
| KNOWLEDGE_BASE | 知识库 | 客服 FAQ |
| COLLECTION | 知识集合 | 客服内部规范 |
| DOCUMENT | 知识库文档 | 退换货政策 |
| APPLICATION | 业务应用 | 客服应用 |
| TAB | 页面导航 | 客服统计 |
| METRIC | 业务指标 | 未解决工单数量 |

未来可以扩展：

- API
- DATASET
- REPORT
- WORKSPACE
- FILE
- COMPONENT
- ACTION

## 3.3 统一资源标识

资源采用统一命名规则：

```text
{resource_type}:{application}:{resource_name}
```

示例：

```text
tool:customer.ticket.query

skill:customer.ticket.analysis

knowledge:customer.service.faq

collection:customer.service.faq.common

document:customer.service.faq.refund-policy

app:customer-service

tab:customer-service.statistics

metric:customer.ticket.unresolved
```

资源 ID 应保持稳定，不应直接依赖数据库自增 ID 或展示名称。

资源标识主要用于跨模块识别和授权关联。

---

# 四、资源管理机制

## 4.1 设计原则

NexusDesk 当前规模不大，不建设独立 Resource Registry 服务。

采用轻量资源索引机制，作为 Authorization Module 的内部能力。

资源实际管理仍然归属于各业务模块：

| 资源 | 资源管理模块 |
|---|---|
| Tool | Tool Center |
| Skill | Skill Center |
| Knowledge Base | Knowledge Center |
| Collection | Knowledge Center |
| Document | Knowledge Center |
| Application | Application Management |
| Tab | Application / Navigation Management |
| Metric | Metric Center |

各模块在资源创建、发布或变更时，同步维护必要的资源索引和授权关联。

Authorization Module 不负责替代各业务模块的资源管理功能。

## 4.2 Resource Registry 最小数据结构

建议使用统一资源索引表：

```sql
CREATE TABLE auth_resource (
    id BIGINT PRIMARY KEY,

    resource_id VARCHAR(200) NOT NULL UNIQUE,

    resource_type VARCHAR(50) NOT NULL,

    resource_name VARCHAR(200),

    parent_resource_id VARCHAR(200),

    source_module VARCHAR(100),

    status VARCHAR(30) NOT NULL,

    metadata JSON,

    created_at TIMESTAMP,

    updated_at TIMESTAMP
);
```

字段说明：

| 字段 | 说明 |
|---|---|
| resource_id | 全局唯一资源标识 |
| resource_type | 资源类型 |
| resource_name | 资源名称 |
| parent_resource_id | 父级资源 ID |
| source_module | 资源所属模块 |
| status | 资源状态 |
| metadata | 必要的资源扩展信息 |

该表只保存授权所需的资源索引，不复制 Tool、Skill、Knowledge 等业务资源的完整信息。

## 4.3 资源同步机制

建议采用轻量同步方式：

```text
Tool Center
    |
    | Tool Created / Published
    v
Authorization Module
    |
    v
auth_resource

Knowledge Center
    |
    | Document Created / Updated
    v
Authorization Module
    |
    v
auth_resource
```

首期不需要建设复杂的资源发现和自动扫描机制。

如果当前系统已有统一事件机制，可以复用事件同步；否则先使用模块内服务调用。

资源删除、禁用或下线时，需要同步更新资源状态，确保失效资源不能继续被发现和调用。

---

# 五、用户、角色与授权管理

## 5.1 授权主体

授权主体统一支持：

| Subject Type | 说明 |
|---|---|
| USER | 用户 |
| ROLE | 角色 |
| ORGANIZATION | 组织 |
| DEPARTMENT | 部门 |

首期主要采用角色授权。

用户级授权作为特殊授权能力，用于处理少量例外场景。

组织和部门授权主要用于知识文档授权及数据范围控制。

## 5.2 授权管理原则

### 角色授权

角色是主要的授权管理入口。

例如：

```text
Role: CUSTOMER_SERVICE_AGENT
    |
    ├── Tool: ticket.query
    ├── Tool: ticket.statistics
    ├── Skill: ticket.analysis
    ├── Knowledge: customer.faq
    └── Metric: ticket.unresolved
```

用户通过角色获得对应资源权限。

### 用户特殊授权

对于少量特殊场景，允许直接针对用户授权。

例如：

- 某用户需要临时访问特定知识文档。
- 某用户需要访问额外的统计指标。
- 某用户需要获得特殊业务范围的数据查询权限。

用户级授权不能取代角色授权，也不应成为日常主要管理方式。

### 组织和部门授权

支持通过组织或部门授权共享资源。

例如：

```text
Organization: CUSTOMER_SERVICE
    |
    +── Department: AFTER_SALES
    |       |
    |       +── Document A
    |
    +── Department: COMPLAINT
            |
            +── Document B
```

用户通过所属组织或部门获得相应授权。

## 5.3 权限合并规则

建议采用以下规则：

1. 用户有效身份必须通过认证。
2. 租户和组织边界必须满足。
3. 用户所有有效角色的 ALLOW 授权可以组合。
4. 用户级、组织级、部门级授权可以参与授权决策。
5. 显式 DENY 优先于 ALLOW。
6. Assistant Profile 不允许扩大用户权限。
7. Session 和 Runtime Policy 不允许扩大用户权限。
8. 没有匹配授权时默认 DENY。

---

# 六、权限策略设计

## 6.1 Policy 模型

统一策略模型建议包含：

```yaml
policy:
  policy_id: "policy:customer.ticket.query"

  name: "客服工单查询权限"

  subject:
    type: ROLE
    id: "CUSTOMER_SERVICE_AGENT"

  resource:
    id: "tool:customer.ticket.query"
    type: TOOL

  effect: ALLOW

  actions:
    - DISCOVER
    - INVOKE

  conditions:
    tenant_id: "current_tenant"
    organization_scope: "CURRENT_ORGANIZATION"

  enabled: true
```

## 6.2 Policy Effect

统一支持：

```text
ALLOW
DENY
```

显式拒绝优先。

如果没有任何授权规则匹配，则拒绝访问。

## 6.3 首期 Action 定义

当前只实现只读相关 Action。

| Action | 说明 | 实施状态 |
|---|---|---|
| DISCOVER | 发现资源 | 实现 |
| ACCESS | 访问应用或页面 | 实现 |
| READ | 读取资源 | 实现 |
| SEARCH | 搜索知识内容 | 实现 |
| QUERY | 查询业务数据和指标 | 实现 |
| INVOKE | 调用只读 Tool | 实现 |
| USE | 使用 Skill | 实现 |
| CREATE | 创建资源或业务数据 | 预留 |
| UPDATE | 修改资源或业务数据 | 预留 |
| DELETE | 删除资源或业务数据 | 预留 |
| APPROVE | 审批 | 预留 |

未来扩展写操作时，只增加对应 Action 和执行策略，不需要重构整个权限模型。

## 6.4 数据库建议

核心策略表：

```sql
CREATE TABLE auth_policy (
    id BIGINT PRIMARY KEY,

    policy_code VARCHAR(200) NOT NULL UNIQUE,

    policy_name VARCHAR(200) NOT NULL,

    resource_id VARCHAR(200),

    effect VARCHAR(20) NOT NULL,

    actions JSON NOT NULL,

    conditions JSON,

    enabled BOOLEAN DEFAULT TRUE,

    created_at TIMESTAMP,

    updated_at TIMESTAMP
);
```

授权主体关联表：

```sql
CREATE TABLE auth_policy_binding (
    id BIGINT PRIMARY KEY,

    subject_type VARCHAR(30) NOT NULL,

    subject_id VARCHAR(200) NOT NULL,

    policy_id BIGINT NOT NULL,

    scope_type VARCHAR(30),

    scope_id VARCHAR(200),

    created_at TIMESTAMP
);
```

数据范围规则应使用结构化字段进行表达和验证，不允许将未经验证的 SQL 条件直接传给数据库执行。

---

# 七、Knowledge Center 文档级权限设计

## 7.1 设计目标

知识库权限必须支持精确到具体 Document 的访问控制。

只控制 Knowledge Base 级别是不够的。

同一个知识库可能包含：

- 普通业务 FAQ。
- 内部业务规范。
- 客户隐私资料。
- 部门内部文档。
- 管理层专属文档。

不同用户可能拥有不同文档访问权限。

因此采用三级授权模型：

```text
Knowledge Base
    |
    +── Collection
    |      |
    |      +── Document A
    |      +── Document B
    |      +── Document C
    |
    +── Collection
           |
           +── Document D
           +── Document E
```

## 7.2 授权层级

| 层级 | 控制范围 |
|---|---|
| Knowledge Base | 是否可以访问知识库 |
| Collection | 是否可以搜索知识集合 |
| Document | 是否可以读取具体文档 |

Document 是最终的数据访问控制单位。

## 7.3 授权主体

文档授权必须支持：

- 用户直接授权。
- 角色授权。
- 组织授权。
- 部门授权。

示例：

```yaml
document_acl:
  document_id: "document:customer.service.faq.refund-policy"

  permissions:
    - subject_type: ROLE
      subject_id: CUSTOMER_SERVICE_AGENT
      action: READ
      effect: ALLOW

    - subject_type: DEPARTMENT
      subject_id: AFTER_SALES
      action: READ
      effect: ALLOW

    - subject_type: USER
      subject_id: user_001
      action: READ
      effect: DENY
```

用户最终是否能读取文档，需要结合所有有效授权规则计算。

## 7.4 继承规则

建议采用以下继承规则：

1. Knowledge Base 定义默认访问边界。
2. Collection 可以进一步缩小访问范围。
3. Document 可以定义更细粒度的授权。
4. 下级资源不能突破上级资源的拒绝边界。
5. 显式 DENY 优先于 ALLOW。
6. 没有匹配规则时默认 DENY。

例如：

```text
Knowledge Base: customer.faq
    ALLOW
      |
      +── Collection: common
      |      ALLOW
      |        |
      |        +── Document A: ALLOW
      |        +── Document B: DENY
      |
      +── Collection: internal
             DENY
               |
               +── Document C: DENY
```

用户即使拥有 Document C 的直接授权，也不能绕过 Collection 的显式拒绝。

## 7.5 RAG 检索安全

RAG 必须在向量检索阶段执行 ACL 过滤。

不允许采用先检索所有文档，再过滤无权限结果的方式。

正确流程：

```text
User Query
    |
    v
Authorization Module
    |
    v
获取当前用户可访问的 Document 范围
    |
    v
Knowledge Retrieval
    |
    v
Vector Search + Document ACL Filter
    |
    v
返回授权范围内的 Chunk
    |
    v
Document Permission Revalidation
    |
    v
LLM Context
```

## 7.6 Chunk 权限继承

每个 Chunk 必须保留所属 Document 的标识和必要的授权元数据。

示例：

```json
{
  "chunk_id": "chunk_001",
  "document_id": "document:customer.service.faq.refund-policy",
  "knowledge_base_id": "knowledge:customer.service.faq",
  "collection_id": "collection:customer.service.faq.common",
  "content": "退换货处理规则..."
}
```

所有 Chunk 自动继承所属 Document 的权限。

权限变化时，必须立即影响相关 Chunk 的检索结果。

不应该依赖重新生成 Embedding 才能使权限变化生效。

## 7.7 文档权限缓存与失效

文档 ACL 变化时，需要：

- 更新文档权限版本。
- 使相关授权缓存失效。
- 使相关检索结果缓存失效。
- 阻止旧权限下的文档内容继续进入 LLM Context。

缓存必须考虑用户身份、租户、Assistant、权限版本等隔离因素。

---

# 八、Assistant Profile 权限设计

## 8.1 设计目标

不同 AI Assistant 应该拥有不同的资源访问边界。

例如：

- AI 客服只能使用客服业务相关资源。
- AI 财务只能使用财务业务相关资源。
- AI 运营只能使用运营业务相关资源。
- AI 运维只能使用运维相关资源。

为此引入 Assistant Profile。

Assistant Profile 是助手级别的资源约束模板，不是用户权限本身。

## 8.2 Profile 示例

```yaml
assistant_profile:
  id: "ai-customer-service"

  name: "AI 客服"

  resource_types:
    - TOOL
    - SKILL
    - KNOWLEDGE_BASE
    - COLLECTION
    - DOCUMENT
    - APPLICATION
    - TAB
    - METRIC

  allowed_applications:
    - "customer-service"

  allowed_resource_patterns:
    - "tool:customer.*"
    - "skill:customer.*"
    - "knowledge:customer.*"
    - "metric:customer.*"

  execution_policy:
    access_mode: READ_ONLY

  security:
    default_effect: DENY
    enforce_data_scope: true
    enforce_runtime_authorization: true
```

以上配置中的资源范围仅表示 Assistant 的允许边界，不代表当前用户自动获得这些资源的权限。

## 8.3 最终权限计算

```text
User Permission
       |
       v
Assistant Profile
       |
       v
Session Constraint
       |
       v
Runtime Policy
       |
       v
Effective Permission
```

例如：

用户拥有：

```text
Tool A
Tool B
Tool C
Skill A
Knowledge A
Knowledge B
Metric A
Metric B
```

AI 客服 Profile 允许：

```text
Tool A
Tool B
Skill A
Knowledge A
Metric A
```

最终 AI 客服只能使用：

```text
Tool A
Tool B
Skill A
Knowledge A
Metric A
```

即使用户在其他业务模块拥有 Tool C，也不能在 AI 客服助手中调用 Tool C。

---

# 九、AI Authorization Context 设计

## 9.1 设计目标

AI Authorization Context 是当前 AI 对话任务的有效授权上下文。

它负责向 Agent Runtime 提供当前用户、当前 Assistant、当前 Session 下的授权信息。

它不是独立 Agent，也不是独立微服务。

它是 Authorization Module 提供的一项能力，同时也是 Agent Execution Context 的一个组成部分。

## 9.2 上下文结构

建议采用：

```json
{
  "context_id": "auth_ctx_001",

  "principal": {
    "user_id": "user_001",
    "tenant_id": "tenant_001",
    "organization_id": "org_001",
    "department_ids": [
      "dept_001"
    ],
    "roles": [
      "CUSTOMER_SERVICE_AGENT"
    ]
  },

  "assistant": {
    "assistant_id": "ai-customer-service",
    "profile_id": "customer-service"
  },

  "session": {
    "session_id": "session_001"
  },

  "authorization": {
    "policy_version": 12,
    "resource_permissions": {},
    "data_scope": {}
  },

  "execution_policy": {
    "access_mode": "READ_ONLY"
  },

  "expires_at": "2026-12-03T22:00:00+08:00"
}
```

以上是结构示例。

实际权限明细可以采用按需加载方式，不要求全部写入上下文。

## 9.3 权限上下文与 Agent Execution Context 的关系

建议统一执行上下文：

```text
Agent Execution Context
│
├── Identity Context
│   ├── User ID
│   ├── Tenant ID
│   ├── Organization ID
│   └── Roles
│
├── Conversation Context
│   ├── Session ID
│   ├── Conversation History
│   └── Current Message
│
├── Assistant Context
│   ├── Assistant ID
│   └── Assistant Profile
│
├── Authorization Context
│   ├── Context ID
│   ├── Policy Version
│   ├── Resource Permissions
│   └── Data Scope
│
└── Runtime Context
    ├── Runtime Provider
    ├── Execution ID
    ├── Workspace
    └── Execution State
```

现有 Multi-Agent Engine 继续负责 Agent 调度和执行。

Authorization Context 由后端注入，不依赖具体 Agent Runtime。

## 9.4 按需创建机制

不在以下阶段创建权限上下文：

- 用户登录。
- 用户进入 AI Assistant 页面。
- 用户浏览普通业务页面。

只在用户首次发起 AI 对话时创建。

具体流程：

```text
User Login
    |
    v
正常加载 NexusDesk
    |
    v
打开 AI Assistant
    |
    v
不创建 Authorization Context
    |
    v
User Sends Message
    |
    v
AI Assistant Gateway
    |
    v
获取当前登录用户身份
    |
    v
创建 Authorization Context
    |
    v
Agent Runtime
```

这样可以避免用户从未使用 AI 助手，却在系统中额外生成一份 AI 权限上下文。

## 9.5 后续对话复用

同一个 Session 的后续消息不需要重新计算全部权限。

建议：

1. 首次对话创建 Authorization Context。
2. 后续对话复用 Context ID。
3. 每次实际资源执行时校验权限版本和具体授权。
4. 权限发生变化时，使旧上下文失效或重新计算。
5. Session 结束或过期后释放上下文。

上下文 TTL 应可配置，不能无限期有效。

## 9.6 按需资源发现

不建议每次初始化时将全部资源权限塞入 LLM Prompt。

采用：

**权限上下文预计算 + 按需资源发现 + 执行时最终鉴权。**

例如：

```text
discover_resources(
    resource_type = TOOL,
    keyword = "customer ticket"
)
```

后端只返回当前用户在当前 Assistant 下允许发现的 Tool。

支持：

```text
TOOL
SKILL
KNOWLEDGE_BASE
COLLECTION
DOCUMENT
METRIC
APPLICATION
TAB
```

资源发现结果可以用于 LLM 规划，但不能替代执行阶段的权限校验。

---

# 十、AI 对话权限执行流程

## 10.1 首次对话流程

```mermaid
sequenceDiagram
    participant U as User
    participant G as AI Gateway
    participant A as Authorization Module
    participant P as Policy Evaluator
    participant L as LLM Runtime

    U->>G: 首次发送消息
    G->>A: 获取当前用户身份和 Assistant
    A->>P: 计算用户和 Assistant 的有效授权
    P-->>A: 返回权限摘要
    A-->>G: 创建 Authorization Context
    G->>L: 注入 Agent Execution Context
    L-->>G: 开始任务规划
    G-->>U: 返回处理结果
```

## 10.2 后续对话流程

```mermaid
sequenceDiagram
    participant U as User
    participant G as AI Gateway
    participant A as Authorization Module
    participant L as LLM Runtime
    participant T as Tool Gateway

    U->>G: 发送后续消息
    G->>A: 获取并验证 Context ID
    A-->>G: 返回有效上下文
    G->>L: 复用 Agent Execution Context
    L->>T: 调用 Tool
    T->>A: 检查资源和操作权限
    A-->>T: ALLOW / DENY
    T-->>L: 执行结果
    L-->>G: 返回结果
    G-->>U: 对话响应
```

## 10.3 资源执行时鉴权

所有资源执行必须进行服务端授权检查。

| 执行模块 | 鉴权要求 |
|---|---|
| Tool Gateway | Tool 发现、调用权限 |
| Skill Runtime | Skill 使用权限 |
| Knowledge Retrieval | Knowledge Base、Collection、Document 权限 |
| Metric Query Service | Metric、Dimension、Data Scope 权限 |
| Application API | Application、Tab 和具体业务接口权限 |

即使 LLM 已经获得某个资源的访问信息，执行时仍然必须检查。

## 10.4 越权访问处理

例如，当前用户只有客服权限，LLM 却尝试调用财务查询 Tool。

执行流程：

```text
LLM
 |
 | 请求财务 Tool
 v
Tool Gateway
 |
 v
Authorization Module
 |
 v
检查 User + Assistant + Resource + Action
 |
 v
DENY
 |
 v
拒绝执行
 |
 v
记录审计日志
```

统一错误结构：

```json
{
  "success": false,
  "error_code": "RESOURCE_ACCESS_DENIED",
  "message": "当前助手没有访问该资源的权限"
}
```

错误响应不应向 LLM 暴露无权限资源的敏感信息。

---

# 十一、Multi-Agent Engine 和未来沙箱兼容设计

## 11.1 不改变现有 Multi-Agent Engine

Authorization Context 不作为独立 Agent，也不负责任务规划。

它只提供授权信息和执行边界。

现有 Multi-Agent Engine 继续负责：

- Supervisor 调度。
- Worker 管理。
- 任务拆解。
- Agent 执行。
- 执行状态管理。

权限模块负责：

- 当前用户身份确认。
- 资源授权。
- 数据范围控制。
- 执行时鉴权。

## 11.2 Multi-Agent 权限传递

Supervisor 和 Worker 使用同一任务的授权边界。

但 Worker 不应自动获得 Supervisor 所有可能的权限。

建议采用：

```text
Supervisor
    |
    +── Worker A
    |      └── 仅使用工单查询权限
    |
    +── Worker B
    |      └── 仅使用知识检索权限
    |
    +── Worker C
           └── 仅使用指标查询权限
```

每个 Worker 的最终权限由以下因素决定：

```text
User Permission
    +
Assistant Profile
    +
Task Authorization Scope
    +
Worker Capability
```

Worker 的资源调用仍需经过统一 Runtime Enforcement。

资源依赖关系不等于权限继承关系。

## 11.3 沙箱兼容

未来引入 Sandbox Runtime 时，权限模块不需要重构。

沙箱主要负责执行环境隔离：

- 文件系统隔离。
- 进程隔离。
- 网络访问限制。
- CPU 和内存限制。
- 执行环境安全。

Authorization Module 负责业务资源授权。

未来可以通过短时、受限的执行凭证传递授权边界：

```json
{
  "execution_id": "exec_001",
  "principal_id": "user_001",
  "assistant_id": "ai-customer-service",
  "authorization_context_id": "auth_ctx_001",
  "policy_version": 12,
  "expires_at": "2026-12-03T22:00:00+08:00"
}
```

该结构仅表示服务端引用关系，不是直接授权凭证。

如需要跨沙箱传递权限，必须由服务端签发经过签名、具备有效期和受众约束的执行凭证。

沙箱中的 Agent 只能通过受控 Gateway 访问业务服务。

不允许直接访问业务数据库或绕过 Tool Gateway。

---

# 十二、首期只读权限设计

## 12.1 当前实施范围

首期只实现资源发现、读取、查询和只读 Tool 调用。

不允许通过 AI Assistant 自动执行：

- 创建业务数据。
- 修改业务数据。
- 删除业务数据。
- 审批业务操作。

## 12.2 各资源权限

| 资源类型 | 首期支持权限 |
|---|---|
| Tool | DISCOVER、INVOKE |
| Skill | DISCOVER、USE |
| Knowledge Base | DISCOVER、SEARCH |
| Collection | DISCOVER、SEARCH |
| Document | READ、SEARCH |
| Application | ACCESS |
| Tab | ACCESS |
| Metric | DISCOVER、QUERY |

## 12.3 Tool 只读约束

Tool 必须明确声明访问模式：

```yaml
tool:
  id: "tool:customer.ticket.query"

  access_mode: READ_ONLY

  actions:
    - DISCOVER
    - INVOKE
```

不能根据 Tool 名称或 LLM 描述推断其是否只读。

Tool Gateway 必须验证实际执行能力。

## 12.4 数据范围权限

只读不意味着没有数据安全风险。

例如：

- 用户可以查询全部部门的工单。
- 用户只能查询所属部门的工单。
- 用户只能查询自己负责的工单。

这些都属于不同的数据范围权限。

首期必须支持：

- Tenant Scope。
- Organization Scope。
- Department Scope。
- User Scope。
- 必要的业务数据范围。

数据范围由服务端计算和注入。

LLM 可以提出查询条件，但不能扩大实际数据范围。

---

# 十三、Application / Tab 权限设计

页面权限与数据权限独立管理。

资源层级：

```text
Application
    |
    +── Tab
          |
          +── Page
                |
                +── Component
```

首期优先接入 Application 和 Tab 权限。

具体页面、组件权限可以复用现有权限体系，按业务需要扩展。

特别注意：

- 用户没有某个 Tab 权限，不代表一定没有底层 Metric 权限。
- 用户有某个 Tab 权限，不代表拥有该页面全部数据的查询权限。
- AI Assistant 查询指标必须独立校验 Metric 和 Data Scope。

---

# 十四、Metric 查询权限设计

## 14.1 Metric 权限维度

Metric 查询权限不仅要判断能否查询某个指标，还需要控制：

| 维度 | 示例 |
|---|---|
| Metric | 未解决工单数量 |
| Dimension | 部门、工单类型、优先级 |
| Time Range | 最近 30 天、年度数据 |
| Aggregation | COUNT、SUM、AVG |
| Data Scope | 当前部门、指定组织 |
| Sensitive Fields | 客户手机号、身份信息 |
| Export | 数据导出 |

首期重点实现 Metric、Dimension、Time Range、Aggregation 和 Data Scope 权限。

写操作、数据导出等能力后续再扩展。

## 14.2 查询执行链路

```text
LLM
  |
  v
选择 Metric 和查询条件
  |
  v
Metric Query Service
  |
  v
Authorization Module
  |
  | Metric / Dimension / Time Range / Data Scope
  v
Metric Handler
  |
  v
Business Data Source
  |
  v
Authorized Result
```

不允许 LLM 直接生成 SQL 访问业务数据库。

业务查询通过受控 Metric Handler 执行。

---

# 十五、Authorization API 设计

## 15.1 创建权限上下文

```http
POST /api/v1/authorization/context
```

请求：

```json
{
  "assistant_id": "ai-customer-service",
  "session_id": "session_001"
}
```

当前用户身份从服务端认证上下文获取，不信任客户端传入的 user_id。

返回：

```json
{
  "context_id": "auth_ctx_001",
  "assistant_id": "ai-customer-service",
  "session_id": "session_001",
  "policy_version": 12,
  "expires_at": "2026-12-03T22:00:00+08:00"
}
```

## 15.2 获取授权资源

```http
POST /api/v1/authorization/resources/discover
```

请求：

```json
{
  "context_id": "auth_ctx_001",
  "resource_type": "TOOL",
  "keyword": "customer ticket"
}
```

只返回当前用户在当前 Assistant 下有权发现的资源。

## 15.3 权限检查

```http
POST /api/v1/authorization/check
```

请求：

```json
{
  "context_id": "auth_ctx_001",
  "resource_id": "tool:customer.ticket.query",
  "action": "INVOKE"
}
```

返回：

```json
{
  "decision": "ALLOW",
  "reason_code": "ROLE_PERMISSION_GRANTED",
  "policy_version": 12
}
```

## 15.4 数据范围查询

```http
POST /api/v1/authorization/data-scope
```

请求：

```json
{
  "context_id": "auth_ctx_001",
  "resource_id": "metric:customer.ticket.unresolved",
  "action": "QUERY"
}
```

返回：

```json
{
  "decision": "ALLOW",
  "scope": {
    "organization_ids": [
      "org_001"
    ],
    "department_ids": [
      "dept_001"
    ]
  }
}
```

以上 API 是逻辑接口建议，实际可以根据现有服务边界合并，不要求全部独立部署。

## 15.5 API 安全约束

所有权限 API 必须满足：

1. 当前用户身份来自服务端认证上下文。
2. Context ID 不能被当成独立授权凭证。
3. Context 必须绑定 User、Tenant、Assistant、Session。
4. 跨用户访问 Context 必须拒绝。
5. 运行时执行必须重新鉴权。
6. 数据范围不能由客户端或 LLM 自行修改。
7. 权限服务不可用时，敏感访问默认拒绝。

---

# 十六、权限缓存和失效机制

## 16.1 缓存策略

Authorization Context 是短生命周期对象。

建议：

- Redis：已有 Redis 时复用，用于短期上下文和授权缓存。
- PostgreSQL：持久化授权策略和授权关系。
- 应用内缓存：可用于初期简单场景。
- 消息机制：复用现有消息设施传播权限变更事件。

不为了权限体系单独引入新的基础设施。

## 16.2 权限版本

每次权限策略发生变化时，应更新对应的策略版本。

上下文保存创建时的 Policy Version。

执行时发现版本不一致，需要重新验证权限或使旧上下文失效。

## 16.3 权限变化处理

```text
Authorization Policy Changed
        |
        v
Update Policy Version
        |
        v
Publish Invalidation Event
        |
        +----> AI Gateway
        |
        +----> Tool Gateway
        |
        +----> Knowledge Service
        |
        +----> Metric Service
```

权限变更不能仅依赖缓存自然过期。

对 Document ACL 变更，还必须同步失效相关的检索结果缓存。

---

# 十七、权限审计设计

所有重要授权行为都应该有审计记录。

建议记录：

| 字段 | 说明 |
|---|---|
| user_id | 当前用户 |
| tenant_id | 租户 |
| assistant_id | 当前 Assistant |
| session_id | 当前 Session |
| execution_id | 当前执行任务 |
| resource_id | 资源标识 |
| action | 请求操作 |
| decision | ALLOW / DENY |
| reason_code | 授权原因 |
| policy_version | 策略版本 |
| timestamp | 决策时间 |

重点记录：

- 权限上下文创建。
- 资源发现。
- Tool 调用。
- Skill 使用。
- Document 检索。
- Metric 查询。
- 越权访问拒绝。
- 权限策略变更。
- 文档 ACL 变更。

审计日志不应记录不必要的敏感业务数据或完整知识文档内容。

---

# 十八、实施路线

采用分阶段实施方式，优先解决当前 AI Assistant 的只读访问安全问题。

## Phase 1：统一授权基础能力

目标：建立统一授权模型和运行时鉴权机制。

主要任务：

- 梳理现有 RBAC。
- 梳理 ExecutionPolicy 和 PolicyProvider。
- 定义统一 Resource ID。
- 建立轻量 auth_resource。
- 建立统一 Policy 模型。
- 实现 Authorization Context。
- 实现首次对话按需创建。
- 实现上下文复用和版本验证。
- Tool Gateway 强制鉴权。
- 关闭 legacy Tool 绕过路径。

## Phase 2：知识库与数据权限

目标：确保 AI Assistant 只能读取授权范围内的数据。

主要任务：

- Knowledge Base 权限。
- Collection 权限。
- Document ACL。
- 用户、角色、组织、部门授权。
- Chunk 继承 Document 权限。
- RAG 检索阶段 ACL 过滤。
- Metric 查询权限。
- Data Scope。
- 敏感字段控制。

## Phase 3：Assistant 与资源权限完善

目标：实现不同业务助手之间的资源隔离。

主要任务：

- Assistant Profile。
- Skill 权限。
- Skill 依赖资源校验。
- Application 权限。
- Tab 权限。
- Assistant 资源白名单。
- Multi-Agent Worker 权限边界。
- 权限变更和缓存失效。

## Phase 4：权限管理和企业级治理

目标：提升权限配置、审计和治理能力。

主要任务：

- 角色资源授权管理界面。
- 用户特殊授权。
- 组织、部门授权。
- Document ACL 管理界面。
- 权限模拟和调试。
- 完整审计能力。
- 动态 ABAC 策略。
- 权限异常检测。

## Phase 5：未来扩展

根据业务需要扩展：

- CREATE / UPDATE / DELETE。
- APPROVE。
- 高风险操作审批。
- 沙箱执行凭证。
- Capability-based Authorization。
- 更复杂的多租户授权策略。

---

# 十九、核心架构决策记录（ADR）

| 编号 | 架构决策 | 结论 |
|---|---|---|
| ADR-001 | 是否保留 RBAC | 保留现有 RBAC |
| ADR-002 | 是否引入 ABAC | 引入必要的属性授权 |
| ADR-003 | 是否建设独立 Resource Registry | 不建设独立服务，采用轻量资源索引 |
| ADR-004 | 是否支持 Document 级权限 | 必须支持 |
| ADR-005 | 是否支持多种文档授权主体 | 支持用户、角色、组织、部门 |
| ADR-006 | 是否独立部署 Authorization Context Service | 不需要 |
| ADR-007 | 是否改变 Multi-Agent Engine | 不改变 |
| ADR-008 | 是否兼容未来沙箱 | 通过受限执行凭证扩展 |
| ADR-009 | 是否登录时预加载 AI 权限 | 不需要 |
| ADR-010 | 是否进入 Assistant 页面时初始化权限 | 不需要 |
| ADR-011 | 何时创建 Authorization Context | 首次发起对话时 |
| ADR-012 | 后续对话是否重新计算全部权限 | 不需要，复用上下文并验证版本 |
| ADR-013 | Tool 是否必须运行时鉴权 | 必须 |
| ADR-014 | RAG 是否允许检索后过滤 | 不允许，必须在检索阶段过滤 |
| ADR-015 | 首期是否支持写操作 | 不支持 |
| ADR-016 | 是否预留写操作权限 | 预留 |
| ADR-017 | 是否首期实现数据范围权限 | 必须 |
| ADR-018 | 是否支持用户特殊授权 | 支持，作为例外授权 |
| ADR-019 | 是否支持组织和部门授权 | 支持 |
| ADR-020 | 是否要求 LLM 负责最终权限判断 | 不允许 |

---

# 二十、最终架构总结

NexusDesk 统一权限体系的核心定位：

**以现有 RBAC 为身份和角色基础，以统一资源模型为授权对象，以 ABAC 和资源策略为授权规则，以 AI Authorization Context 为 Agent 权限上下文，以 Runtime Enforcement 为最终安全边界。**

整体遵循以下架构关系：

```text
Identity & RBAC
       |
       v
Unified Authorization Module
       |
       +── Resource Model
       |
       +── Policy Engine
       |
       +── Document ACL
       |
       +── Data Scope
       |
       +── Assistant Profile
       |
       v
AI Authorization Context
       |
       v
Agent Execution Context
       |
       v
Multi-Agent Engine / Runtime Provider
       |
       v
Runtime Enforcement
       |
       v
Business Resources
```

最终需要坚持的原则：

1. 用户权限以角色授权为主，支持少量用户级特殊授权。
2. 知识库权限必须精确到 Document。
3. 文档权限支持用户、角色、组织、部门四种授权主体。
4. Resource Registry 采用轻量内部资源模型，不单独建设服务。
5. Authorization Context 只在用户首次发起 AI 对话时创建。
6. 后续对话复用上下文引用，通过版本校验和运行时鉴权保证安全。
7. Authorization Context 与 Multi-Agent Engine 解耦。
8. 未来引入沙箱不改变现有权限模型。
9. 首期只实现只读资源权限和数据范围控制。
10. Tool、RAG、Metric 等所有执行入口必须进行服务端最终鉴权。
11. LLM 负责理解和选择授权资源，不负责决定用户是否有权限。
12. 默认拒绝未授权访问，显式拒绝优先。

这套设计既能够满足当前 NexusDesk AI Assistant 的权限需求，也不会为当前项目引入过多基础设施，同时为未来更多 AI 岗位、Agent Runtime 和沙箱执行能力提供统一的权限基础。