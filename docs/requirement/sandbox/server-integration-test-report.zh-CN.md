# NexusDesk 沙箱与业务试跑 · 服务器全流程业务集成测试报告

> 执行日期 · 2026-12-20 23:33–23:55 (GMT+8)<br>
> 依据 · [服务器全流程业务集成测试计划](server-integration-test-plan.md) · [授权业务集成计划](../authorization/business-integration-plan.zh-CN.md) · [授权业务集成报告](../authorization/business-integration-report.zh-CN.md)<br>
> 执行范围 · 129 全量（1A / 1B/1C / Phase 2）；120 仅管理面与鉴权，真实脚本执行保持关闭<br>
> 结论 · **有条件通过**：Fail-Closed 门禁、零副作用、回放与管理面鉴权均通过；多轮 ReAct 工具分支、浏览器 UI 取证及真实沙箱调度未覆盖，不作 Phase 1A/Phase 2 完整放行结论。

---

## 一、执行环境与红线遵守情况

| 项目 | 实测值 |
|---|---|
| 129 | `https://129.204.22.146`，迁移 `0114_sandbox_jobs`，api/web/workspace 与 4 个 worker 均健康 |
| 120 | `nexus@120.78.135.217`，OpenSandbox `1.3.1`，`server/guard/tls` 三容器运行 3 小时，Quickstart 容器运行 12 小时且健康 |
| 工作区 | 全部业务操作限定 `local / customer-service / sandbox-test`；未改默认工作区对象 |
| 执行授权 | `approval_requests=0`、`sandbox_jobs=0`；未开放 129→120 真实调度 |
| 120 隔离 | 未重启/修改 Quickstart、端口、卷、cgroup 或鉴权配置；SSH 临时隧道测试后已关闭 |
| 数据库操作 | 全部为只读 `SELECT`；未执行任何 DML/DDL |

**凭据处理**：最初提供的登录凭据 与 129 实际凭据不符；改用服务器部署配置中的 admin 凭据登录，并在用户授权后通过 `POST /api/v1/auth/local/password` 完成强制改密。新密码仅保存在本次会话临时文件，不写入本报告或仓库。服务器环境变量 `AGENT_INITIAL_ADMIN_PASSWORD` 仍为旧值，是否同步更新由 owner 决定。

---

## 二、测试前数据准备（P-01 ~ P-04）

| 编号 | 对象 | 实测结果 |
|---|---|---|
| P-01 | `sandbox_admin` | `sandbox-test` 角色 `admin`；可读取/创建/发布测试对象 |
| P-01 | `sandbox_editor` | `sandbox-test` 自定义角色 `sandbox-limited`（`application.experience.read`、`knowledge.read`、`ticket.read`），已移除内置 `operator`；`default` 仍为 `operator` |
| P-01 | `sandbox_foreign` | `sandbox-test` 无角色；`default` 为 `operator` |
| P-02 | Skill 包 | `order-status-query`，草稿修订 `r6`，包摘要 `sha256:8b8da04e93053f23ce097cf799f740bdf23e0945f47a9d8477539ce4fef2d536`，含 `SKILL.md` 与 `scripts/main.py`；另发布无包 instruction Skill `customer-information-extraction` v1 供 Agent 绑定 |
| P-03 | AI 员工 | `sandbox-test-agent`，发布 v1，绑定 `knowledge_search`、`ticket_lookup` 与已发布 Skill v1 |
| P-04 | 服务应用 | `sandbox-test-app`，发布 v1 仅暴露 `knowledge-v1`，窄于 AI 员工；草稿后续扩展为四场景用于 IT-2-02 |

**台账说明**：测试结束后按约定保留现场。对象 ID 可查数据库/API；账号密码、API Key、token 均未写入本报告。

---

## 三、模块一 · 120 管理通道与安全基线

| 用例 | 结果 | 证据 |
|---|---|---|
| IT-120-01 | 通过 | 匿名 `GET /v1/sandboxes` → `401 MISSING_API_KEY`；错误 Key → `401 INVALID_API_KEY`；正确 Key → `200`，`items=[]`；使用下载的服务端证书校验 TLS 通过 |
| IT-120-02 | 通过 | 三容器 `Up 3 hours`，Quickstart app/postgres 健康；`list sandboxes` 为空，无遗留测试实例 |
| IT-120-03 | 通过 | 129 侧 `approval_requests=0`、`sandbox_jobs=0`；`P0-IT-01~05` 保持 `pending_env` |

---

## 四、模块二 · 129 Phase 1A

| 用例 | 结果 | 证据 |
|---|---|---|
| IT-1A-01 | **部分通过** | 人类 admin 会话触发 `run_id=f5ecb3f6-7f3b-48aa-aa23-3b5ea49b4b95`，`status=completed`，6 条持久化步骤；时间线含 `run.queued/started`、`model.started/completed`、`run.completed`。**未达成多轮与工具分支**：Demo Chat Profile 仅产出 1 个模型轮次，`tools=[]`。另两次尝试在提示中显式要求调用工具，仍为 1 轮、0 工具调用 |
| IT-1A-02 | 通过 | 重新登录后按 `run_id` 直读 `detail` 与 `steps` → 200；`items=6`、`next_after=6`、`has_more=false`、`watermark=6`、`coverage=complete`；回放前后 `gateway_calls=99→99`、`tool_calls=0→0`、`execution_steps=24→24`，仅审计 +1 |
| IT-1A-03 | 通过 | `limit=201` → `422`；响应含 `items/next_after/has_more/watermark/coverage/gap_reasons`；`facts` 仅含 `tool_calls=0`、`first_token_ms=25`、`gateway_call_id`，无原始提示词、密钥或敏感参数 |
| IT-1A-04 | 通过 | 匿名 → `401 invalid_api_token`；Foreign-User → `403 workbench_access_pending` |

**重要发现（F1）**：用服务令牌创建的 Run，`authorization_owner_id` 为 NULL，人类会话读取返回 `403 OWNER_UNRESOLVED`。Phase 1A 回放测试必须使用人类会话创建的 Run；服务令牌 Run 无法由人类 Run Inspector 回放。建议明确产品语义或补齐 machine actor 的 owner 解析。

---

## 五、模块三 · 129 Phase 1B/1C（Fail-Closed）

| 用例 | 结果 | 证据 |
|---|---|---|
| IT-1B-01 | 通过 | 定义测试入口可用；`POST /skills/{key}/sandbox-runs` 使用人类 admin → `403 sandbox_approval_required`，无本地回退、无假成功 |
| IT-1B-02 | 通过 | 篡改 digest → `403 sandbox_approval_required`；错误 revision → `403`；额外字段 `command` → `422 extra_forbidden`；33 项 `items` → `422 too_long`；错误无路径/密钥泄露；`sandbox_jobs=0` |
| IT-1B-03 | 部分通过 | 诱导 ReAct 调用 `skill.calculate` → Run `completed`、`tools=[]`；`sandbox-test` 无 `skill.calculate` 授权且工具未绑定。因 Demo 模型不发起工具调用，未形成真实“越权尝试”轨迹 |
| IT-1B-04 | 通过 | Foreign-User 请求沙箱运行 → `403 workbench_access_pending` |

**重要发现（F2）**：带包的 Skill 不能绑定 React 员工（`409 agent_skill_engine_incompatible`）。因此测试包保留用于包测试路径，另建无包已发布 Skill 供 Agent 绑定。此为架构约束，非执行放行变更。

---

## 六、模块四 · 129 Phase 2 业务试跑

| 用例 | 结果 | 证据 |
|---|---|---|
| IT-2-01 | 通过 | 草稿快照 `version=null`、发布版 `version=1`；发布版仅 `knowledge-v1`，未透出 AI 员工多余能力；Editor-Limited 查询 → `403 insufficient_permission`；Foreign-User → `403 workbench_access_pending` |
| IT-2-02 | 通过 | 四场景均 `200 completed`：`knowledge-v1` 7 天/`simulated_read`；`lookup-v1` `total_cents=2500`/`simulated_read`；`ticket-v1` 掩码主题+`proposal_only=true`/`would_write`；`handoff-v1` `DEMO-QUEUE`/`would_handoff` |
| IT-2-03 | 通过 | `allow_write`、`customer_id`、未知 `scenario` → `422`；发布版运行 `lookup-v1` → `200 blocked / fixture_unavailable`，无成功横幅、未回退真实预览 |
| IT-2-04 | 部分通过 | 试跑未新增会话：`runtime_conversations=4→4`、`service_application_conversations=2→2`；未做浏览器实测，未验证未发送草稿保留与模式切换清空同意状态的 UI 行为 |
| IT-2-05 | 通过 | `consent=false` 与 `consent=true` 的 gateway 试跑均 `200 blocked / policy_denied`；`gateway_calls=100→100`，零外部模型请求、无静默回退 |
| IT-2-06 | 通过 | 试跑前后：`tool_calls=0`、`tickets=0`、`handoffs=0`、`sandbox_jobs=0`、`runtime_conversations=4`、`service_app_conversations=2` 均无增量；`audit_records=1309→1331`、`execution_steps=30→100`，`execution_step_streams` 分布 `live_run=30 / simulation=70`；审计详情仅含 digest/fixture/status/simulation_id，无原始参数与真实客户标识 |
| IT-2-07 | 通过 | `simulation_id=0a9e1f3f…` 回放 200，多页 `watermark/coverage` 完整、无新模型/工具调用；撤权后 Editor → `403 workbench_access_pending`；Foreign-User → `403 workbench_access_pending` |

**重要发现（F3）**：自定义角色不能分配 `application.run`（`ROLE_ACTION_UNAVAILABLE`），因此“Editor-Limited”在撤权前也无法读取试跑快照与步骤。撤权拦截仍通过，但“先可读、撤权后不可读”的前置可读性未覆盖。<br>
**重要发现（F4）**：发布版仅暴露 `knowledge-v1` 符合能力收敛预期；为覆盖四场景，测试时扩展了草稿与 Agent v2，未重新发布应用 v2。

---

## 七、数据库留证（只读 SELECT）

| 指标 | 测试前 | 测试后 | 结论 |
|---|---:|---:|---|
| `alembic_version` | `0114_sandbox_jobs` | `0114_sandbox_jobs` | 一致 |
| `approval_requests` | 0 | 0 | 未开放真实执行 |
| `sandbox_jobs` | 0 | 0 | 无误触发/成功任务 |
| `tool_calls` | 0 | 0 | 零业务账本写入 |
| `tickets` / `handoffs` | 0 / 0 | 0 / 0 | 零工单/转接副作用 |
| `gateway_calls` | 92（初始基线）→100（Phase 1A 后） | 100 | 试跑与网关拦截零外发 |
| `runtime_conversations` | 4 | 4 | 零真实会话增量 |
| `service_application_conversations` | 2 | 2 | 零预览历史增量 |
| `audit_records` | 1257 | 1331 | 仅预期审计增量 |
| `execution_steps` | 0（初始）→30（Phase 1A 后） | 100 | `live_run=30`、`simulation=70` |

---

## 八、问题与遗留项

| ID | 级别 | 描述 | 处置建议 |
|---|---|---|---|
| F1 | P1 | 服务令牌创建的 Run 无 owner，人类会话回放返回 `403 OWNER_UNRESOLVED` | 明确 machine actor 不可回放，或在 Run 创建时写入可解析 owner |
| F2 | 观察项 | 带包 Skill 无法绑定 React 员工 | 保持架构约束；如需包执行绑定，需单独设计引擎支持 |
| F3 | P1 | 自定义角色不可分配 `application.run`，限制 Editor-Limited 的试跑可读性 | 若需“部分权限可读试跑”，需扩展 `WORKSPACE_ACTIONS` 并复核授权边界 |
| F4 | 观察项 | Demo Chat Profile 单轮、不调用工具，未覆盖多轮/工具分支回放 | 在具备可控工具调用模型的环境补测 IT-1A-01/P1-IT-09 |
| F5 | 观察项 | 浏览器 UI 未实测（模式隔离、草稿保留、同意状态清空、入口分离截图） | 按计划补 Playwright/浏览器截图取证 |
| F6 | 环境边界 | 120 `cgroup v1` + 无 sudo，真实执行仍 `pending_env` | 换 cgroup v2 / rootful / Kata 节点后另行申请开放 |

---

## 九、放行结论

1. **通过并可确认**：120 管理面鉴权与隔离；129 Fail-Closed 沙箱门禁（IT-1B）；Phase 2 脚本化试跑、能力收敛、零副作用、网关拦截与历史回放；数据库迁移版本与无越权写入。
2. **部分通过**：Phase 1A 的数据库持久化与只读回放已验证，但多轮 ReAct 与工具分支未覆盖；Phase 2 UI 模式隔离未做浏览器取证；Editor-Limited 撤权前置可读性不足。
3. **暂不放行**：真实沙箱脚本执行（P0-IT-01~05、Phase 1B/1C 真实调度），维持 `pending_env`。
4. **总体判定**：**有条件通过**。建议先关闭 F1/F3 并补齐 F4/F5，再按计划“模块二+三+四全通过”口径出具完整放行结论。

---

## 十、测试字段与保留现场

本轮新增并保留：3 个成员、1 个自定义角色（后撤销分配，角色定义保留）、2 个 Skill（1 带包、1 已发布供绑定）、1 个 AI 员工（v1/v2）、1 个服务应用（v1 发布版 + 扩展草稿）、2 个内部连接、4 次完整脚本化试跑及若干拦截/回放记录。所有对象位于 `sandbox-test`。凭据与 token 不写入文档，测试结束后由会话临时文件承载，需由 owner 按安全策略清理。

---

## 十一、新部署复测 · 2026-12-21 21:30

> owner 修复代码并重新部署后，按同一计划重跑 129 与 120 用例，并定向验证 F1–F6。129 应用/service/workspace/web 容器均 `Up 20 minutes (healthy)`，迁移仍为 `0114_sandbox_jobs`；原有 `sandbox-test` 测试对象均保留，管理员登录使用新密码 `[已脱敏]`。

### 11.1 计划用例复测结果

| 模块 | 结果 | 关键证据 |
|---|---|---|
| IT-120-01~03 | 通过 | 匿名 `401 MISSING_API_KEY`、错误 Key `401 INVALID_API_KEY`、正确 Key `200 items=[]`；OpenSandbox server 容器已重启，guard/tls 与 Quickstart 未变；129 `approval_requests=0`、`sandbox_jobs=0` |
| IT-1A-01 | 部分通过（同 F4） | 人类会话 Run `a41d6a5f…` completed，6 步；时间线仍仅 1 个模型轮次、`tools=[]` |
| IT-1A-02 | 通过 | `detail`/`steps` 200，`items=6`、`watermark=6`、`coverage=complete`；回放未新增模型/工具记录 |
| IT-1A-03 | 通过 | `limit=201` → 422；响应含完整分页信封；`facts` 无原始提示词/密钥 |
| IT-1A-04 | 通过 | 匿名 `401 invalid_api_token`；Foreign-User `403 workbench_access_pending` |
| IT-1B-01~04 | 通过 | 正常包测试 `403 sandbox_approval_required`；篡改 digest `403`；额外字段/超界 `422`；Foreign `403`；`sandbox_jobs=0` |
| IT-2-01~03 | 通过 | 草稿快照四场景、发布版仅 `knowledge-v1`；四场景全部 `completed`，效果与固定值一致；`allow_write`/未知场景 `422`；发布版不匹配场景 `blocked fixture_unavailable` |
| IT-2-04 | 部分通过（同 F5） | API 层 `service_app_conversations=3→3` 未写真实预览；浏览器 UI 未取得有效 `sandbox-test` 工作区会话，未截图取证 |
| IT-2-05 | 通过 | `consent=true` 的 gateway 试跑 `blocked policy_denied`；无静默回退 |
| IT-2-06 | 通过 | 复测前后 `tool_calls=0`、`tickets=0`、`handoffs=0`、`sandbox_jobs=0`、`service_app_conversations=3→3`；仅审计与 simulation 步骤增长 |
| IT-2-07 | 通过 | 管理员回放 15 步；Editor 与 Foreign 均 `403 workbench_access_pending`；无新模型/工具调用 |

### 11.2 既有问题点复验

| ID | 上轮结论 | 本轮复验 | 当前状态 |
|---|---|---|---|
| F1 | 服务令牌 Run 无 owner，人类回放 `OWNER_UNRESOLVED` | 新服务令牌 Run `dd5395d9…` 自身可读 200，人类 admin 仍 `403 OWNER_UNRESOLVED` | **未修复** |
| F2 | 带包 Skill 无法绑定 React 员工 | 再次创建绑定 `order-status-query` 包版本 → `409 agent_skill_engine_incompatible` | **未修复（架构约束）** |
| F3 | 自定义角色不可分配 `application.run` | 再次 PUT role actions → `422 ROLE_ACTION_UNAVAILABLE` | **未修复** |
| F4 | Demo Chat Profile 单轮、不调用工具 | 显式要求调用知识检索与工单工具后仍为单轮、`tools=[]`，模型 Profile 列表未变化 | **未修复** |
| F5 | 浏览器 UI 未取证 | 已通过浏览器登录并进入应用，但工作区切换未稳定落到 `sandbox-test`，未完成模式隔离/草稿保留截图 | **未验证** |
| F6 | 120 真实执行 `pending_env` | 管理鉴权通过、容器未改；129 审批与任务表仍为空 | **维持阻断（符合计划）** |

### 11.3 复测数据库留证

| 指标 | 复测前 | 复测后 |
|---|---:|---:|
| `gateway_calls` | 102 | 103（来自 1A 真实 Run，非试跑） |
| `tool_calls` | 0 | 0 |
| `tickets` / `handoffs` | 0 / 0 | 0 / 0 |
| `sandbox_jobs` | 0 | 0 |
| `approval_requests` | 0 | 0 |
| `runtime_conversations` | 6 | 7（1A 直接会话） |
| `service_application_conversations` | 3 | 3 |
| `audit_records` | 1698 | 1708 |
| `execution_steps` | 112 | 184 |

### 11.4 复测结论

新部署下，**Fail-Closed、脚本化试跑、零副作用、分页回放与 120 管理鉴权继续保持通过**；但 F1/F3/F4/F5 未修复或未验证，F2 仍为既有架构约束。总体仍为 **有条件通过**，不升级为完整放行。真实沙箱执行继续维持 `pending_env`。

---

## 十二、按更新计划重跑 · 2026-12-22（A 环境）

> 依据 · [更新版测试计划](server-integration-test-plan.zh-CN.md)（2026-12-22，后端目标 `28ebe2df235e4a5ae1dbb042b3bace2d19b541c7`）· [复测记录表](server-integration-test-record-A-20261222.csv)<br>
> 范围 · A = 129 生产入口（`sandbox-test` 隔离工作区）；B = 预约受控执行窗口；C = 专用 Linux 资格环境。本节仅对 A 给出实测结论，B/C 单列。

### 12.1 环境判定

| 环境 | 判定 | 依据 |
|---|---|---|
| A · 129 | **可测** | API/workspace/web 与 4 个 worker 健康，镜像创建于 `2026-12-22T14:25Z`，迁移 `0114_sandbox_jobs`；无 `AGENT_EXECUTION_SANDBOX_ENDPOINT/APPROVALS/QUALIFICATION`，`sandbox_jobs=0` |
| A · 120 | **只读管理** | 经 129 持久隧道访问 `https://127.0.0.1:18443`，TLS 证书校验通过；Quickstart 与 OpenSandbox 容器未改 |
| B · 受控执行窗口 | **未向本次 QA 开放** | 120 上可见第二个 rootful `dockerd`/`containerd`（`/var/lib/nd-os-trial`），但 `nexus` 无 sudo、无独立后端入口/临时审批/资格凭据交接；`f6-controlled-trial.md` 为工程侧一次性联调证据，不构成本轮 QA 的 B 实测 |
| C · 专用资格 | **pending_env** | 未在本次提供 |

### 12.2 A 环境逐用例结论

| 用例 | 结果 | 关键证据 |
|---|---|---|
| IT-120-01 | pass | `/health` 200；匿名 401 `MISSING_API_KEY`；错误 Key 401 `INVALID_API_KEY`；正确只读 Key 200 `items=[]` |
| IT-120-02 | pass | 120 Quickstart 与 OpenSandbox 容器状态未变，无残留执行容器；129 生产 9 容器健康 |
| IT-120-03 | pass | 执行端点/审批/资格未配置；`sandbox_jobs=0`；`approval_requests=4` 为通用审批工作流记录，非沙箱执行审批 |
| IT-1A-01 `missing` | pass | `run_id=2d90ada8…`，两轮模型、15 步，`ticket_lookup` 返回 `ticket_not_found`，`feedback.inserted`/`feedback.consumed` 顺序完整，无沙箱任务 |
| IT-1A-01 `found` | pending_env | A 中无同会话授权合成工单，且无 `POST /tickets` 接口；按红线未直接改库 |
| IT-1A-02 | pass | 重新登录读 `detail`/`trace`/`steps` 均 200，15 步与终态一致，无新增模型/工具/沙箱调用 |
| IT-1A-03 | pass | `limit=2` 分页 `step_seq` 1..15 无重复缺失；`limit=200` 200；`limit=201` 422；`facts` 无原始提示词/参数/密钥 |
| IT-1A-04 | pending_env | 匿名 401、同事 403、X 403、全局管理员查看他人运行 403 `CONVERSATION_OWNER_MISMATCH`；无归属服务令牌运行 `dd5395d9…` 已被列表过滤且三视图 403。有来源机器运行审计子项受阻于 `POST /api/v1/runs` 返回 `model_not_configured`/`PROFILE_DENY` |
| IT-1B-01 | pass | 定义测试 201 `passed`（非执行证据）；包测试 403 `sandbox_approval_required` |
| IT-1B-02 | pass | 空数组、33 项、负数、1000001、布尔、字符串、非法摘要、额外 `command` 共 8 项均 422 |
| IT-1B-03 | pass | `sandbox_calculate` 不在工具目录且无授权；诱导运行 `a5c18dc2…` 为 `tools=[]`；未以模型沉默单独作为撤权判据 |
| IT-2-01 | pass | 本人草稿 4 场景、发布版仅 `knowledge-v1`；受限同事草稿 404、发布版 200；X 403 |
| IT-2-02 a–d | pass | 四场景 `completed`：`knowledge-v1` 7 天/`simulated_read`；`lookup-v1` 2500 分/`simulated_read`；`ticket-v1` 拟建工单/`would_write`；`handoff-v1` `DEMO-QUEUE`/`would_handoff` |
| IT-2-03 | pass | 未知场景 422；`customer_id` 422；旧摘要 409 `simulation_snapshot_changed`；发布版缺能力 `blocked / fixture_unavailable` |
| IT-2-04 | pass | 浏览器切换 `sandbox-test` 并刷新后工作区正确；未发送草稿在打开模拟抽屉与草稿→发布版切换后保留；网关费用提示可见且未勾选 |
| IT-2-05 | pass | 网关 `consent=true` 本人 `blocked / policy_denied`；仅具模拟权限的同事 403 `insufficient_permission`；零外发 |
| IT-2-06 | pass | 试跑前后 `gateway_calls=121`、`tool_calls=2`、`tickets=0`、`handoffs=0`、`sandbox_jobs=0`、`runtime_conversations=22`、`service_app_conversations=7` 全部零增量；仅 `audit_records 2288→2300`、`execution_steps 301→382` |

### 12.3 F1–F6 最终状态

| ID | 状态 | 本轮证据 |
|---|---|---|
| F1 | **按设计关闭（审计子项待 B）** | 服务令牌无人类归属：无归属 Run 从人类列表过滤，三视图 403 `OWNER_UNRESOLVED`；有来源机器运行的审计只读需 B 的 `assistant_profile_scope` |
| F2 | **按设计关闭** | 带包 Skill 不进入 ReAct 员工绑定；真实核算走 B 的独立批准计算工具 `tool:skill.calculate` |
| F3 | **已修复** | 新动作 `application.simulation.run/read` 可授予自定义角色；同事首屏 200 → 撤销 `application.simulation.read` → 重登旧水位翻页 403 |
| F4 | **已修复** | `/demo-replay` 触发 `ticket_lookup`，两轮模型、15 步持久化回放 |
| F5 | **已修复** | 浏览器工作区切换+刷新落在 `sandbox-test`，草稿保留、网关提示与同意状态隔离 |
| F6 | **维持生产阻断** | 生产审批/端点/资格为空；工程侧 `f6-controlled-trial.md` 记录过一次性真实执行，但本轮 QA 未获 B 窗口，不能据此放行生产 |

### 12.4 判定

- **A 结论**：18/20 行通过，2 行 `pending_env`（IT-1A-01 `found`、IT-1A-04 机器审计子项），无 `fail`。A 范围的 Fail-Closed、两轮 ReAct 回放、试跑全流程与零副作用均通过。
- **B 结论**：`pending_env`。F6-01～16 及 B 列用例未在本轮 QA 实测；需环境负责人交接隔离后端入口、临时审批、资格指纹与独立清理观察权限后补测。
- **C 结论**：`pending_env`。P0-IT-01～05 需专用 Linux 故障注入与网络对照环境。
- **全流程完整性**：**尚未在本次 QA 轮次证实**。已证实 A 的离线/模拟/回放闭环与生产执行关闭；从 `skill_test` 到 `live_run` 的真实远端执行闭环仍仅见工程侧一次性联调记录，需在 B 窗口按 F6-01～13 逐项取证后方可给出完整放行结论。
