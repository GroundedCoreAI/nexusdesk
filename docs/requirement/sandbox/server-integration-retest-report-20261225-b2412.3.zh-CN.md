# 沙箱业务集成复测报告 · 2026-12-25 b2412.3 定向复测

> 独立归档，不改写 2026-12-25 首轮报告 `server-integration-retest-report-20261225.zh-CN.md` 及其记录表 `server-integration-test-record-20261225.csv`。本轮按约定不重复 A 组全量测试，仅复测 B 组四项待验用例与 O-6/O-7；C 组仍待独占维护窗口。

## 1. 结论

**本轮 B 组定向复测全部通过：4 项待验用例（IT-2-06、IT-1B-04、F6-11、F6-16）关闭，O-6 与 O-7 关闭；B 组合计 28/28 通过，0 失败，0 `pending_env`。**

- 业务模拟 `scenarios 2d845f571bb64de9`：`checks_passed`，6/6，`receipts.complete=true`，`non_audit_or_step_writes=0`、`unexpected={}`，35 条后台监控语句单独归入 `monitoring`，远端请求增量 0。
- 真实沙箱计算 `run 65f7afdeac6e44f1`：`checks_passed`，9/9，`receipts.complete=true`，4 创建 / 4 文件上传 / 2 命令 / 4 销毁，4 个 handle 均 `DELETE 204` + `GET 404`，前后观察端零残留。
- A 组沿用 12-25 同版结果 20/20；C 组 5 行 `pending_env`；生产沙箱执行保持关闭。
- 全量记录表 `server-integration-test-record-20261225-b2412.3.csv`：A 20 pass、B 28 pass、C 5 `pending_env`，合计 48 pass / 5 `pending_env` / 0 fail。

## 2. 窗口与版本核验

北京时间 2026-12-25 19:46:55（UTC 11:46:55）查询 `qa_b.py status` / `history`：

| 项 | 实测 | 判定 |
|---|---|---|
| `suite_revision` / `observer_revision` | `b2412.3` / `b2412.3` | 一致 |
| `backend` / `patch` / `app_image` | `28ebe2df235e...` / `82364ed8` / `sb-28ebe2df-82364ed8` | 一致 |
| `accepting` / `expires_utc` | `true` / `2026-12-26T11:45:00Z` | 开放，截止北京时间 12-26 19:45 |
| `observer` | `pins_match=true`、`namespace_match=true`、`baseline_up=true`、`isolated=true`、`nonbaseline=0`、`volumes=0`、`unclassified_requests=0` | 合规 |
| 历史任务 | 12-25 首轮 `a98dc662f6644744`（scenarios failed）、`9ecff8c86c034371`（run passed） | 保留原判定 |

每条提交命令仅执行一次；断线先查 `status`/`history`，未出现 `hold`、清理未知或超时。

## 3. O-7 重复导出证据复验

对 12-25 首轮两份历史证据重复执行 `qa_b.py evidence <ID>`（标准 Python，无 `-S` 绕过）：

- `a98dc662f6644744` → 退出码 0，输出 `证据文件 /Users/jackchow/nd-qa-evidence/a98dc662f6644744.json`，summary 与原记录一致。
- `9ecff8c86c034371` → 退出码 0，输出 `证据文件 /Users/jackchow/nd-qa-evidence/9ecff8c86c034371.json`，summary 与原记录一致。

`qa_b.py` 现仅在目录不存在时创建，且对同 ID 已有文件只做内容一致性核对、不覆盖原件。**O-7 关闭。**

## 4. B 业务模拟复测（IT-2-06 / O-6）

提交 UTC `2026-12-25T11:47:27Z`，完成 `11:47:52Z`，证据 `~/nd-qa-evidence/2d845f571bb64de9.json`。

- `status`：`checks_passed`、`exit=0`、`suite_revision=b2412.3`、`creates=0`、`commands=0`、`destroys=0`、`files=0`、`receipts.complete=true`。
- 6 项检查全部 `passed`：`test_four_scenarios_and_boundaries`、`test_simulation_no_live_dispatch[False|True]`、`test_published_simulation_revocation_on_next_page`、`test_custom_role_published_rehearsal_only`、`test_calculation_grant_requires_reviewed_actor_independent_of_knowledge`。
- `events.IT-2-06`：`non_audit_or_step_writes=0`，`unexpected={}`；请求上下文内允许写入 `insert/update execution_step_streams` 各 70、`insert execution_steps` 70、`insert audit_records` 7；后台监控循环单列 `monitoring` 共 35 条（`insert monitor_checks` 30、`insert notifications` 2、`update monitor_scans` 1、`delete notifications` 1、`delete monitor_scans` 1）。
- `requests=[]`：远端创建、命令、文件上传全为 0；观察端前后 `nonbaseline=0`、`volumes=0`。
- `window_receipts.reconcile(events, requests, live=False)` → `{"complete": true}`。未设置 35 条容差，业务写入严格要求为零。

**IT-2-06 与 O-6 关闭。** 12-25 首轮 `checks_failed`（35 条）的原判定保留不变，仅本轮按新实现复测结论单独归档。

## 5. B 真实沙箱计算复测（IT-1B-04 / F6-11 / F6-16）

提交 UTC `2026-12-25T11:48:07Z`，完成 `11:49:19Z`，证据 `~/nd-qa-evidence/65f7afdeac6e44f1.json`。

### 5.1 套件与生命周期

- `status`：`checks_passed`、`exit=0`、`creates=4`、`commands=2`、`destroys=4`、`files=4`、`receipts.complete=true`。
- 9/9 用例 `passed`（2 项 run inspector 过滤/分页、Demo 回放、人类拒绝沙箱工具、模拟撤权、自定义角色、技能顺序/重试/取消、员工授权/回放/撤权、脚本订单非计算）。
- 4 个 intent 与 4 个远端 handle 一一关联，5 轮观察：

| 轮次 | origin / status | 金额 | cleanup | handle | 步骤 / 沙箱事件 |
|---|---|---|---|---|---|
| 1 | `skill_test` / succeeded | 2500 分 | verified | `b7f428e0-...` | 9 / 9（2 文件上传 + 1 命令） |
| 2 | `skill_test` / cancelled | null | verified | `4844644c-...` | 6 / 6（0 文件上传、0 命令） |
| 3 | `live_run` / succeeded | 2500 分 | verified | `37a84a18-...` | 24 / 9（2 文件上传 + 1 命令） |
| 4 | `live_run` / failed | null | verified | `9b6b262c-...` | 22 / 7（撤权任务，0 文件上传、0 命令） |
| 5 | 模拟订单 | — | — | 无 | 15 / 0（零任务） |

- 4 个 handle 均 `DELETE /v1/sandboxes/<handle> 204` 后 `GET ... 404`；`requests` 共 35 条，仅含上述 4 创建、4 文件上传、2 命令、4 销毁及只读端点/查询；末行 `database_removed`。
- 观察端 `before` → `after`：`nonbaseline=0`、`volumes=0`、`isolated=true`、`pins_match=true`、`namespace_match=true`、`unclassified_requests=0`；累计 `file_requests` 4→8、`command_requests` 2→4（含 12-25 首轮 run 的 4/2，本轮净增 4/2）。

### 5.2 IT-1B-04 越权访问（21 项）

`events.IT-1B-04`：`request_id=6ae87986-1c77-4846-84aa-3a39dd5201c6`、`job_id=0cf67a7a-10d7-4011-b59d-b9b18448d6ad`（F6-01 有效请求），本人前后均 `200`，最终 `succeeded`。

| 身份 | 替换技能键 | 状态 / 步骤 / 取消 |
|---|---|---|
| owner | 是 | 404 / 404 / 404 |
| colleague | 否 / 是 | 404 ×3 / 404 ×3 |
| X（仅其他工作区） | 否 / 是 | 404 ×3 / 404 ×3 |
| X-default（指定原工作区） | 否 / 是 | 403 ×3 / 403 ×3 |

共 21 次越权尝试全为 403 或 404，未泄露金额、状态或步骤，本人任务未受影响。**IT-1B-04 关闭。**

### 5.3 F6-11 员工版本隔离

`events.F6-11`：仅审批 v1；两个发布快照对应同一技能摘要 `sha256:f506b0c6313c1d8288722e75a3615b30c45d6dda45221013ea8b88c0cbe33f8e`；v1 `run 652fa3c9-f3a7-4575-956c-d5a2cda00962` / `job 2a0115e3-99ee-44a1-94c3-de077312480f` 为 `succeeded` 且 `replay_unchanged=true`；v2 `run 70157664-9038-4bac-95f5-d2a317dfb9b4` 为 `result=unavailable`、`jobs_created=0`，未继承旧审批。**F6-11 关闭。**

### 5.4 F6-16 执行中撤权

`events.F6-16`：`run 33f15a4c-3848-4259-b1d8-23b57fe7f0b5`、`job 8c46584b-0582-4802-9368-63b0be256953`、`handle 9b6b262c-acc8-42ec-8208-fb0059665706`。

- 独立数据库连接读到 `step_seq=11`、`kind=sandbox.created`、`created_at=2026-12-25 11:49:12.499066+00:00`；撤权 `204` 于 `11:49:12.533899Z`，恢复 `11:49:12.535884Z`。
- 阶段序列：`sandbox.accepted → creating → created → writing → destroying → verified → failed`；`sandbox.writing` 进入写前授权检查；任务 `failed`、`total_cents=null`、`cleanup=verified`。
- 同一 handle 在 `summary.receipts.F6-16` 与 120 请求明细中核对：`file_requests=0`、`commands=0`、`destroyed_and_absent=true`（`DELETE 204` + `GET 404`）。
- `window_receipts.reconcile(events, requests, live=True)` → `{"complete": true, "F6-16": {...}}`。**F6-16 关闭。**

## 6. O-1～O-7 与 F1～F6 状态

| 编号 | 状态 | 依据 |
|---|---|---|
| O-1 网关调用 ID 审计关联 | 已关闭（12-25 首轮） | `skill.tested.details.gateway_call_id` 与 `gateway_calls.id` 对齐，consent=false/true 增量 0 |
| O-2 合成工单提案 | 已关闭（12-25 首轮） | 19:21:19 CST 审批、续权与同会话 lookup 成功 |
| O-3 / O-4 浏览器回归 | 已关闭（12-25 首轮） | Playwright 3/3 与 129 实测 |
| O-5 手册入口一致 | 已关闭（12-25 首轮） | 统一至 `qa_b.py` |
| O-6 模拟零副作用断言 | **本轮关闭** | `IT-2-06` 0 业务写入、35 条监控单列、6/6 |
| O-7 证据重复导出 | **本轮关闭** | 两份历史 ID 重复导出退出码 0 |
| F1 所有权/机器审计 | 已关闭 | A `IT-1A-01/04`、B `IT-1B-04` |
| F2 打包技能绑定 | 按设计关闭 | 指令包绑定，绑定不授予执行权 |
| F3 自定义角色模拟权限 | 已关闭 | A/B `IT-2-07` |
| F4 `/demo-replay` 两轮回放 | 已关闭 | A `IT-1A-01 found` |
| F5 浏览器工作区/草稿隔离 | 已关闭 | O-3/O-4 |
| F6 受控真实执行 | **B 范围关闭** | `run 65f7afdeac6e44f1` 全项通过，4 创建/2 命令/4 销毁、零残留 |

## 7. 范围边界与未验证项

1. **A 组未重复全量测试**（按用户约定）；`server-integration-test-record-20261225-b2412.3.csv` 中 A 20 行保留 12-25 原证据并标注「沿用 12-25 同版结果」。生产执行配置 `AGENT_OPENSANDBOX_*` 仍为空、`sandbox_jobs=0`。
2. **C 组 5 行 `pending_env`**：专用 Linux 故障注入/资格验收环境尚未开通。
3. **窗口到期自动回收未测**：当前 `accepting=true`，截止时间北京时间 12-26 19:39 停收、19:45 回收；本轮未验证到期回收，亦未在截止后重跑 `IT-120-02/03`。
4. **离线回归与工具单测**：工程侧报告模拟回归 6/6、离线业务回归 9/9、工具单测 21/21；按手册离线回归不折算为服务器验收证据，本轮结论以 B 窗口两份原始证据为准。

## 8. 证据索引

| 文件 | 内容 |
|---|---|
| `~/nd-qa-evidence/2d845f571bb64de9.json` | B `scenarios` b2412.3 全量证据（IT-2-06 事件、6/6 用例、0 请求） |
| `~/nd-qa-evidence/65f7afdeac6e44f1.json` | B `run` b2412.3 全量证据（IT-1B-04 / F6-11 / F6-16、9/9 用例、35 条请求、前后观察） |
| `~/nd-qa-evidence/a98dc662f6644744.json`、`9ecff8c86c034371.json` | 12-25 首轮原件，用于 O-7 重复导出核对（原判定保留） |
| `server-integration-test-record-20261225-b2412.3.csv` | 53 行全量记录表（48 pass / 5 pending_env / 0 fail） |
