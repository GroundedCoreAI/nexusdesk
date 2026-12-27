# Phase 4 — Governance: Code Review Findings

> **类型** — 开发整改清单（代码评审产物）。7 条发现均已于 2026-12-08 关闭；最终验收结论见 [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08) 与本文 §4。
> **创建** — 2026-12-08 (Asia/Shanghai)。基于对阶段 4 工作树的独立测试复现与代码抽查。
> **候选** — 分支 `feat/authorization-phase-4-governance`，未提交工作树；整改后 41 个前后端文件的内容 SHA-256 `68b34c02821bc5b8d98e8fdab14952093601c78bf123e7b3ee67f684cb4e9951`，Alembic 头 `0095_governance_review`。
> **基线事实** — 整改后实测 20 / 111 / 2 三条测试线全部通过，AC-1～AC-4 与 C1～C3 在合成范围内有证据，详见 [06](06-test-report.md) 与本文 §3。

## 1. 结论摘要

| 结论 | 说明 |
|---|---|
| 主流程阻断缺陷 | **0 项**。FR-1/2/3 已接入生产应用与控制台，现有测试可复现通过。 |
| 代码级问题 | 曾发现 **4 项**（RV4-01～04），其中 RV4-01 是FR-4 生产接线缺口；均已整改并关闭。 |
| 文档/工程问题 | 曾发现 **3 项**（RV4-05～07）；已整改或书面记录后关闭。 |
| 处理口径 | RV4-01～07 **全部关闭（2026-12-08）**，关闭证据见 §4；生产激活事项 L1–L4 与阶段验收解耦。 |
| 验收状态 | 阶段验收由 **JackChow 于 2026-12-08 判定完全通过**，见 [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08)。 |

| ID | 严重度 | 类别 | 阻断当前验收 | 生产启用前必须 |
|---|---|---|---|---|
| RV4-01 | P1 | 代码集成 | 否（通道默认 off） | **是** |
| RV4-02 | P2 | 代码语义 | 否 | 建议 |
| RV4-03 | P2 | 代码语义 | 否 | 建议 |
| RV4-04 | P2 | 功能边界 | 否 | 是（若需多工作区） |
| RV4-05 | P3 | 文档一致性 | 否 | 否 |
| RV4-06 | P3 | 测试工程 | 否 | 否 |
| RV4-07 | P3 | 工程规范 | 否 | 否 |

---

## 2. 详细发现

### RV4-01 — 紧急治理服务未在生产应用接线 [P1 / 代码集成]

**位置**
- `backend/src/agent_platform/applications/customer_service/governance_routes.py:376-388`（`_emergency_context`）
- `backend/src/agent_platform/applications/customer_service/application.py`（应用工厂；仅在 `:45` 注册治理路由）
- `backend/tests/test_authorization_phase_4.py:524`（全仓库唯一的 `EmergencyGovernance` 实例化点）

**现状**
`_emergency_context` 读取 `request.app.state.emergency_governance`，若不是 `EmergencyGovernance` 实例即抛出 `EMERGENCY_APPROVAL_REQUIRED` / 404。全仓库检索显示，该属性只在测试中被注入；生产应用工厂从未设置它。

**影响**
即使将 `authorization_emergency_mode` 调整为 `enforce`，`governance_routes.py:397/407/417/428` 四个紧急端点仍全部不可用。A4 的通过依赖测试注入的 verifier 与 mandatory boundaries，并不证明生产路径可用。该项与 [07](07-acceptance-report.md) 的 L1 部分重叠，但性质是代码集成缺口，不只是环境配置。

**需修改**
1. 在应用工厂中增加紧急服务的注册接缝，并明确其启用条件：仅当 `authorization_emergency_mode != "off"` 且已获得批准的 step-up issuer / verifier 与 protected-use boundary 时才注册；否则保持未注册，由现有 404 路径失败关闭。
2. 注册逻辑与真实 verifier、boundary 适配器解耦为可注入依赖，以便在测试中替换；禁止把测试用的注入 verifier 带入默认配置。
3. 增加一条启动期断言/检查：模式为 `enforce` 但服务未注册时， readiness 明确失败或被拒绝，避免"配置显示开启、实际 404"的静默状态。
4. 在 [emergency-runbook.md](emergency-runbook.md) 中记录生产注册步骤与责任人。

**验收标准**
- 新增用例：在未注册服务时，`enforce` 模式下四个端点均 404 且无副作用（现有行为）。
- 新增用例：在注册了注入式服务且 `enforce` 模式下，request/approve/use/review 全链路可执行；A4 的全部拒绝分支仍通过。
- 若决策是继续完全禁用该通道，则需在 [03](03-technical-design.md) 与 [07](07-acceptance-report.md) 中显式记录"FR-4 仅实现、不发布"，并关闭本项。

---

### RV4-02 — 发现配额使用固定日历分钟桶 [P2 / 代码语义]

**位置** `backend/src/agent_platform/core_platform/authorization/governance.py:87-106`（`accept_discovery`）

**现状**
`window = now.replace(second=0, microsecond=0)`，数据库按 `(user, scope, window_start)` 单行计数，`calls < 30`。这是自然分钟固定窗口，不是滑动窗口。

**影响**
跨分钟边界的短窗口内最多可放行约 60 次调用（第 N 分钟末 30 次 + 第 N+1 分钟初 30 次），是策略 [03 §P4-D4](03-technical-design.md#approved-t0-policies-2026-12-08) “每分钟 30 次”的两倍。现有用例只验证了跨连接共享预算，未覆盖边界突发。

**需修改（二选一，需书面决策）**
- **方案 A（严格）**：改为 60 秒滑动窗口。可在库侧维护按 actor/scope 的最近调用时间戳集合并清理过期项，或使用带滑动补偿的令牌桶；需评估并发写放大与清理策略。
- **方案 B（保留）**：维持固定窗口，但在 03 的 P4-D4 中明确写为“固定自然分钟桶”，并补充边界用例说明允许的最大突发。

**验收标准**
- 方案 A：新增用例构造跨分钟边界的 60 次尝试，断言第 31 次起被 `DISCOVERY_RATE_LIMITED` 拒绝。
- 方案 B：测试报告中记录该语义与上限，且 06 的执行摘要同步更新。

---

### RV4-03 — 紧急访问未限制单次使用 [P2 / 代码语义]

**位置** `backend/src/agent_platform/core_platform/authorization/emergency.py:199-238`（`use`）

**现状**
`use` 校验了申请人、意图一致性、撤销、审批人不同、step-up 时效、审批过期与强制边界，然后直接 `_append(..., "used", ...)`。未检查同一 request 是否已有 `used` 事件。

**影响**
一次审批在 15 分钟有效期内可被重复使用，每次都追加事件、告警与决策记录。`review` 只取最早未复核的 `used`，后续使用的复核语义不明确。策略未明示单次性，但“特定意图的恢复访问”通常隐含一次性。

**需修改（需书面决策）**
- 若一次性：在 `use` 中，于审批与时效校验之后、`_append` 之前增加 `if await self._event(conn, identifier, "used"): raise DomainError(...)`，并定义新错误码（如 `EMERGENCY_ALREADY_USED` / 409）。
- 若允许多次：在 03 P4-D5 与 runbook 中写明上限（例如不超过到期前次数不限），并让 `review` 覆盖全部 `used` 事件。

**验收标准**
- 新增用例：同一请求第二次 `use` 被拒绝（一次性方案），或按书面决策产生预期条数的 `used` 与告警。

---

### RV4-04 — 治理接口硬绑定单一试点 scope [P2 / 功能边界]

**位置** `backend/src/agent_platform/applications/customer_service/governance_routes.py:116`

**现状**
`if scope is None or scope != settings.authorization_governance_scope: raise DomainError(unavailable, 404)`。所有治理端点只接受配置中的唯一 scope。

**影响**
这不是配置遗漏而是代码行为：多工作区/多租户治理不可用、未验证。03 §76 将其描述为“精确配置的试点工作区”，因此当前合成验收范围内不构成缺陷；但对于任何放量到多工作区的计划，这是直接阻断。

**需修改**
- 若目标仍是单试点：在 [07](07-acceptance-report.md) 的开放项中新增 L4“多工作区治理能力未实现”，写明解除限制的前置条件。
- 若目标包含多工作区：将等值判断替换为按 actor 的授权范围解析（配合 `require_operator` 的委派检查），并为每个端点补跨域拒绝用例；[05 验收计划](05-acceptance-plan.md) 的 C1 需相应扩展。

**验收标准**
- 发布记录中明确单试点限制，或新增跨工作区用例全部通过。

---

### RV4-05 — 需求评审记录未交叉引用 T0 批准 [P3 / 文档一致性]

**位置**
- `docs/requirement/authorization/phase-4-governance/09-requirements-review.md:108`
- `docs/requirement/authorization/phase-4-governance/03-technical-design.md:54`

**现状**
09 的“Open items carried into development (not waived)”仍列出原子批量语义、操作者角色、保留期、紧急审批规则与阈值等为开放项；03 已于 2026-12-08 通过 P4-D1–D5 批准了这些策略。

**需修改**
在 09 该段后增加一行交叉引用：说明上述策略已于 2026-12-08 在 03 §“Approved T0 policies”获批为开发和合成验收目标，生产激活仍按 07 单独审批；原始签署内容与历史状态不改写。

**验收标准**
文档检索时不再出现“这些决策仍开放”与 03 批准状态并存的歧义。

---

### RV4-06 — 阶段 4 测试文件过大且单元层偏薄 [P3 / 测试工程]

**位置** `backend/tests/test_authorization_phase_4.py`（990 行，13 个用例）

**现状**
UT-01 仅验证分页上限；游标等价性、摘要校验、rule 对比、step-up 新鲜度等关键纯函数行为主要由 IT 用例间接覆盖；CM-01 仅 9 行，其余 CM 证据分散在其它节点。

**需修改**
- 按通道拆分为 `test_authorization_phase4_explorer.py` / `_batch.py` / `_simulation.py` / `_emergency.py` / `_common.py`，保持节点 ID 不变以便 06 的追溯表继续有效。
- 为 `governance.py::accept_discovery`、`bulk_governance.py::batch_digest`、`emergency.py::StepUpProof.matches`、`governance_alerts.py::record` 补充真正的纯函数单测，包括边界值。

**验收标准**
拆分后 13 个节点全部存在；新增纯函数用例通过；06 的 ID→节点映射表同步更新。

---

### RV4-07 — 格式化基线未纳入 CI [P3 / 工程规范]

**位置** `backend/src/agent_platform/core_platform/platform_services/monitoring/service.py`（约 `:700` 的 P0 判断表达式）；`.github/workflows/ci.yml:184-188`

**现状**
CI 只运行 `ruff check .` 与架构门禁，不运行 `ruff format --check`。本轮实测：`monitoring/service.py` 候选版本与基线版本同样不合规（非本次引入）；9 个新增阶段 4 文件全部合规。

**需修改**
- 方案 A：单独修复该既有文件的格式，并对改动文件增加 `ruff format --check` 门禁。
- 方案 B：保持现状，但在 06 的静态检查说明中写明“格式化仅作对比观察，非 CI 门禁；存在 1 个基线既有的不合规文件”。

**验收标准**
CI 配置与 06 的描述一致，不再出现“格式化通过”与实际状态不符的表述。

---

## 3. 整改后复验清单

以下命令已按整改后的文件拆分重写，并已在 41 文件候选 `68b34c02…e9951` 上实测通过。复验时仍需重新计算内容 SHA 并与 06/07 的候选指纹比对。

```sh
# 后端（需已准备迁移到 head 的独立 PostgreSQL 库）
cd backend
TEST_DATABASE_URL=<asyncpg-url> AGENT_DATABASE_URL=<asyncpg-url> uv run --locked alembic upgrade head
TEST_DATABASE_URL=<asyncpg-url> AGENT_DATABASE_URL=<asyncpg-url> uv run --locked pytest -q --tb=short tests/test_authorization_phase4_*.py
TEST_DATABASE_URL=<asyncpg-url> AGENT_DATABASE_URL=<asyncpg-url> uv run --locked pytest -q --tb=short \
  tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py \
  tests/test_authorization_phase_2b_directory.py tests/test_authorization_phase_3_grant_migrations.py \
  tests/test_authorization_phase_3_metric_disclosure.py tests/test_authorization_phase_3_profiles.py \
  tests/test_authorization_phase4_*.py tests/test_knowledge_acl_routes.py
uv run --locked ruff check .
uv run --locked python ../scripts/check_architecture.py

# 前端
cd ../frontend
npm run typecheck && npm run check:i18n && npm run build
npm run dev -- --port 5173        # 另开终端保持运行
npm run test:e2e -- tests/authorization-governance.spec.ts
```

**实测门槛**：20 / 111 / 2 全部通过，迁移头 `0095_governance_review`，无新增 P0/P1。该结果构成 [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08) 的运行依据。

## 4. Owner verdict (2026-12-08)

验收人 **JackChow** 于 2026-12-08（Asia/Shanghai）判定阶段 4 **完全通过**，关闭 41 文件候选 `68b34c02…e9951` 的阶段验收门槛。本结论与 [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08) 一致；生产激活（L1–L4）为独立批准，不由本结论授予。

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 4 Governance（A1–A4、C1–C3） |
| Acceptance owner | **JackChow** |
| Date | 2026-12-08 (Asia/Shanghai) |
| Candidate | `feat/authorization-phase-4-governance` 工作树，41 个前后端文件，SHA-256 `68b34c02821bc5b8d98e8fdab14952093601c78bf123e7b3ee67f684cb4e9951`，迁移头 `0095_governance_review` |
| Runtime basis | 20 + 111 + 2 用例通过；`ruff check`、架构门禁、前端 typecheck / i18n / build 通过；独立复现一致 |
| Finding disposition | RV4-01～07 **全部关闭**，无 P0/P1 阶段验收遗留 |

| ID | 关闭状态 | 关闭证据 |
|---|---|---|
| RV4-01 | 已关闭 | 工厂注入 `EmergencyAdapters` 并在 `enforce` 缺适配器时启动失败；`test_p4_enforce_refuses_startup_without_trusted_adapters`、`test_p4_factory_registered_emergency_http_lifecycle`；生产适配器绑定保留为 L1 |
| RV4-02 | 已关闭 | `reserve_discovery` 滚动 60 秒窗口 + 库侧行锁；`test_p4_discovery_window_releases_exactly_at_sixty_seconds` 与跨分钟突发用例 |
| RV4-03 | 已关闭 | 服务层 `EMERGENCY_ALREADY_USED` + `0095` 数据库触发器；IT-04 并发使用与告警故障回滚用例 |
| RV4-04 | 已关闭 | 单试点保留，07 L4 记录多工作区前置条件；跨域拒绝用例 |
| RV4-05 | 已关闭 | 09 的 T0 update 段落链接 03 的 2026-12-08 批准记录 |
| RV4-06 | 已关闭 | 测试按通道拆分为 5 文件 + 共享 fixture，保留 13 个场景名并新增 7 例 |
| RV4-07 | 已关闭 | 06 §2 明确格式化仅为本地对比、CI 门禁范围不变 |

Acceptance owner signature: JackChow, 2026-12-08.
