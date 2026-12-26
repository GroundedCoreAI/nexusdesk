# 沙箱业务集成复测手册

> 2026-12-25 · 后端基线 `28ebe2df`，叠加本次复测工具与测试文件。[English](server-integration-retest.md) · [完整计划](server-integration-test-plan.zh-CN.md) · [空白记录表](server-integration-test-record.csv)

## 已关闭的 B、C 测试窗口

临时 SSH 入口和托管脚本已删除。以下条目仅用于核对[已签署的验收结果](README.md)。再次进行远程测试前需单独准备环境与授权。

| 用例 | 复测时检查的独立证据 |
|---|---|
| IT-2-06 | 在 `scenarios` 的同名事件核对 `simulation` 有步骤写入、`unexpected={}`、`non_audit_or_step_writes=0`。只有请求上下文之外由监控循环发出的监控表和通知维护语句单列到 `monitoring`。不设 35 条容差。要求远端请求增量为空。 |
| IT-1B-04 | 在 `run` 的同名事件核对 F6-01 的 request_id 和 job_id。本人前后均 200，最终成功。同事、仅属于其他工作区的 X、X 指定原工作区以及替换技能键的 21 次状态、步骤和取消尝试都应为 403 或 404。 |
| F6-11 | 仅审批员工 v1。核对两个发布快照对应同一技能摘要、原运行和任务 ID、v1 回放未变，以及 v2 的运行 ID 和新增任务数 0。 |
| F6-16 | 在另一个数据库连接读到 sandbox.created 后撤权，核对 checkpoint、撤权 204、恢复时间、任务失败、金额为空和清理 verified。sandbox.writing 记录进入写前授权检查。用同一 handle 在 `summary.receipts.F6-16` 和 120 请求明细中核对文件请求与命令均为 0，且 DELETE 204 后 GET 404。 |

两个任务均需 `summary.receipts.complete=true`、临时库已删除、观察端零残留。真实计算全程应有 4 次文件上传、2 次命令。授权撤销任务单独核对。离线回归与旧记录不作为本轮验收证据。

### 12 月 24 日报告勘误与复验

- **O-1** UTC 12:04:16.769–16.789 的 Demo 网关记录落在同一操作人的技能定义测试区间（skill.tested 12:04:16.795，耗时 28 ms）。网关模拟 12:04:19.796 才开始，不能归入这次模拟。旧记录没有直接关联键。更新后，指令测试收到模型网关返回的调用 ID 时，以同租户 `skill.tested.details.gateway_call_id` 对应 `gateway_calls.id`，审计 resource 对应技能测试 ID。未获审批时分别测试 consent=false/true，比对调用增量应为零。不得仅用空 run_id 归因。
- **O-2** 合成提案由业务服务按测试会话准备。持有 confirmation.decide 的 QA 在 sandbox-test 核对来源后，30 分钟内通过 `POST /api/v1/actions/{action_id}/decision` 发送 `{"approve":true}`。先核对原操作人 tool:customer.ticket.lookup v1 的授权有效期。由原操作人用原外部会话 ID 执行 lookup ticket，再换会话验证拒绝。过期或缺授权保留 pending_env，不借用客户工单。准备提案、审批和查询各自单独记录，避开零副作用测量窗口。
- **O-3 / O-4** 单独保存切换版本、应用、工作区与刷新截图。用 Playwright 的账号、密码标签及登录按钮定位，禁止复用旧节点 ID 或固定坐标。仓库回归命令见下。前端模拟接口回归不替代服务器截图。

```sh
cd frontend
# Start npm run dev in a separate terminal.
npm run test:e2e -- tests/service-apps.spec.ts tests/login.spec.ts -g 'simulation preserves|business workspace selection|local login returns'
```

## 12 月 22 日报告如何判定

按第 12 节和当日记录表统计，A 通过 18/20，2 项前提缺失，失败 0。B 的 28 行（含 F6-01～16）和 C 的 5 行均未实测。两项 A 阻塞发生在调用沙箱之前，调整 Docker 无法补齐测试数据或机器会话。本地与远端结果分开。保留原报告及记录表，新结果单独存档。历史报告包含敏感信息，禁止直接分发。

| 用例 | 处理及通过条件 |
|---|---|
| IT-1A-01 found | 用本人 Demo 员工直接会话发送 `/demo-replay` 取得 missing 对照。在**同一会话**用获批的合成工单执行 `lookup ticket <UUID>`。两轮模型、工具成功、反馈依次写入和消费、最终答复、零沙箱任务。换会话不可读。A 没有工单就保留 pending_env。不要调用不存在的 POST /tickets、借用客户工单或手工写库。本地用业务服务生成提案，经 `POST /api/v1/actions/{action_id}/decision` 审批。 |
| IT-1A-04 机器审计 | 先按下面的步骤创建有来源的机器运行。缺少限定在测试范围的机器凭据或已发布 Demo 员工时保留 pending_env。不要放宽 profile 授权或借用生产管理员。 |
| IT-120-03 | 保留 QA 的零增量记录，补查下列实际配置。原检查的 `AGENT_EXECUTION_SANDBOX_*` 和通用 `approval_requests` 不能证明技能执行审批为空。 |
| F2 / IT-1B-03 | ReAct 计算可绑定一个已发布、自动调用、无需确认、入口为 `scripts/main.py` 的指令包。纯声明包不提供该计算入口。核对发布快照 `sandbox_pin`、版本、摘要、操作人、作用域、员工和来源审批、`skill.test` 及 `USER / tool:skill.calculate / v1 / INVOKE` 授权。绑定本身不授予执行权。静态工具列表缺项或模型沉默都不够，须核对实际调度、任务和远端创建增量。 |

### 机器审计复测

1. 在获准的同一租户、业务和工作区内，全程使用同一服务身份。生成全新的 UUID，作为外部会话 ID。已发布的测试员工应有可用的 Demo 模型。
2. `POST /api/v1/conversations` 传 `{"external_id":"<新 UUID>","agent_id":"<已发布员工 ID>","source":"business"}`，预期 201。
3. `POST /api/v1/runs` 传 `{"conversation_id":"<同一外部 UUID>","message":"synthetic"}`，预期 202。不要填内部主键、profile 或 agent_id。无默认模型直接提交未绑定会话可返回 409 model_not_configured，显式指定未授权 profile 可返回 404 PROFILE_DENY。
4. 完成后用具备 `observability.read` 和 `audit.read` 的同范围审计账号核对列表总数及 `GET /api/v1/observability/runs/{run_id}/{detail|trace|steps}`，三视图 200、均有 MACHINE_RUN_AUDIT 记录。审计员取消该运行、查看他人私有运行、普通同事查看机器运行均应拒绝。来源不明的历史运行继续隔离。

在 A 的 API 和 Worker 分别检查生效配置。记录 `AGENT_SKILL_SANDBOX_BACKEND` 的类型、`AGENT_SKILL_SANDBOX_APPROVALS` 的条数及 `AGENT_OPENSANDBOX_ENDPOINT`、`AGENT_OPENSANDBOX_API_KEY`、`AGENT_OPENSANDBOX_IMAGE`、`AGENT_OPENSANDBOX_QUALIFICATION` 是否配置，禁止导出值。预期审批为空，执行接入未配置。核对同一时间段新增任务、远端创建、命令均为零。发现意外派发立即中止。

## 本地回归检查

在仓库根目录运行以下离线检查。临时建库、场景调度和窗口取证脚本已随验收结束移除。

```sh
backend/.venv/bin/python -B -m unittest discover -s qa/opensandbox -p 'test_*.py'
```

[计算回归](../../../backend/tests/test_sandbox_business_retest.py)和[模拟回归](../../../backend/tests/test_window.py)保留为独立测试用例。仅在隔离、可丢弃的测试库运行。离线测试不代表远程执行验收。
