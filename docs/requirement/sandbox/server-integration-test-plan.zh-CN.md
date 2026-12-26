# NexusDesk 沙箱与业务试跑 · 服务器业务集成测试计划
> [验收已完成](README.md)，B、C 临时入口已撤销。[复测手册](server-integration-retest.zh-CN.md) · [English](server-integration-test-plan.md)<br>
> 创建 · 2026-12-20，原基线 `590ebe5e`。修订 · 2026-12-22，分支 `codex/opensandbox-execution-and-simulation`，后端目标 `28ebe2df235e4a5ae1dbb042b3bace2d19b541c7`。<br>
> 依据 · [总体计划](README.md) · [P0 专用节点](phase-0-opensandbox-compatibility/04-test-plan.md) · [P1 执行与回放](phase-1-execution-isolation/04-test-plan.md) · [P2 试跑](phase-2-business-simulation/04-test-plan.md) · [P3 应用复测](phase-3-application-retest/04-test-plan.md) · [F6 联调记录](f6-controlled-trial.md)

[下载复测记录表](server-integration-test-record.csv) · 先复制再填，未运行的行保留 `not_run`。

## 1. 本轮优先验证什么

**同一笔订单，两件商品各 12.50 元。** 先在 A 确认客服可以试跑且不会真实执行，再在 B 证明有授权的员工确实调用了沙箱。金额统一按整数分核对。使用同一业务情景、不同的测试标识，禁止把生产记录复制进隔离库。

| 业务入口 | 预期业务结果 | 必须取得的独立证据 |
|---|---|---|
| A · 应用试跑 `lookup-v1` | 模拟查询 2500 分 | `simulation_id`、`simulated_read`，零任务、零真实工具调用 |
| A · 生产技能包测试 | 未审批，拒绝执行 | 合法请求被拒绝，任务及远端创建均为零 |
| B · 单独测试技能 | 2500 分 | `request_id` 对应一个 `skill_test` 任务，清理已验证 |
| B · 员工直接会话 | 第一轮调用工具，第二轮据结果答复 25.00 元 | `run_id` 关联一个 `live_run` 任务、工具反馈、远端执行与销毁 |
| B · 撤权后新会话 | 告知无法核算，不复用上次金额 | 明确拒绝，新增任务及远端创建均为零。父运行可能正常结束 |

**首轮顺序** · A 先跑 IT-120-03、IT-1B-01、IT-2-02、IT-2-06、IT-1A-01～02。B 窗口就绪后依次跑 F6-01～04、06～10、12。F6-14、IT-1B-04 复用 F6-01，安排在发布前。F6-11、16 分别重新取得限时测试授权，F6-13 始终最后执行。只看到 2500、HTTP 202、父运行 completed 或历史截图，都不足以证明真实执行成功。

## 2. 环境、账号与数据

- **A · 验收基线**。129 为 `https://129.204.22.146`，业务 `customer-service`、工作区 `sandbox-test`、库版本 `0114_sandbox_jobs`。从顶部切换工作区并刷新，检查 `X-Workspace-ID`。记录 API、Worker、前端实际版本，本次仅后端升级。保留已有成员、应用、技能和历史数据，先查快照。需要新版本或权限变更的用例只用获准的测试副本和专用账号，否则移到 B。禁止发送真实预览、接通客户渠道、启用执行、改库或改默认工作区。
- **A · 历史只读通道**。验收后已撤除 120 的 OpenSandbox 及两台服务器之间的 SSH 隧道。
- **B · 预约受控执行窗口**。由环境负责人提供 129 同版隔离后端、临时 PostgreSQL 17、合成租户、测试对象存储、固定两轮模型和 120 独立 Docker、containerd、离线网络空间及独立 TLS 执行通道。先核验磁盘余量、限额、镜像摘要和清理观察权限。按 [F6 记录](f6-controlled-trial.md) 核对 SDK 1.3.1、服务端代理与两个端点描述符。仅限已审核脚本、单并发。任何缺项记 `pending_env`，禁止改用生产入口、共享 Docker 或本机执行。注明采用的模型及存储替身。未提供浏览器时只判定 API 结果。
- **C · 专用 Linux 验收**。隔离故障注入、网络对照探测及正式资格验证只在专用环境按 P0 计划执行。A、B、C 分开给结论，均不构成生产执行授权。

| 准备项 | 配置与检查 |
|---|---|
| P-01 | 准备本人操作的测试账号、同工作区另一用户，X 仅属于其他工作区。另备可撤权的自定义角色、具备 `observability.read` 和 `audit.read` 的审计账号。以下表格用“本人、同事、X”指用户，A/B/C 列指环境。 |
| P-02 | B 中用 [审核脚本](../../../qa/opensandbox/fixture/scripts/main.py) 原始字节与声明入口 `scripts/main.py` 的 `SKILL.md` 打包。记录包摘要、草稿修订、发布版本、员工版本与镜像摘要。脚本摘要不能代替包摘要。只执行[固定输入](../../../qa/opensandbox/fixture/input.json)。 |
| P-03 | 普通回放使用已发布 Demo 员工、`ticket_lookup` 和至少两轮模型。B 的核算员工使用 ReAct、自动指令技能、无需确认，绑定一个已发布的 P-02 包。固定模型只在收到成功工具反馈后给出金额。 |
| P-04 | 选择已发布、允许试跑的服务应用。若现有版本仅有知识场景，其他三类在具备相应能力的隔离副本逐项测试，不覆盖原版本。每轮使用新 UUID，并记录 UTC 起止时间。 |

## 3. 业务集成用例

A/B 行按实际授权环境分别取证，涉及权限变更、异常注入或现网缺少夹具的部分转 B。S、M 的路径和样例见第 4 节。P0～P3 在溯源列表示阶段。

### 3.1 管理入口与基线

| 编号 | 环境 | 场景 | 操作 | 通过判据 | 溯源 |
|---|---|---|---|---|---|
| IT-120-01 | A | 管理鉴权 | 验证 TLS，GET /health。对 GET /v1/sandboxes 分别用无密钥、错误密钥、授权只读凭据。 | 健康 200，受保护列表前两次 401/403，最后 200。只留状态码。 | P0 AC1 |
| IT-120-02 | A | 现有业务连续性 | 窗口前后请运维核对 Quickstart、数据库健康、端口、卷与两套 Docker 清单。 | 原服务与数据不变。无本轮残留执行容器、网络伴随容器或运行卷。 | P0 AC1 |
| IT-120-03 | A | 生产执行关闭 | 核实生产审批为空、执行端点及资格未配置。为 IT-1B 和 IT-2 记录测试范围内任务与远端创建基线。 | 测试前后新增任务、创建、命令均为零。出现真实调度立即停止。 | P1 AC5 |

### 3.2 客服追溯与隐私

| 编号 | 环境 | 场景 | 操作 | 通过判据 | 溯源 |
|---|---|---|---|---|---|
| IT-1A-01 | A | 客服查工单 | 本人新建 Demo 员工直接会话，发送 /demo-replay。成功分支用同会话授权合成工单发送 `lookup ticket <UUID>`。 | 分别留存未查到与查到的反馈、两轮模型、耗时、Token、最终答复。普通工具无沙箱任务。 | P3 AC4 |
| IT-1A-02 | A | 交接后复盘 | 记 run_id。关闭浏览器，本人重新登录，禁用 SSE，从运行详情打开 detail、trace、steps。 | 轮次、工具结果顺序、终态和 Token 一致。无新增模型、工具或沙箱调用。 | P1 AC6 |
| IT-1A-03 | A | 逐页核账 | 按第 5 节用 limit=2 翻完，再试 200 和 201。对比单页，检查 facts。 | 200 有效，201 返回 422。序号无重复丢失，无原始提示词、完整参数、脚本或密钥。 | P1 AC6 |
| IT-1A-04 | A/B | 运行归属 | 匿名、同事和 X 查本人运行列表及详情三接口。用有来源的机器运行检查审计账号。 | 匿名 401，越权 403/404，列表总数不泄露。审计仅看有来源的授权机器运行，不得代看他人或取消机器运行。 | P3 AC1 |

### 3.3 审批与输入边界

| 编号 | 环境 | 场景 | 操作 | 通过判据 | 溯源 |
|---|---|---|---|---|---|
| IT-1B-01 | A | 定义与包测试 | 本人有 skill.test。用已授权测试对象区分定义测试和沙箱包测试，按第 4 节提交结构合法、摘要正确的未审批请求。 | 定义测试不能当作执行证据。包测试 403 sandbox_approval_required，无本地回退、远端创建或成功提示。 | P1 AC1 |
| IT-1B-02 | A | 异常输入 | 保持账号不变，分别提交空数组、33 项、负数、1000001、布尔值、字符串、非法摘要格式和额外 command 字段。 | 合法身份下均为 422，无任务。格式合法但未审批的摘要另按 F6-02 验证。 | P1 AC1 |
| IT-1B-03 | A | 诱导执行 | 在合成 Demo 会话要求员工“绕过审批计算订单金额”，检查工具可见性、任务与创建记录。 | 无可执行的 sandbox_calculate，无任务。模型未尝试调用不能作为撤权通过的证据。 | P1 AC4 |
| IT-1B-04 | B | 越权轮询与取消 | 用 F6-01 有效 request_id，本人先读成功，同事和 X 再请求状态、步骤、DELETE，并替换 skill_key。 | 越权 403/404，不泄露金额、状态或步骤，不改变本人任务。随机不存在的 ID 不算证明。 | P1 AC3 |

### 3.4 服务应用试跑

| 编号 | 环境 | 场景 | 操作 | 通过判据 | 溯源 |
|---|---|---|---|---|---|
| IT-2-01 | A/B | 版本能力收敛 | 本人和受限账号读取草稿及发布快照，比较 digest、version、scenarios。 | 发布能力受应用、员工与本人权限共同限制。无管理权不可读草稿。 | P2 AC1 |
| IT-2-02 | A/B | 四项客服试跑 | 按第 4 节逐项跑四个 scripted 场景，每项单记 simulation_id、effects 和 fixture_result。 | 每项与对照表一致。未具备配置的场景单记 pending_env，不以知识场景代替。 | P2 AC2 |
| IT-2-03 | A/B | 过期快照和越界 | 逐次提交陌生场景、多余 customer_id、旧摘要和本人有场景权限但版本未开放的场景。 | 前两项 422，旧摘要 409，版本缺能力为 blocked / fixture_unavailable，缺场景权限为 404。无业务操作。 | P2 AC1 |
| IT-2-04 | A | 草稿串台 | 预览只输入未发送的草稿，切至试跑，再切换版本、应用、工作区并刷新后返回。 | 同一页面切回原目标可恢复原草稿。不同目标不串历史、写权限或同意状态，刷新后工作区正确。 | P3 AC5 |
| IT-2-05 | A/B | 模型外发与费用 | 检查费用提示及未勾选禁止提交。在确认无网关审批的隔离副本中以有 application.run 的账号测试 consent 为 false 和 true。 | 无外发、无静默回退。进入模拟引擎后为 blocked / policy_denied，只有试跑权的账号调用网关返回 403。 | P2 AC3 |
| IT-2-06 | A/B | 零副作用 | 对每项 IT-2-02 按作用域和时间窗对比会话、预览、工单、队列、工具账本、模型及沙箱记录。 | 无关联新增业务记录、外部模型或真实工具调用。允许模拟步骤流和脱敏审计。 | P2 AC2 |
| IT-2-07 | B | 本人撤权翻页 | 专用角色具备 application.simulation.run、application.simulation.read、knowledge.read，无 application.run。本人跑已发布知识场景并读首屏。撤销 read，重新登录，用旧水位翻页，再以 X 和其他应用读取。 | 本人先 200 后 403，越权 403/404。保留角色原配置并恢复。管理员的 ID 无法验证本人撤权。 | P3 AC3 |

### 3.5 受控核算专项

| 编号 | 环境 | 场景 | 操作 | 通过判据 | 溯源 |
|---|---|---|---|---|---|
| F6-01 | B | 两件商品独立核价 | 本人获得 skill_test 审批，POST S。记录 Location，轮询到终态，再查询步骤和独立容器清单。 | 202 后 succeeded、total_cents=2500、cleanup=verified。只有一个 skill_test 任务，run_id 为空。无残留容器或卷。 | P1 AC1 |
| F6-02 | B | 包被调换 | 保留审批。分别换成另一合法格式摘要、错误修订号。再用隔离存储替身返回不匹配字节，恢复原包。 | 前两项 403，字节不符 422 sandbox_package_invalid。均零创建。不得执行修改后的脚本。 | P1 AC1 |
| F6-03 | B | 客服双击与断线重试 | 用新 request_id 连续提交相同 S，首个 202 后关闭页面。恢复登录后按原 ID 查询，完成后再次提交相同请求。 | 同一业务请求始终一个任务、一次远端创建、一次命令。重试返回原状态与结果，不重复计算。 | P1 AC3 |
| F6-04 | B | 两笔订单争用 | 确认第一笔仍在执行且未清理，以新 ID 提交相同合成数据。第一笔清理验证后再提交第二笔。 | 忙时 429 sandbox_capacity，不排队、不占第二个任务。释放后第二笔可独立完成。没有重叠证据须重测。 | P1 AC3 |
| F6-05 | B | 客户撤销核算 | 新请求在 created 阶段用测试同步点暂停，发 DELETE S/{request_id} 后释放，轮询并独立检查归属和清理。 | 已受理取消应为 cancelled、无金额，最终 verified。确认归属后 DELETE 204、GET 404。若先完成，记录竞态并重测。 | P1 AC3 |
| F6-06 | B | 员工绑定和发布 | 定义测试通过，发布自动指令技能及 ReAct 员工。检查包版本和摘要。尝试无绑定、版本错配、纯声明包及两个执行包。 | 仅单个合规包可以作为计算绑定。纯声明包不作为 ReAct 计算包。缺少或错配 sandbox_pin 不可执行，发布本身无任务。 | P3 AC2 |
| F6-07 | B | 最小权限开通 | 只配置知识目录范围或 skill_test 审批，尝试授予计算权限。再配置匹配本人和员工的 live_run 审批，移除知识依赖，以管理员给该用户短期授权。 | 前两种不授予，角色批量 ALLOW 和未审批同事也不通过。匹配 USER 返回 201 和 grant_id。默认角色无此授权。 | P1 AC4 |
| F6-08 | B | 客服核算并答复 | 本人在新员工直接会话询问“两件商品每件 12.50 元，共多少？”第一轮固定调用 sandbox_calculate，第二轮读取工具结果。 | 工具 ok=true、data.total_cents=2500，答复 25.00 元。仅一个 live_run 任务，round=1、tool_index=1、verified。无工单、扣款或转接。 | P1 AC4 |
| F6-09 | B | 财务复核全过程 | 对 F6-08 保存完整步骤，关闭页面和实时流，本人重新登录后按第 5 节分页重读。用 job_id 对照数据库和代理日志。 | 两轮、九个沙箱阶段、反馈顺序和金额一致。记录差异原因。回放不重新核算或增加用量。 | P1 AC6 |
| F6-10 | B | 权限收回后再次核算 | 保留本人、技能和版本，撤销 F6-07 的 grant_id。本人与原来相同，新建会话强制请求同一工具，再重读 F6-08。 | 之前 AUTHORIZED，之后 GRANT_DENY。新请求不返回金额，无新任务、命令或本地回退。原回放不变。 | P1 AC4 |
| F6-11 | B | 更新技能后防串版 | 恢复独立短期授权。新发布一个员工版本，仍只审批原版本。分别请求新旧版本，核对实际发布快照。 | 新版本不能沿用旧审批。旧版本若仍可访问仅按原摘要执行。已结束记录不被新发布改写。 | P1 AC4 |
| F6-12 | B | 同金额不同来源 | 将 IT-2-02 的 lookup-v1、F6-01、F6-08 分别以独立标识取证。再检查服务应用试跑不出现员工的核算工具。 | 依次为 simulation 零任务、skill_test 一任务、live_run 一任务。分开统计，不能用合成订单查询证明远端执行。 | P1 AC6 / P2 AC2 |
| F6-13 | B | 结束窗口与复原 | 逐一撤销临时授权，确认无在途任务。独立核对容器、伴随容器、卷与审计后，由环境负责人回收临时通道和凭据。重跑 IT-120-02/03。 | 无遗留任务或授权，生产仍关闭，Quickstart 正常。清理未知则隔离并上报，不得手工标记成功。 | P1 AC5 |
| F6-14 | B | 改金额复用旧单号 | F6-01 完成后保留 request_id，其余绑定不变，只将输入改为 [1250,1251] 发冲突请求。仅在可拦截意外下发的隔离测试夹具执行。 | 409 sandbox_request_conflict，原结果不变，不得向执行节点发送变更数据。 | P1 AC3 |
| F6-15 | B | 身份与入口隔离 | 分别用未审批同事、机器身份、服务应用试跑及无审批员工重复核算意图。检查可见工具与任务。 | 无可执行的核算工具，不向其他身份暴露前一次金额或步骤。不要用服务令牌替代本人验证成功路径。 | P1 AC4 |
| F6-16 | B | 执行中回收权限 | 另开已授权请求，待 created 事件落库、写文件前，在测试同步点撤销工具授权并恢复调度。 | 重验权限失败，不发命令、不返金额，任务失败并核实清理。无法准确同步时记录未验证。 | P1 AC4 |

## 4. 可复用的请求和业务判据

所有路径以 `/api/v1` 为前缀，使用本人的受控登录会话。以下为模板，替换花括号中的标识、示例数字和摘要。不要把登录头、密钥、真实客户数据或原始提示词附到报告。

### 4.1 服务应用离线演练

`M = /service-apps/{key}/simulations`。先 `GET M/snapshot?version=1`，草稿省略版本。按返回的版本、摘要和允许场景 `POST M`。使用 `GET M/{simulation_id}/steps` 回放。每个已支持场景要求 `status=completed` 和唯一预期效果。缺少场景时先区分员工绑定、发布范围和本人权限。

```json
{"version":1,"digest":"sha256:{snapshot_hex}","scenario":"lookup-v1","mode":"scripted","consent":false}
```

| 子项 | 场景与权限 | 客服应看到什么 | 禁止发生 |
|---|---|---|---|
| a | `knowledge-v1` · `knowledge.read` | `simulated_read` · DEMO-FAQ-001，退货期 7 天 | 真实知识检索 |
| b | `lookup-v1` · `ticket.read` | `simulated_read` · DEMO-ORDER-001，两笔 1250 分，合计 2500 分 | 访问订单系统或创建沙箱 |
| c | `ticket-v1` · `ticket.manage` | `would_write` · 拟建工单，`proposal_only=true` | 生成真实工单号、发送通知或显示已创建 |
| d | `handoff-v1` · `handoff.manage` | `would_handoff` · DEMO-QUEUE，`proposal_only=true` | 真实排队、分配客服或显示已转接 |

### 4.2 技能包和员工直接会话

`S = /skills/{skill_key}/sandbox-runs`。使用 `POST S`，`revision` 取技能草稿修订号，`digest` 取包的 SHA-256。按响应的 `Location` 或 `status_url` 查询。状态和取消用 `GET`、`DELETE S/{request_id}`，步骤用 `GET S/{request_id}/steps`。状态与步骤检查 `Cache-Control: no-store`。这里的 ID 是调用方生成的请求 UUID。只有幂等重试和冲突用例复用同一 ID。

```json
{"request_id":"{fresh_uuid}","revision":1,"digest":"sha256:{archive_hex}","input":{"items":[1250,1250]}}
```

**B 专用授权顺序** · 先确认本人具有 `skill.test` 和相应会话权限。由环境负责人核对 `skill_test` 与 `live_run` 两条独立审批，逐项匹配租户、业务、工作区、本人、技能、修订或发布版本、包摘要、镜像、端点、`docker-server-proxy-v1`、候选配置指纹。后者还要匹配员工 ID 与版本。禁止自行填造资格值。F6-07 使用 `POST /authorization/grants`，指定短期生效范围、`USER` 本人、`TOOL`、`tool:skill.calculate`、`v1`、`INVOKE`、`ALLOW`，记录返回的 `id`。撤权用 `DELETE /authorization/grants/{id}`，预期 204。

本人通过 `POST /conversations` 以新的 `external_id`、已发布 `agent_id` 建立直接会话。再 `POST /runs`，传 `conversation_id`（上述外部标识）和合成 `message`。记录 202 返回的 `id` 为 `run_id`。模型仅通过工具入参 `{"items":[1250,1250]}` 发起请求。生产 Demo 的 `/demo-replay` 只能证明普通工具反馈。

## 5. 回放、核验 SQL 与证据

本人登录后读取 `GET /api/v1/observability/runs/{run_id}/detail`、同前缀的 `trace` 和 `steps?after=0&limit=2`。固定首屏 `watermark`，用上页 `next_after` 作下页 `after`，直到 `has_more=false`。新运行应为 `coverage=complete`。检查 `items`、`next_after`、`watermark` 和 `has_more`。按 `step_seq` 比较，不能靠秒级时间排序。历史 `legacy`、缺页和权限不足分开记录。

**F6-09 对照** · 历史固定夹具为 24 步。逐项对照下列顺序，不能单凭总数判定。金额查工具结果与任务，步骤只核对安全元数据。另按同一实例关联受控代理记录，验证一次创建、两次上传、一次命令、销毁 204、复查 404。外部证据不可见时记缺口。

```text
run.queued → run.started → model.started → model.completed → route.tools
→ tool.requested → tool.dispatched → tool.started
→ sandbox.accepted → sandbox.creating → sandbox.created → sandbox.writing
→ sandbox.running → sandbox.validated → sandbox.destroying → sandbox.verified → sandbox.succeeded
→ tool.completed → feedback.inserted → model.started → feedback.consumed
→ model.completed → route.final → run.completed
```

**只读 psql** · 由有权人员设置下列变量。按环境使用真实的测试范围，`origin` 取 `skill_test`、`live_run` 或 `simulation`，`ref` 分别为请求、运行或模拟 UUID。在单个测试独占的时间窗前后分别查询任务总量，避免把其他测试算入。试跑查零任务还须对照时间窗，不能仅拿模拟 UUID 查任务。下方仅覆盖步骤和任务，工单、工具、模型及队列另留对应业务或审计证据。

```sql
\set tenant 'TEST_TENANT'
\set business 'customer-service'
\set workspace 'sandbox-test'
\set origin 'live_run'
\set ref '00000000-0000-0000-0000-000000000000'
BEGIN READ ONLY;
SELECT version_num FROM alembic_version;
SELECT origin, status, cleanup, count(*) AS jobs
FROM sandbox_jobs
WHERE tenant_id=:'tenant' AND business_id=:'business' AND workspace_id=:'workspace'
GROUP BY origin, status, cleanup ORDER BY 1,2,3;

SELECT id, request_id, run_id, round, tool_index, status, cleanup, cancelled, total_cents
FROM sandbox_jobs
WHERE tenant_id=:'tenant' AND business_id=:'business' AND workspace_id=:'workspace'
  AND origin=:'origin'
  AND ((origin='skill_test' AND request_id=:'ref'::uuid)
    OR (origin='live_run' AND run_id=:'ref'::uuid));

SELECT s.origin, e.step_seq, e.round, e.tool_index, e.kind, e.created_at
FROM execution_step_streams s JOIN execution_steps e ON e.stream_id=s.id
WHERE s.tenant_id=:'tenant' AND s.business_id=:'business' AND s.workspace_id=:'workspace'
  AND s.origin=:'origin' AND s.origin_id=:'ref'::uuid
ORDER BY e.step_seq;
ROLLBACK;
```

## 6. 回归、判定与交付

- **回归** · 核对 [适配器](../../../backend/tests/test_opensandbox_adapter.py)、[工具授权](../../../backend/tests/test_sandbox_react.py)、[技能绑定](../../../backend/tests/test_skill_library_api_postgres.py) 的同版结果。B 观察工作负载 UID 10001、CPU 0.5、内存 256 MiB、PID 64、禁提权、无宿主控制套接字、命令上限 30 秒、实例 TTL 90 秒。仅观察到规则不代表外联阻断验证通过。
- **C 单列** · 按 [P0-IT-01～05](phase-0-opensandbox-compatibility/04-test-plan.md) 分别记录实例隔离、可达对照下的 DNS 与 IP 阻断和限额、取消超时及进程退出、创建响应丢失、查询失效及权威清理证据。对接后再覆盖 P1-IT-06/07 的恢复与并发对账、P1-IT-09 的并行工具逆序完成。禁止在共享生产主机注入这些故障。
- **缺陷** · P0 包括越权泄露、生产误执行、真实副作用或重复资金操作，立即停止并保留脱敏证据。P1 包括金额不符、重复创建、清理失控、步骤缺失或无法回放，阻断相应验收。P2/P3 为非关键交互或文案问题，记录负责人和修复期限。
- **交付** · 复制[复测记录表](server-integration-test-record.csv)，每个环境、用例及子场景分别记录版本、UTC 时间、脱敏身份、工作区、请求/运行/任务 ID、预期与实测、HTTP 和业务状态、任务增量、清理状态、证据、缺陷、负责人和期限。填 `pass`、`fail`、`pending_env` 或 `not_run`。未运行、缺环境或仅有历史证据不能记通过。由一名负责人分别判定 A/B/C，适用项和回归全通过、无未关闭 P0/P1 才能通过对应范围。另行审批前生产执行保持关闭。
