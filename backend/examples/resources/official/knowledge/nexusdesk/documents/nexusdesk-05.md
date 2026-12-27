# 执行引擎参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜版本锚点：`00dbd514d597`（refactor/init-data-seeding）｜核对日期：2026-12-15｜生效日期：审核通过后由维护人填写

## 适用范围
执行层负责 Agent 运行生命周期。默认 ReAct 路径由异步 LangGraph 执行 model → tools → model → END；Codex CLI 是独立车道，用于需要命令行执行能力的场景。两者都需要模型路由，且都受租户、预算、并发与租约约束。

## 前置条件
API 提交运行后立即返回 202，必须由 Worker 执行；API 与 Worker 使用相同的模型、工具、提示词和预算配置，否则指纹不一致的排队任务会以 `configuration_changed` 失败。Codex 车道需要版本白名单、受信任租户、可执行路径、Worker 探测以及允许列表中带工具调用能力的模型连接；`AGENT_EXECUTION_RESOURCE_MEMORY_BYTES` 不应低于 1 GiB。Stage B（app-server）未实现。

## 操作步骤
1. 选择引擎：默认 ReAct 无需额外白名单；Codex CLI 在执行引擎面板显示可用性和 Worker 探测状态，清空白名单即全面禁用。
2. 提交运行：API 用短事务和 advisory lock 控制准入；同一会话最多一个 queued/running 任务，繁忙返回 409，容量不足返回 429。
3. 观察执行：状态为 queued → running → completed/failed/cancelled。持久化事件包括 run.queued、run.started、model.*、tool.*、run.cancel_requested 与终态事件；SSE 另发瞬态 `model.delta`。
4. 取消运行：queued 立即取消；running 先记录 cancel_requested，Worker 在心跳检查点取消本地等待。不能保证撤销外部服务已接收的请求或停止计费。
5. 断线重放：用 `Last-Event-ID` 或 `after` 读取持久化事件；最终完整答复始终在 `run.completed.data.output`，瞬态增量不参与游标。

## 验证方法
调用 `/api/v1/runs/{id}` 与事件接口核对终态和事件顺序；检查运行配置快照、Worker 租约和取消标记。公开 SSE 不暴露工具参数或密钥，只返回可见文本增量。

## 限制与风险
本样板取自仓库文档，只描述该提交可确认的行为；历史文档中的旧口令、已移除的启动演示数据和目标态规划不能当作当前事实。实际界面、字段与权限以部署版本和运行环境为准；高风险操作应保留人工确认与审计。持久化的是运行与事件，不是 LangGraph 节点检查点，进程崩溃后不从中间节点续跑；Worker 失联会把任务标为 worker_lost，不自动重跑。模型轮次、输出 token 与时间预算有效，但供应商 RPM/TPM、费用预算和自适应限流尚未实现。

## 依据与生效

- `docs/architecture/runtime.md`
- `docs/guides/execution-platform-examples.md`
- `docs/guides/open-platform.md#SSE 语义`
- `docs/architecture/overview.md`

- 生效：审核通过后由维护人填写；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
