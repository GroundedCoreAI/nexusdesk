# NexusDesk AI Assistant 架构评审报告

| 项目 | 内容 |
|---|---|
| 评审对象 | [总体设计](./nexusdesk-ai-assistant.md) · [权限与能力治理](./assistant-permission-and-capability.md) · [平台智能观测](./platform-observability.md) |
| 评审类型 | 架构可行性与实施风险评审 |
| 评审基线 | 分支 `integration`，提交 `ced59b5` |
| 评审日期 | 2026-11-29 |
| 评审状态 | AI 辅助评审 · 结论待人工确认 |
| 评审方式 | 文档全文通读 + 后端 / 前端 / 部署静态代码盘点（只读） |
| 修订 | 2026-11-29 · 按复核意见修正阻断定级、归因表述、权限点数量与数据模型计数 |
| 总体结论 | **有条件可行（Conditionally Feasible）**：方向正确，但需按阶段处置 5 个阻断项并明确 6 个决策；B-01/B-03 阻断原文 Phase 2/P1，B-04 作为独立 P0 先行修复 |

> 本报告基于静态代码阅读，未执行运行时验证、压测或安全测试。所有“不存在 / 未接入”的判断应在实施目标分支上二次核验。文中路径均为仓库相对路径。

---

## 1. 结论摘要

1. 三份文档的产品定位、权限边界和安全原则总体正确，非目标清晰，且明确区分“规划”与“已实现”，属于质量较高的架构基线。
2. 仓库底座比文档假设更扎实：身份与权限（固定 RBAC）、工具目录与网关、模型网关（版本化配置方案）、执行平台（Run/Worker/Lease/事件/用量）、会话、Memory/Summary、审批域、审计、Skill 库均已存在真实实现。
3. 但文档把三条**尚未打通**的链路当作可直接复用的能力，低估了落地成本：Skill 运行时加载、数据范围 / 组织模型、审批与工具执行门控。文档虽有 Phase 0 盘点提示，但没有把这些缺口标成显式前置依赖；此外还存在一条**绕过策略与审计**的 legacy 工具执行路径。
4. 观测专项在当前代码上属于**独立工程建设**（无 Prometheus / OpenTelemetry / 结构化日志 / 独立观测存储），不是对现有能力的增量增强。文档已将其定位为独立专项并安排 Phase 0 盘点，这属于范围与依赖风险；它不应作为助手首期的前置条件。
5. 文档明确 Profile 不等于 IAM Role，但 6 个 Profile 中财务、运营缺少对应业务应用，客服主管缺少组织/团队模型，ITSM 仅为骨架。首期现实范围只能收敛为**客服 + 平台运行观测**。
6. 建议：不要按原文直接推进 Phase 2/P1（Skill 运行时、审批门控）。先通过第 6 节的 6 个决策门，把首期收敛为**复用现有原语的只读垂直闭环**；B-01/B-03 阻断的是原文 Phase 2/P1，而不是第 7 节的只读首期。

---

## 2. 评审范围与方法

**评审文档**

- `docs/architecture/ai-assistant/nexusdesk-ai-assistant.md`
- `docs/architecture/ai-assistant/assistant-permission-and-capability.md`
- `docs/architecture/ai-assistant/platform-observability.md`

**核对的代码范围**

- `backend/src/agent_platform/core_platform/`：identity、access_control、tenant_isolation、policy_harness、tool_gateway、model_gateway、observability、monitoring、agent_runtime、agent_execution
- `backend/src/agent_platform/business_capabilities/`：skill_library、memory、conversation、approval、customer_service、open_platform
- `backend/src/agent_platform/applications/`：customer_service、itsm、platform_runtime
- `backend/migrations/versions/`
- `frontend/src/`
- `compose.yaml`、`deploy/*/compose.yaml`

**方法**

1. 通读三份文档，提取其能力假设与验收标准。
2. 以只读方式盘点对应模块的模型、服务、路由、迁移与部署配置。
3. 将文档术语映射到代码实体，标注“已存在 / 部分存在 / 不存在”。
4. 按“阻断 / 高 / 中 / 文档质量”分级给出发现与建议。

**局限**

- 未运行测试、服务或压测；未做数据流动态验证。
- 未覆盖前端交互细节与多引擎运行验证。
- 评审结论不替代产品、安全与运维负责人的正式决策。

---

## 3. 文档定义的功能范围

| 文档 | 定义内容 |
|---|---|
| 总体设计 | 平台级统一自然语言入口；工作台右下角面板 + 全局悬浮入口 + 全屏工作区；单一逻辑助手 + 多 Profile；Assistant Orchestrator / Session 与执行平台的职责边界；Skill、Tool、Model、Memory 的复用原则；只读优先与风险分级；上下文三分法；数据可信度；Phase 0–4 路线与验收标准 |
| 权限专项 | 七因子有效权限模型；登录预加载 + 请求预判 + 执行时实时授权；Profile 不是 IAM Role；Skill 只声明依赖、不授予权限；Tool Gateway 统一授权；服务端数据范围强制过滤；数据敏感分级；L0–L3 风险分级与审批；管理后台权限矩阵；审计事件；会话与 Memory 隔离 |
| 观测专项 | 业务 / 平台运行 / 基础设施三类数据域；Metrics / Logs / Traces / Events / Alerts 五类信号；独立采集与存储；Metric Catalog；受控观测查询 API；统一结果信封与六种数据状态；告警与降级；AI 运维 Skill 与“事实 / 推断”分离 |

---

## 4. 可行性矩阵

| 文档能力 | 代码现状 | 关键证据 | 可行性 |
|---|---|---|---|
| 统一助手入口与 UI | 不存在控制台内全局助手；现有 `embed.js` 悬浮组件与页面级聊天可复用 | `frontend/public/embed.js`、`frontend/src/features/open-platform/EmbedChat.tsx`、`app/App.tsx` | 高 |
| 会话、消息与执行关联 | 已存在；会话与 Run 双向关联，支持取消与中断恢复 | `business_capabilities/conversation/`、`runtime_conversations`、`runtime_runs`、`runtime_routes.py` | 高 |
| 身份与 RBAC | 已存在；固定 3 角色 + 36 个权限点，依赖注入鉴权 | `platform_services/identity/access.py`、`permissions.py`、`access_control/service.py` | 高 |
| 租户 / 数据范围 | 部分存在；按部署单租户，实际隔离靠 `business_id/workspace_id` 手工 SQL 谓词，无 RLS、无组织/团队层级 | `platform_services/tenant_isolation/service.py`、`context.py` | 中 |
| Policy Engine | 部分存在；`ExecutionPolicy` 为硬编码 role→action 矩阵 + `PolicyProvider` 扩展点，无策略 DSL / ABAC / 数据范围决策 | `core_platform/policy_harness/service.py`、`contracts.py` | 中 |
| Tool Catalog / Gateway | 部分存在；目录、JSON Schema、风险等级、确认/幂等、调用账本齐全，但存在绕过策略与审计的 legacy 路径 | `tool_gateway/service.py`、`registry.py`、`harness.py`、`ledger.py`、`applications/platform_runtime/runtime_composition.py` | 中高 |
| Skill Center | 部分存在；有定义、版本、发布、测试，但运行时**不加载**全局 Skill 库 | `business_capabilities/skill_library/models.py`、`service.py`、`routes.py`；对比 `service_application_skills` | 低 |
| Memory / Summary | 已存在；摘要生成、注入、租户隔离完整 | `business_capabilities/memory/`、`runtime_conversations.summary`、`react_provider.py` | 高 |
| 审批 | 部分存在；审批域状态机完整，但与工具执行**无绑定**、无挂起/恢复门控 | `business_capabilities/approval/domain.py`、`service.py`、`tools.py` | 低 |
| Model Gateway | 已存在；Connection / Model / Profile 三层，`profile_id + version` 不可变快照 | `platform_services/model_gateway/contracts.py`、`catalog`、`gateway_profile_versions` | 高 |
| 执行平台 | 已存在；React 原生 + Codex（默认关闭），Run/Worker/Lease/事件/用量齐全；无 Claude Code 引擎 | `core_platform/agent_execution/`、`agent_runtime/`、`runtime_composition.py` | 高 |
| 可观测栈 | 不存在标准栈；仅基于 PostgreSQL 的聚合查询 + 通知中心 | `platform_services/observability/service.py`、`monitoring/`；全仓无 Prometheus/OTel | 低（需独立工程） |
| 业务应用范围 | 仅客服有完整业务 API；ITSM 为骨架；无财务、运营应用 | `applications/customer_service/`、`applications/itsm/application.py` | 低（范围需收窄） |
| 审计 / 账本 | 已存在但分两套：管理审计 `audit_records` 与执行账本 `tool_calls` / `gateway_calls` | `persistence/store.py`、`tool_gateway/ledger.py`、迁移 `0002/0039/0050` | 中 |

---

## 5. 评审发现

严重度定义：**阻断** = 不解决则无法按原文路线进入对应阶段（B-01/B-03 针对 Phase 2/P1，不针对第 7 节的只读首期）；**高** = 会造成返工、重复建设或安全缺口；**中** = 影响可维护性或可验证性；**文档** = 规范与流程问题。

### 5.1 阻断项

#### B-01 Skill 运行时未接入

- **结论**：文档将 Skill Center 列为可复用能力，但当前全局 Skill 库只在管理台与 seed 中使用，Agent / Application 运行时没有加载链路；服务应用的 `service_application_skills` 与全局库是两套模型。
- **证据**：`business_capabilities/skill_library/models.py`、`routes.py`、`applications/seed_sample_skills.py`；运行时加载见 `applications/platform_runtime/runtime_factory.py`，仅消费 Agent 快照。
- **影响**：Phase 2 的“Skill 绑定和版本管理”“按 Skill 路由”无法成立；若照文档实施，会先建 UI 再发现没有执行侧消费方。该缺口阻断原文 Phase 2，不阻断采用 Agent 配置替代的第 7 节只读首期。
- **建议**：二选一并写入文档——(a) 首期用 Agent 配置替代 Skill 概念；(b) 先补“发布 → 运行时解析 → 注入 instructions/tools”链路，再开放 Profile 绑定。

#### B-02 数据范围与组织模型缺失，Policy 能力不足

- **结论**：文档的七因子授权依赖“Policy 决定资源与数据范围”，但现有 `ExecutionPolicy` 只有固定角色矩阵；系统没有团队/组织层级模型，也没有通用 ABAC。数据隔离靠每处 SQL 手工拼接 `business_id/workspace_id`。
- **证据**：`core_platform/policy_harness/service.py`、`contracts.py`；`platform_services/tenant_isolation/service.py`、`context.py`；`access_control/service.py`（成员目录，无团队树）；迁移中无 `ROW LEVEL SECURITY`。
- **影响**：“主管看团队工单”“按数据范围过滤”缺少数据基础与决策机制，客服主管类 Profile 无法落地。
- **建议**：明确分两层——Policy 只做粗粒度 allow/deny 与范围提示；范围过滤由 capability handler 使用 `scope_predicate` 强制执行。需要团队范围时先建组织模型，否则首期只支持“本人 / 当前 business / 当前 workspace”。

#### B-03 审批与工具执行未绑定

- **结论**：审批域（draft/pending/approved/rejected/cancelled、乐观锁、幂等、审计）已实现，但 `approval_requests` 没有 `run_id` / `tool_call_id` 外键，也没有“挂起工具执行等待审批后恢复”的机制；客服侧 `pending_actions` 是另一套业务确认流程。
- **证据**：`business_capabilities/approval/domain.py`、`service.py`、`tools.py`；`customer_service/confirmation.py`。
- **影响**：文档把“高风险操作二次确认”放在 P1（权限专项 Phase 3），实际是一个跨执行平台的挂起/恢复/幂等工程，工作量应按 P2/Phase 4 对待；它不阻断只读首期。
- **建议**：首期只做只读；写操作与审批门控整体延后，并在文档中改写优先级与依赖。

#### B-04 Tool 执行存在绕过策略与审计的 legacy 路径

- **结论**：常规 Agent 路径经 `PlatformTools → policy.evaluate_tool → ToolExecutionHarness → ledger`，但 `runtime_composition.py` 仍构建直接调用 `ToolGateway` 的兼容路径，只做 schema / egress / 并发校验，不经过策略、确认与审计。
- **证据**：`applications/platform_runtime/runtime_composition.py`、`runtime_factory.py`、`core_platform/tool_gateway/service.py`。
- **影响**：文档验收项“所有 Tool 调用必须经过统一 Gateway 并实时授权”当前不成立；助手若复用兼容路径会绕过全部治理。
- **建议**：将其作为助手项目之外的独立 P0 安全修复，先关闭或显式禁用该路径，再增加一条契约测试，断言任意执行路径都经过策略决策与账本写入。该问题对现有执行链路同样成立，不应等到助手实施时才处理。

#### B-05 Profile、角色与业务范围不匹配

- **结论**：文档定义 6 个岗位 Profile，且明确 Profile 不是 IAM Role、映射规则待权限专项定义。但 IAM 只有 admin / operator / viewer 三个固定角色；仓库只有客服业务，ITSM 为骨架，财务与运营应用不存在，客服主管也缺少组织/团队模型。真正的问题是业务能力与数据模型缺位，而不是映射概念本身。
- **证据**：`platform_services/identity/permissions.py`；`applications/` 目录；`applications/itsm/application.py`（仅 health/modules）。
- **影响**：Phase 2“客服、财务、运营只读 Skill”中后两者没有业务 API 可接，客服主管也缺少团队数据模型。首期可落地的 Profile 只能收敛为客服员工 / 平台运维 / 平台管理员。
- **建议**：首期只保留“客服员工 / 平台运维 / 平台管理员”三个 Profile，并明确它们与现有角色、business/workspace 的映射；财务、运营移出首期路线图。

### 5.2 高风险项

| ID | 发现 | 证据 | 建议 |
|---|---|---|---|
| H-01 | 文档列出 12 个逻辑实体，其中 7 张配置表（`assistant`、`assistant_profile`、`*_binding` 等）会与 `agent_config`（含发布版本与工具的 `tool_snapshot`）、`skill_library`、`tool_workspace` 形成第四套配置体系；另有 5 张会话/审计表需评估与 `runtime_conversations`/`runtime_runs` 的关系 | `business_capabilities/agent_config/service.py`、`tool_gateway/workspace.py`、迁移 `0076` | Profile 建模为“Agent 配置发布版本 + UI 元数据”的薄封装；工具绑定复用快照，避免平行绑定表 |
| H-02 | `assistant_session + assistant_message` 与现有 `runtime_conversations / conversation_messages` 双轨，消息与 run 关联会分裂；`runtime_one_active_conversation` 已限制同一 conversation 只能有一个 queued/running run，多标签页/全屏工作区必须明确是排队、拒绝还是分叉 | `business_capabilities/conversation/`、迁移 `0001/0002`、唯一活动 run 索引 | `assistant_session` 仅作为引用 `conversation_id` 的薄容器；补充排队、拒绝、分叉与取消竞态规则 |
| H-03 | 结构化回答缺少可执行契约；“不让 LLM 编造数字”无法仅靠提示词保证，ReAct 输出是文本流 | `agent_runtime/engine.py`、`agent_execution/instructions/react_provider.py` | 定义答案信封，数字块直接复制工具结果，前端渲染；LLM 只选择与解释，不得重写数值 |
| H-04 | 缺少统一 Prompt Injection 信任边界；工具输出、页面上下文、Memory、导入的 `SKILL.md` 均可能携带指令 | 页面上下文设计见总体文档 4.2；`skill_library/importing.py` | 将上述内容统一定义为不可信数据；写工具与读工具隔离；增加注入红队用例 |
| H-05 | 观测专项属于独立工程建设而非现有能力增强（无 Prometheus/OTel/独立存储）；现有观测查询与业务共用同一 PostgreSQL，故障域未隔离。文档已把它列为独立专项并安排 Phase 0 盘点，这是范围与工期风险 | `platform_services/observability/service.py`、`monitoring/`；全仓无 Prometheus/OTel | 观测独立为平台工程；助手首期只用现有 DB 聚合查询，并明确“非独立故障域”的限制 |
| H-06 | 数据范围依赖手工 SQL 谓词、无 RLS；验收项“服务端强制过滤”无法用现有机制证明 | `tenant_isolation/service.py`、`scope_predicate` 调用点 | 与 B-02 合并为“数据范围治理”工作流：列全 `scope_predicate` 调用点，增加契约测试（每个工具查询必须携带 scope 谓词），补跨 business/workspace 隔离测试 |
| H-07 | 缺少上下文与成本预算；仅观测查询限制行数，其他工具结果无统一截断/摘要/脱敏 | `tool_gateway/service.py`、`runtime_usage_ledger` | 统一工具结果大小上限、字段白名单与摘要策略；复用执行预算与网关额度 |
| H-08 | “登录预加载有效能力”缺少能力发现接口与缓存失效实现；现有认证为本地 session/SSO，未发现 capability 端点 | `identity/access.py`、`permissions.py` | 首期提供 `GET /assistant/capabilities`，按需解析 + 短 TTL 缓存，不绑定登录主流程 |

### 5.3 中风险项

| ID | 发现 | 建议 |
|---|---|---|
| M-01 | 七因子公式把“Skill 依赖声明”作为授权必要条件，会把 Skill 发布变成权限变更，并造成合法请求被误拒 | Skill 依赖只作为候选/推荐，不参与最终授权；授权保留 IAM + Profile 白名单 + Policy |
| M-02 | 多入口（面板、全屏、多标签）并发提问、取消与重试语义未定义 | 明确同一 Assistant Session 的并发策略与执行隔离 |
| M-03 | 缺威胁模型与输出渲染安全：Markdown、外链图片、日志中的敏感字段均可能外泄 | 渲染白名单、外链代理/禁用、工具输出脱敏与最小化 |
| M-04 | 三套记录未映射：`audit_records`（管理审计）、`tool_calls`（工具账本）、`gateway_calls`（模型账本） | 在权限专项中明确每类事件写入哪一套，并定义统一查询视图 |
| M-05 | 验收标准全部为“具备/支持”，无阈值、无测试方法、无错误分类映射 | 每项验收补测试方法与基线数值；错误映射到现有执行错误分类 |
| M-06 | 文档的 tenant 切换假设与“单部署单租户、business/workspace 隔离”的现实不一致 | 统一术语：tenant = 部署；用户切换的是 business/workspace |
| M-07 | 术语与代码脱节：Policy Engine、Skill Center、Tool Catalog、Assistant Session、`customer_memory`、`summary_message` | 增加术语映射表（见附录 A），实施文档只使用映射后的实体名 |
| M-08 | 新增“AI 助手”管理 Tab 与现有 Agent / Tool / Skill 管理页重叠 | 优先在既有页面增加助手配置，而非新建平行后台 |

### 5.4 文档与流程问题

| ID | 问题 | 说明与建议 |
|---|---|---|
| D-01 | 缺少英文版本 | `AGENTS.md` 要求 `docs/` 下文档以英文为必需语言；同目录既有文档均为 `xxx.md` + `xxx.en.md`。三份新文档为纯中文，需补英文版 |
| D-02 | 未纳入索引且未入库 | 目录当前为 `?? docs/architecture/ai-assistant/` 未跟踪状态；`docs/architecture/overview.md` 的规划索引未收录 |
| D-03 | 无可实施契约 | 无 OpenAPI / Pydantic / DDL / 工具清单；建议把关键“建议示例”升级为版本化契约，其余删除以免误导 |
| D-04 | 未走需求生命周期 | 按 `groundedcoreai-requirement-lifecycle`，阶段实施前应有业务目标/需求/技术设计/测试方案/验收方案五件套；架构文档不能替代 |
| D-05 | 缺责任人与变更机制 | 无 owner、评审记录、版本日期；文档间冲突只写了“应提出架构决策变更”，未定义 ADR 流程 |
| D-06 | 缺交付与回退方案 | 无灰度、功能开关、配置回滚、数据迁移与既有 Agent 配置兼容说明 |

---

## 6. 决策门（进入实施前必须明确）

| 决策 | 问题 | 建议 |
|---|---|---|
| D1 首期范围 | 是否接受首期只做“客服 + 平台观测”的只读闭环 | 接受；财务、运营、ITSM 移出首期 |
| D2 会话模型 | 新建 Assistant Session/Message，还是复用 conversation/run | 复用；`assistant_session` 只做引用 `conversation_id` 的薄容器 |
| D3 配置模型 | 新建七张 assistant 表，还是复用 Agent 配置与工具快照 | 复用优先；Profile = 发布版本 + UI 元数据 |
| D4 权限语义 | 是否新建 ABAC Policy Engine | 不新建通用 ABAC；`ExecutionPolicy + PolicyProvider` 做能力/动作决策，Handler 用 `scope_predicate` 执行数据范围过滤 |

> **D4 后续决策说明（2026-12-04）：** D4 仍然禁止建设通用 ABAC Policy Engine、策略 DSL 或第二套 IAM。统一授权架构 ADR-021 已批准增加一个薄型、精确资源级 L2 Resource Grant 层；这不是通用 ABAC，也不替代现有 ExecutionPolicy。后续实施必须遵循 [Authorization Architecture](../authorization/authorization-architecture.md) 的 L0–L3 模型、最小 `resource_grants` 契约及 Phase 0/Phase 1 门禁。
| D5 观测定位 | 观测是否作为助手 Phase 3 前置 | 独立平台工程；助手首期只消费现有 DB 聚合查询 |
| D6 Skill 策略 | 首期是否引入 Skill 运行时 | 首期用 Agent 配置替代；Skill 运行时单独立项 |

---

## 7. 修订后的首期建议（垂直闭环）

### 7.1 范围

**纳入**

- 控制台内助手面板 + 全屏工作区的单一入口。
- 1 个逻辑助手，3 个 Profile（客服员工 / 平台运维 / 平台管理员）。
- 3–5 个只读工具：工单查询、客户查询、平台运行摘要（复用现有观测聚合）。
- 仅启用 ReAct Engine；Codex 保持关闭，Claude Code 不纳入首期。
- 复用 `runtime_conversations`、`runtime_runs`、SSE 事件流与 Memory/Summary。
- 服务端能力发现接口 + 证据卡片渲染。
- 基础审计：调用写入 `tool_calls`，管理动作写入 `audit_records`。

**不纳入**

- 独立 Metrics/Logs/Traces 栈与观测查询 API。
- 审批门控与任何写操作。
- Skill 运行时加载。
- 财务、运营、ITSM 业务接入。
- 完整助手管理后台（先以 seed/配置文件提供 Profile）。

### 7.2 必须定义的两个契约

1. `GET /api/v1/assistant/capabilities`

返回当前用户的 Profile、可用工具、快捷入口与限制。服务端授权驱动，前端不推断；短 TTL 缓存，权限变更可失效。

2. 答案信封（Answer Envelope）

```json
{
  "answer_id": "ans_001",
  "blocks": [
    {
      "type": "metric",
      "data": { "metric": "worker.failure_rate", "value": 3.5, "unit": "%" },
      "evidence": {
        "source": "runtime_events",
        "time_range": "last_1_hour",
        "scope": "business_scope",
        "status": "available",
        "collected_at": "2026-11-29T21:00:00+08:00"
      }
    },
    {
      "type": "text",
      "data": { "text": "失败率较上一小时上升，可能原因……" },
      "evidence": { "status": "inference" }
    }
  ]
}
```

约束：`type=metric/table` 的 `data` 必须直接来自工具结果，服务端校验并原样下发；LLM 只能生成 `text` 块并引用块 ID，不得改写数值。

### 7.3 安全门槛（上线前置）

- 工具输出、页面上下文、Memory、Skill 文本统一视为不可信数据，不得覆盖系统策略。
- 工具结果统一脱敏、字段白名单、大小截断。
- Markdown/链接/图片渲染白名单，禁止任意外链。
- 策略决策表测试、跨 business/workspace 隔离测试、Prompt Injection 红队用例纳入 CI。
- Assistant 故障不得阻断登录与工作台；提供独立功能开关与一键停用。

### 7.4 可测验收指标

不以文档虚构固定数值；先测基线，再定阈值。首期至少覆盖：

- 权限拒绝正确率：策略测试矩阵 100% 符合预期。
- 数据隔离：跨 business/workspace 查询越权用例 0 通过。
- 数值一致性：`metric/table` 块与工具原始结果逐字段一致，模型改写次数为 0。
- 可观测性：会话、Execution、Run、Tool 调用可按 trace/execution ID 关联查询。
- 降级：工具超时、数据源不可用、部分失败均返回明确状态，不伪造结果。

---

## 8. 整改优先级

| 优先级 | 动作 | 对应发现 | 退出标准 |
|---|---|---|---|
| P0 | 补一张“现有能力盘点表”（已存在/部分存在/不存在/需改造 + 代码路径）并补齐术语映射 | M-07、D-03 | 盘点表与映射表经代码 owner 确认 |
| P0 | 解决 B-01～B-05 的范围与依赖决策 | B-01～B-05 | 第 6 节决策门全部有结论 |
| P0（项目外先行） | 关闭或禁用 legacy 工具路径 | B-04 | 契约测试证明所有路径经策略与账本；该修复独立于助手项目 |
| P0 | 定义能力发现接口与答案信封 | H-03、H-08 | 契约评审通过 |
| P1 | 交付首期只读垂直闭环 | 第 7 节 | 7.4 指标达标 |
| P1 | 补英文版本、索引与需求五件套 | D-01、D-02、D-04 | 文档合并入库 |
| P2 | 观测平台独立立项 | H-05 | 独立路线图与预算 |
| P2 | Skill 运行时、审批门控、写操作 | B-01、B-03 | 各自独立设计与验收 |

---

## 9. 待确认问题

1. 助手是否只面向控制台内部用户，还是也要覆盖 Hosted / 开放平台的外部会话？两者数据边界不同。
2. “单部署单租户”是否为长期架构？若是，文档中的租户切换与跨租户治理需要改写。
3. 首期业务范围是否确认为客服 + 平台观测？财务、运营是否已有产品计划？
4. Skill 运行时是首期前置投入，还是接受用 Agent 配置替代？
5. 审批门控是否在首期范围内？若否，文档需同步下调优先级。
6. 观测平台的 owner、预算与部署形态由谁决策？

---

## 10. 评审结论

**有条件可行。** 文档的架构方向、边界划分与安全原则值得保留；现有平台底座足以支撑一个高质量的只读垂直闭环。但在以下条件满足前，不建议直接进入实施（尤其不要按原文推进 Phase 2/P1）：

1. B-01～B-05 全部有明确处置方案；其中 B-01/B-03 的处置范围限定为原文 Phase 2/P1，B-04 作为独立 P0 安全修复先行完成。
2. 第 6 节 6 个决策门完成决策并回写文档。
3. 补齐英文版本、索引、术语映射与可测验收标准。
4. 首期范围收敛为客服 + 现有 DB 聚合观测的只读闭环，独立观测栈另行立项。
5. 观测、Skill 运行时、审批门控分别独立立项，不阻塞首期。

---

## 附录 A：术语映射

| 文档术语 | 代码实体 | 位置 |
|---|---|---|
| Policy Engine | `ExecutionPolicy` + `PolicyProvider` | `core_platform/policy_harness/`、`extension_contracts/policy.py` |
| Tool Catalog | `ToolRegistry` / `registered_tools` / `tool_versions` | `core_platform/tool_gateway/registry.py` |
| Tool Gateway | `ToolGateway`（HTTP 执行）+ `PlatformTools`（编排） | `tool_gateway/service.py`、`applications/platform_runtime/runtime_factory.py` |
| Skill Center | `skill_library`（管理面） | `business_capabilities/skill_library/` |
| Assistant Session | 建议映射到 `runtime_conversations` + 薄容器 | `business_capabilities/conversation/` |
| Agent Execution / Run | `runtime_runs` + `agent_execution` | `core_platform/agent_execution/`、`agent_runtime/` |
| Memory / Summary | `memory_customers` / `memory_items` / `runtime_conversations.summary` | `business_capabilities/memory/` |
| Audit | `audit_records`（管理）+ `tool_calls` / `gateway_calls`（执行账本） | `persistence/store.py`、`tool_gateway/ledger.py` |
| Tenant | 部署级 `settings.tenant_id`；实际隔离为 business/workspace | `platform_services/tenant_isolation/` |

## 附录 B：主要证据索引

- `backend/src/agent_platform/core_platform/policy_harness/service.py`
- `backend/src/agent_platform/core_platform/tool_gateway/service.py`
- `backend/src/agent_platform/core_platform/tool_gateway/registry.py`
- `backend/src/agent_platform/core_platform/platform_services/identity/permissions.py`
- `backend/src/agent_platform/core_platform/platform_services/tenant_isolation/service.py`
- `backend/src/agent_platform/core_platform/platform_services/observability/service.py`
- `backend/src/agent_platform/business_capabilities/skill_library/models.py`
- `backend/src/agent_platform/business_capabilities/approval/domain.py`
- `backend/src/agent_platform/applications/platform_runtime/runtime_composition.py`
- `backend/src/agent_platform/applications/platform_runtime/runtime_factory.py`
- `backend/src/agent_platform/applications/itsm/application.py`
- `frontend/public/embed.js`
- `frontend/src/features/open-platform/EmbedChat.tsx`
- `compose.yaml`、`deploy/*/compose.yaml`
