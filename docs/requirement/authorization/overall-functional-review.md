# NexusDesk 授权体系总体功能 Review 文档

> **Review 对象**：NexusDesk 授权架构与分阶段需求实施情况  
> **代码基线**：`codex/knowledge-runtime-authorization`（基于 `origin/integration` `a48a4dd` `#236`；Alembic 迁移头：`0098_runtime_worker_probes`）  
> **文档基线**：[authorization-architecture.md](../../architecture/authorization/authorization-architecture.md)、[README.md](./README.md)（含 [phase-2b-knowledge-runtime/](./phase-2b-knowledge-runtime/01-business-goals.md)、[06-test-report.md](./phase-2b-knowledge-runtime/06-test-report.md) 及 [07-acceptance-report.md](./phase-2b-knowledge-runtime/07-acceptance-report.md)）  
> **验收结论**：**授权体系全阶段（Phase 0、Phase 1、Phase 2A、架构 2b、Phase 3、Phase 4 及 Knowledge Phase 2B）均已由 JackChow 验收为完全通过（2026-12-11）**。

---

## 1. 总体结论

截至 2026-12-11（`codex/knowledge-runtime-authorization`）：

1. **全阶段授权功能与治理体系已闭环**：Phase 0、Phase 1、Phase 2A、Architecture Phase 2b、Phase 3、Phase 4 以及 Knowledge Phase 2B（HTTP `pgvector` 授权检索、Runtime 溯源与撤销重放、`tool:knowledge.search` 接入与脱敏、合成 Quickstart）**均已完成实现并通过验收**。
2. **所有新授权与治理能力默认处于 `off` 门控状态**：符合“功能验收与生产启用分离”的基线要求。
3. **后续收尾动作**：将 `codex/knowledge-runtime-authorization` 工作区改动提交合入 `integration`，并在集成测试服务器部署产物上完成 C3 复现验证；生产环境启用需另行审批。

### 总览矩阵

| 阶段 | 主题 | PR / 提交 | Alembic 迁移 | 代码状态 | 验收状态（文档记录） | 重点关注 |
|---|---|---|---|---|---|---|
| **Phase 0** | 身份绑定与执行强制 | `#207` (`2ada9dd`) | `0083_authorization_bindings` | 已合入 | 已通过（2026-12-05） | 所有 Tool/Runtime 旁路是否彻底闭合 |
| **Phase 1** | 已评审只读 Query Tool 授权 | `#208` (`c2adbd3`) | `0084_authorization_grants` | 已合入 | 已通过（2026-12-05） | 仅开放 `ticket_lookup`，注意 readiness 校验 |
| **Phase 2A** | Knowledge ACL 决策与直读/关键词拦截 | `#211` (`ebf0d12`) | `0085_knowledge_acl` | 已合入 | 已通过（2026-12-06） | 全部内容入口覆盖率、旧库处置与审计脱敏 |
| **架构 2b** | 组织/部门目录投影与受限范围 Knowledge 授权 | `#213` (`17f2355`) | `0086_directory_projection`<br>`0087_knowledge_org_subjects` | 已合入 | 已通过（2026-12-06） | 同步新鲜度、stale revision 拒绝与真实身份源 |
| **Phase 3** | Skill / Metric / App & Tab / Profile | `#216` (`6f95a25`) | `0088_skill_use_grants`<br>`0089_sealed_metric_grants`<br>`0090_application_tab_grants` | 已合入 | 已通过（2026-12-07） | Metric 当前为合成快照，Tab/Profile 默认关闭 |
| **Phase 4** | Governance 治理控制与前端面板 | `#218` (`2f6ca4d`) | `0091_governance_explorer` ~ `0095_governance_review` | 已合入 | 已通过（2026-12-08） | 四项治理开关需独立 scope、前后端联调验证 |
| **Knowledge 2B** | 受保护向量检索、Runtime 重放与 Tool 开放 | `a48a4dd` + `codex/knowledge-runtime-authorization` | 沿用现有结构 | **已完成** | **已通过（JackChow，2026-12-11）** | [验收报告](./phase-2b-knowledge-runtime/07-acceptance-report.md)；合入后需在集成测试服补做 C3 部署校验 |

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

## 3. Knowledge Phase 2B 闭环状态与业务场景验收记录

对照 [phase-2b-knowledge-runtime/](./phase-2b-knowledge-runtime/02-requirements.md) 与当前代码（`a48a4dd` + `codex/knowledge-runtime-authorization`），`GAP-2B-01` ~ `GAP-2B-04` **已全部实现并经 JackChow 验收通过（2026-12-11）**，详见 [07-acceptance-report.md](./phase-2b-knowledge-runtime/07-acceptance-report.md)：

| 编号 | 模块与位置 | 业务场景与实现闭环 | 验收状态 |
|---|---|---|---|
| **GAP-2B-01**<br>受保护向量检索 | [vector_store.py](../../../backend/src/agent_platform/business_capabilities/knowledge/vector_store.py)、[retrieval.py](../../../backend/src/agent_platform/business_capabilities/knowledge/retrieval.py) | `pgvector` 排序前 ACL 预过滤、Rerank 前后二次复检、以及索引快照缺失/非 `pgvector` 后端的 fail-closed 拒绝。 | **已通过（A1）** |
| **GAP-2B-02**<br>Runtime 历史溯源与撤销重放 | [knowledge_run_guard.py](../../../backend/src/agent_platform/applications/platform_runtime/knowledge_run_guard.py)、[runtime_authorization.py](../../../backend/src/agent_platform/business_capabilities/knowledge/runtime_authorization.py)、[engine.py](../../../backend/src/agent_platform/core_platform/agent_runtime/engine.py)、[worker.py](../../../backend/src/agent_platform/core_platform/agent_runtime/worker.py) | 为受保护披露持久化 `protected_knowledge_sources` 溯源，跳过非溯源记忆/旧摘要（`_skip_memory=True`），恢复时通过 `prepare_history()` 剔除已撤销历史，并在每次模型调用前通过 `ProtectedKnowledgeModel.ainvoke` 复检 `disclosure()`。 | **已通过（A2, A4）** |
| **GAP-2B-03**<br>`knowledge_search` Tool 授权接入与脱敏 | [tools.py](../../../backend/src/agent_platform/business_capabilities/knowledge/tools.py)、[resources.py](../../../backend/src/agent_platform/core_platform/authorization/resources.py)、[authorization_allowlist.yaml](../../../backend/src/agent_platform/applications/customer_service/authorization_allowlist.yaml)、[runtime_factory.py](../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py) | 注册 `tool:knowledge.search`（`knowledge.read`, `enforce_only=True`），串联精确 Grant、预派发账本与独立 Knowledge ACL；`knowledge.retrieved` 仅记录来源 ID/版本（不含 `excerpt`），`trace_tool_arguments=False` 防止查询参数泄露。 | **已通过（A3）** |
| **GAP-2B-04**<br>可重复合成 Quickstart | [seed_knowledge_runtime_demo.py](../../../backend/src/agent_platform/applications/seed_knowledge_runtime_demo.py)、[quickstart-demo.md](./phase-2b-knowledge-runtime/quickstart-demo.md)、`deploy/quickstart/` | 提供幂等合成 Quickstart 数据与正/反/撤销验证剧本，已在 ASGI 与隔离 HTTPS Compose 环境下通过端到端验证。 | **已通过（A5；C3 待合入后集成服复现）** |

### 3.1 安全边界说明

- 受保护 Runtime 仅对认证用户的直接原生 `react` / `native` / `v1` 对话开放；`orchestrator`、`execution_phase3`、Service Application、Query Skill 及带 `customer_id` 的会话继续保持 fail-closed 拒绝，生产启用仍需独立审批。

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
