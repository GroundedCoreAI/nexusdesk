# NexusDesk 授权体系总体功能 Review 文档

> **Review 对象**：NexusDesk 授权架构与分阶段需求实施情况  
> **代码基线**：`codex/authorization-review` 分支 `c512fc6`（基于 `4003ac3`；Alembic 迁移头已在测试报告中核验推进至 `0097_conversation_channel`）  
> **文档基线**：[authorization-architecture.md](../../architecture/authorization/authorization-architecture.md)、[README.md](./README.md)（含 [phase-2b-knowledge-runtime/](./phase-2b-knowledge-runtime/01-business-goals.md) 及 [06-test-report.md](./phase-2b-knowledge-runtime/06-test-report.md)）  
> **文档目的**：供开发团队对照架构与需求基线，全面复核已合入功能的完整性、联动边界与配置门控，并明确剩余未完成功能的补全清单。

---

## 1. 总体结论

截至 `codex/authorization-review` (`c512fc6`)：

1. **核心授权主链路与治理能力已基本成型**：Phase 0（身份传播与预派发账本）、Phase 1（Tool 资源授权与 Shadow/Enforce 框架）、Phase 2A（Knowledge ACL 与直读/关键词拦截）、Architecture Phase 2b（组织/部门目录投影）、Phase 3（Skill / Metric / App & Tab / Profile 扩展资源）与 Phase 4（Explorer / 批量变更 / 模拟 / Break-glass 治理及前端面板）**均已合入主线**。
2. **Knowledge Phase 2B 已完成 HTTP 向量检索部分（`GAP-2B-01`）**：受保护知识库现已支持基于 `pgvector` 的授权预过滤、Hybrid 融合、Rerank 前后二次权限复核与快照校验。
3. **剩余未完成缺口集中在 Runtime 重放与 Tool 开放**：**Runtime 历史/摘要/恢复重放的内容溯源与撤销剔除（`GAP-2B-02`）**、**`knowledge_search` Tool 接入授权链与脱敏（`GAP-2B-03`）** 及 **可重复合成 Quickstart（`GAP-2B-04`）** 尚未完成（当前由 [knowledge_run_guard.py](../../../backend/src/agent_platform/applications/platform_runtime/knowledge_run_guard.py) 主动熔断拦截）。
4. **所有新授权与治理能力默认处于 `off` 门控状态**：符合“功能验收与生产启用分离”的基线要求，但开发需核查在**多开关组合开启**时的联动约束、端到端集成路径以及真实数据源切换前提。

### 总览矩阵

| 阶段 | 主题 | PR / 提交 | Alembic 迁移 | 代码状态 | 验收状态（文档记录） | 重点关注 |
|---|---|---|---|---|---|---|
| **Phase 0** | 身份绑定与执行强制 | `#207` (`2ada9dd`) | `0083_authorization_bindings` | 已合入 | 已通过（2026-12-05） | 所有 Tool/Runtime 旁路是否彻底闭合 |
| **Phase 1** | 已评审只读 Query Tool 授权 | `#208` (`c2adbd3`) | `0084_authorization_grants` | 已合入 | 已通过（2026-12-05） | 仅开放 `ticket_lookup`，注意 readiness 校验 |
| **Phase 2A** | Knowledge ACL 决策与直读/关键词拦截 | `#211` (`ebf0d12`) | `0085_knowledge_acl` | 已合入 | 已通过（2026-12-06） | 全部内容入口覆盖率、旧库处置与审计脱敏 |
| **架构 2b** | 组织/部门目录投影与受限范围 Knowledge 授权 | `#213` (`17f2355`) | `0086_directory_projection`<br>`0087_knowledge_org_subjects` | 已合入 | 已通过（2026-12-06） | 同步新鲜度、stale revision 拒绝与真实身份源 |
| **Phase 3** | Skill / Metric / App & Tab / Profile | `#216` (`6f95a25`) | `0088_skill_use_grants`<br>`0089_sealed_metric_grants`<br>`0090_application_tab_grants` | 已合入 | 已通过（2026-12-07） | Metric 当前为合成快照，Tab/Profile 默认关闭 |
| **Phase 4** | Governance 治理控制与前端面板 | `#218` (`2f6ca4d`) | `0091_governance_explorer` ~ `0095_governance_review` | 已合入 | 已通过（2026-12-08） | 四项治理开关需独立 scope、前后端联调验证 |
| **Knowledge 2B** | 受保护向量检索、Runtime 重放与 Tool 开放 | `c512fc6`（部分） | 沿用现有结构（待重放评估） | **部分完成** | HTTP 检索已本地验证；Runtime/Tool 待完成 | HTTP pgvector 已落地；Runtime 溯源与 Tool 接入待补全 |

---

## 2. 分阶段功能完整性复核清单

请开发团队按以下维度逐项核查已合入代码，确认不存在“局部实现、旁路遗漏或仅测试桩可用”的情况：

### 2.1 Phase 0 & Phase 1：身份传播与 Query Tool 授权
- **关键文件**：
  - [bindings.py](../../../backend/src/agent_platform/core_platform/authorization/bindings.py)、[ledger.py](../../../backend/src/agent_platform/core_platform/authorization/ledger.py)、[resources.py](../../../backend/src/agent_platform/core_platform/authorization/resources.py)
  - [repository.py](../../../backend/src/agent_platform/core_platform/authorization/repository.py)、[shadow.py](../../../backend/src/agent_platform/core_platform/authorization/shadow.py)
  - [grant_routes.py](../../../backend/src/agent_platform/applications/customer_service/grant_routes.py)、[authorization_allowlist.yaml](../../../backend/src/agent_platform/applications/customer_service/authorization_allowlist.yaml)
- **开发复核要点**：
  1. **全路径无旁路**：确认 HTTP Tool、内置 Tool、Skill 测试/调试路径（`skill_library/testing.py`）、Worker 异步恢复路径均携带真实用户主体与 `RunBinding`，不存在回退到合成 `runtime:<run_id>` 身份的情况。
  2. **Enforce 门控与 Readiness**：确认 `AGENT_AUTHORIZATION_MODE=enforce` 时强校验 `AGENT_AUTHORIZATION_READINESS_ID`，且无 grant 时严格 fail-closed。
  3. **资源键一致性**：[resources.py](../../../backend/src/agent_platform/core_platform/authorization/resources.py) 中 `QUERY_RESOURCES` 与 [authorization_allowlist.yaml](../../../backend/src/agent_platform/applications/customer_service/authorization_allowlist.yaml) 当前仅注册 `tool:customer.ticket.lookup`，需确认新增只读 Tool 时双方配置保持强同步。

### 2.2 Phase 2A & 架构 Phase 2b：Knowledge ACL 与组织目录投影
- **关键文件**：
  - [acl.py](../../../backend/src/agent_platform/business_capabilities/knowledge/acl.py)、[acl_reads.py](../../../backend/src/agent_platform/business_capabilities/knowledge/acl_reads.py)、[acl_repository.py](../../../backend/src/agent_platform/business_capabilities/knowledge/acl_repository.py)
  - [acl_directory.py](../../../backend/src/agent_platform/business_capabilities/knowledge/acl_directory.py)、[directory.py](../../../backend/src/agent_platform/core_platform/platform_services/identity/directory.py)
  - [retrieval.py](../../../backend/src/agent_platform/business_capabilities/knowledge/retrieval.py)、[routes.py](../../../backend/src/agent_platform/business_capabilities/knowledge/routes.py)、[workspace.py](../../../backend/src/agent_platform/business_capabilities/knowledge/workspace.py)
- **开发复核要点**：
  1. **内容入口盘点对齐**：对照 [content-entrypoint-inventory.md](./phase-2-knowledge-acl/content-entrypoint-inventory.md)，确认文档详情、源文件下载、草稿/管理员预览、导出、开放平台（`open_platform/knowledge.py`）、客服应用端路由均经过一致的 `AclReads` 判定，无列表/引用/标题泄露。
  2. **多 KB 链接与 AUTH-06 边界**：确认同一文档链接至多个 KB 时，请求 KB A 的权限不会穿透至 KB B，且文档级显式 `DENY` 优先级高于路径级 `ALLOW`。
  3. **组织目录同步与陈旧拒绝**：确认 `knowledge_directory_scope` 开启时，成员变更/部门迁移/离职会推进 `revision`，且旧 `authorization_revision` 的 Run/请求会被准确拒绝（`AUTHORIZATION_REVISION_CHANGED`）。

### 2.3 Phase 3：Skill / Metric / Application & Tab / Assistant Profile
- **关键文件**：
  - Skill：[query_authorization.py](../../../backend/src/agent_platform/business_capabilities/skill_library/query_authorization.py)、[reviewed_query.py](../../../backend/src/agent_platform/business_capabilities/skill_library/reviewed_query.py)
  - Metric：[governed_metrics.py](../../../backend/src/agent_platform/business_capabilities/customer_service/governed_metrics.py)、[metric_routes.py](../../../backend/src/agent_platform/applications/customer_service/metric_routes.py)
  - App & Tab：[tab_authorization.py](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/tab_authorization.py)、[routes.py](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/routes.py)
  - Profile：[profiles.py](../../../backend/src/agent_platform/business_capabilities/agent_config/profiles.py)、[admission.py](../../../backend/src/agent_platform/core_platform/agent_runtime/admission.py)
- **开发复核要点**：
  1. **Skill 模拟与发布隔离**：确认测试/沙箱路径不会误用已发布 Skill 授权，且 `SKILL/USE` 仅放行已评审的只读查询。
  2. **Metric 数据源边界**：`0089_sealed_metric_grants` 基于合成密封快照表实现；若后续接入真实业务指标库，需按文档要求补齐指标目录、最小分组阈值与防差分披露校验。
  3. **App / Tab 前后端一致性**：后端 [tab_authorization.py](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/tab_authorization.py) 受 `application_tab_enabled` 控制，需核查前端页面路由/Tab 显隐与后端直接 URL/API 拒绝行为是否完全一致。
  4. **Profile 联动约束**：在 [settings.py](../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py#L687-L697) 中，`assistant_profile_mode == "enforce"` 强制依赖 `authorization_mode == "enforce"`，需确认运行时 Profile 仅收窄、不越权放大主体权限。

### 2.4 Phase 4：Governance 治理控制与前端集成
- **关键文件**：
  - 后端：[explorer.py](../../../backend/src/agent_platform/core_platform/authorization/explorer.py)、[bulk_governance.py](../../../backend/src/agent_platform/core_platform/authorization/bulk_governance.py)、[simulation.py](../../../backend/src/agent_platform/core_platform/authorization/simulation.py)、[emergency.py](../../../backend/src/agent_platform/core_platform/authorization/emergency.py)、[governance_routes.py](../../../backend/src/agent_platform/applications/customer_service/governance_routes.py)、[acl_governance.py](../../../backend/src/agent_platform/business_capabilities/knowledge/acl_governance.py)
  - 前端：[GovernancePanel.tsx](../../../frontend/src/features/authorization-governance/GovernancePanel.tsx)、[authorizationGovernance.ts](../../../frontend/src/shared/api/authorizationGovernance.ts)、[App.tsx](../../../frontend/src/app/App.tsx)
- **开发复核要点**：
  1. **前后端联调验证**：`GovernancePanel` 已挂载到前端 `access` 页面，需核查在四项治理开关（Explorer / Bulk / Simulation / Emergency）分别处于 `off`、`shadow`、`enforce` 时，前端交互、权限提示、错误码处理与后端接口契约是否完全对齐。
  2. **应急 Break-glass 闭环**：确认单次使用限制、滚动配额（`0095_governance_review`）、自动过期与独立审计告警在实际数据库下行为正确。
  3. **隐私与载荷边界**：确认 Explorer 与 Simulation 返回及导出的决策记录仅包含元数据与原因码，不泄露受保护知识片段或敏感业务字段。

---

## 3. Knowledge Phase 2B 进展、未完成缺口及业务示例

对照 [phase-2b-knowledge-runtime/](./phase-2b-knowledge-runtime/02-requirements.md) 与当前代码（`c512fc6`）：
- **已完成：`GAP-2B-01`（受保护 HTTP 向量/混合检索）**：[vector_store.py](../../../backend/src/agent_platform/business_capabilities/knowledge/vector_store.py) 与 [retrieval.py](../../../backend/src/agent_platform/business_capabilities/knowledge/retrieval.py) 已实现 `pgvector` 排序前 ACL 预过滤、Rerank 前后二次复检、以及索引快照缺失/非 `pgvector` 后端的 fail-closed 拒绝。

以下 3 项为**仍未完成**的功能缺口，结合具体业务场景说明其问题表现：

> **示例业务背景**：假设公司新建受保护知识库《2026 客户赔付标准库》（已开启 ACL 管控），内含两篇文档：
> - **文档 A**：《普通客诉退换货指引》（客服小张**有权限**读取）
> - **文档 B**：《VIP 客户大额特批赔付红线》（客服小张**无权限**读取）

| 缺口编号 | 模块与位置 | 业务场景示例与具体问题 | 目标要求 |
|---|---|---|---|
| **GAP-2B-02**<br>Runtime 历史溯源与撤销重放 | [knowledge_run_guard.py](../../../backend/src/agent_platform/applications/platform_runtime/knowledge_run_guard.py#L56-L58)、`agent_runtime/{worker,engine,repository}.py` | **业务示例**：上午 10:00 主管临时给小张开通文档 B 权限，小张问 AI“VIP 最多赔多少？”，AI 检索后回答“最高特批 5000 元”并生成对话历史与摘要；10:15 权限被撤销；10:20 小张继续追问“帮我按刚才的标准拟一封回复”或 Worker 断线重连恢复 Run。<br>**当前问题**：由于缺乏内容溯源（provenance）与重放前剔除机制，代码直接在入口处对受保护 KB 的 Run 抛出 `403 PROTECTED_KNOWLEDGE_RUNTIME_UNAVAILABLE`，导致小张根本无法在 AI 助手中使用受保护知识库。 | 为受保护披露及其衍生回答/摘要持久化 KB、文档与发布版本溯源；在下一轮模型请求前、Worker 恢复与重试时重新校验，自动剔除已撤销或无溯源的历史及摘要内容。 |
| **GAP-2B-03**<br>`knowledge_search` Tool 授权接入与脱敏 | [tools.py](../../../backend/src/agent_platform/business_capabilities/knowledge/tools.py#L89-L120)、[resources.py](../../../backend/src/agent_platform/core_platform/authorization/resources.py)、[authorization_allowlist.yaml](../../../backend/src/agent_platform/applications/customer_service/authorization_allowlist.yaml) | **业务示例**：小张对 AI 员工提问“帮我查退换货政策，再查一下工单 `TK-10086`”。查工单会完整走通“主体 → IAM → Policy → Profile → Tool Grant（`tool:customer.ticket.lookup`）→ 预派发账本”链条。<br>**当前问题**：`resources.py` 与白名单尚未收录 `tool:knowledge.search`；`knowledge_search` 仍调用未传入主体 ACL 的旧方法 `retrieval.for_agent()`，且 `trace_sources` 会把检索到的完整正文 `excerpt` 直接写入事件 trace，存在日志/可观测面越权暴露风险。 | 绑定 `tool:knowledge.search` 至 `knowledge.read` 与试点范围；串联 Run 绑定、IAM、Policy、Profile、精确 Tool Grant、预派发账本与独立 Knowledge ACL；审计与 trace 仅保留安全元数据（不含正文片段）。 |
| **GAP-2B-04**<br>可重复合成 Quickstart 与集成测试环境验证 | `deploy/`、seeder | **业务示例**：测试或新开发同事部署环境后，需要一键验证“给客服组授权文档 A、拒绝文档 B → AI 检索只返回 A → 撤销 A 后下一轮对话不再记得 A”。<br>**当前问题**：当前缺少幂等的合成业务数据初始化与验证剧本，无法在集成测试服务器上自动重放正/反/撤销场景。 | 提供幂等可重复运行的合成 Quickstart 数据，并在集成测试服务器部署产物上完成端到端 API/UI 复现验证。 |

### 3.1 对核心 Authorization 是否有影响？

- **对已落地的核心授权安全性“无破坏性影响”（Fail-Closed 兜底有效）**：
  - Phase 0–4 已合入的核心能力（工单查询 `ticket_lookup`、知识库页面 HTTP 直读/关键词/pgvector 搜索、组织部门权限、Skill/Metric/App&Tab/Profile、治理审计与应急审批）均独立完整，不会因上述缺口被绕过。
  - 在 AI Runtime 侧，由于 `KnowledgeRunGuard` 主动熔断拦截且旧版 `for_agent()` 会排除受保护知识库，**当前不会发生越权泄露**。
- **对“受保护知识库在 AI Runtime 中的业务可用性”有直接阻塞**：
  - 只要某个知识库开启了受保护 ACL，用户目前**只能在知识库页面（HTTP 搜索/查看）使用**，无法在 AI 助手/AI 员工的多轮对话与 Tool 调用中使用。
  - **严禁跳过 `GAP-2B-02` 与 `GAP-2B-03` 直接解除 `KnowledgeRunGuard` 拦截**，否则会立刻产生核心安全漏洞（权限撤销后 AI 仍通过历史/摘要泄密，或 `knowledge_search` 绕过单文档 ACL 与 trace 脱敏）。

---

## 4. 跨阶段配置与工程完整性检查

请开发在自查时同步确认以下工程级约束：

1. **环境变量与默认门控一致性**：
   - 检查 [.env.example](../../../backend/.env.example) 与 [settings.py](../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) 中所有开关（`AGENT_AUTHORIZATION_MODE`、`AGENT_ASSISTANT_PROFILE_MODE`、`knowledge_acl_mode`、`knowledge_directory_scope`、`application_tab_enabled`、`AGENT_AUTHORIZATION_*_MODE`）在默认 `off` 状态下不影响现有非保护业务，在局部试点开启时校验器（如 `validate_governance_scope`、`validate_authorization_mode`）行为符合预期。
2. **Alembic 迁移链完整性**：
   - 当前迁移头为 `0095_governance_review`，若后续启动 Knowledge Phase 2B 开发，须先在 [migration-allocation-register.md](./migration-allocation-register.md) 登记新版本号，确保单头（single head）与干净库/有数据库升级回滚测试通过。
3. **未提交文档处理**：
   - 当前本地仓库存在未追踪目录 `docs/requirement/authorization/phase-2b-knowledge-runtime/`，需确认评审定稿后纳入版本控制，避免需求基线与开发分支脱节。

---

## 5. 建议开发执行的行动清单

| 优先级 | 行动项 | 预期产出 |
|---|---|---|
| **P0** | 在集成环境运行全量授权与 Knowledge ACL 测试套件（`test_authorization_*.py`、`test_knowledge_acl*.py`、`test_seed_agent_profile_binding.py`），并完成 Phase 4 前端 `GovernancePanel` 联调检查 | 确认当前 `integration` (`93dc8ea`) 在启用各阶段试点配置下无回归与联调断层 |
| **P0** | 评审并定稿 `phase-2b-knowledge-runtime/` 需求与技术设计，分配 Alembic 迁移号 | 冻结 Knowledge Phase 2B 开发范围与验收门禁 |
| **P1** | 实施 Knowledge Phase 2B 剩余项（`GAP-2B-02` ~ `GAP-2B-03`）：Runtime 历史/摘要溯源与撤销剔除、`tool:knowledge.search` 接入与 trace 脱敏 | 解除 `KnowledgeRunGuard` 的临时全拦截，打通受保护知识库在 Runtime 中的安全可用路径 |
| **P1** | 在带 PostgreSQL 17 + pgvector 的环境执行全量授权回归测试，确认平台路由拆分（`#230`/`#232`/`#233`）后所有授权与治理路由端到端可达 | 验证多层叠加授权（L0–L3 + Profile）无冲突与绕过 |
| **P2** | 补充幂等 Quickstart 合成数据与验证脚本（GAP-2B-04），并梳理生产启用前仍需业务/安全审批的清单（如真实 Metric 数据源策略、真实组织同步源、Milvus 受保护检索） | 形成可复现的集成验证基线与清晰的上线审批清单 |
