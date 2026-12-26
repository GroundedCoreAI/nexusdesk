# NexusDesk Codex App Server · P3 交接

P3.6 管理端配置联调已通过。P3.7 已完成团队准入联调和受限供应商验证。真实网关直连、业务灰度和发布评审待完成，生产保持锁定。

## 接手先看

- 当前默认走 CLI。仅在隔离开发环境运行 `python -m alembic upgrade head`，确认版本为 `0118_avatar_controls_merge`。按 `backend/.env.example` 给 API 和 Worker 配置同一 Codex 0.177.0、可信租户和验证租户。仅 development 环境下两个租户名单的交集可用，所有在线 Worker 均需通过探测。

## 已落地

| 阶段 | 主要实现与入口 |
| --- | --- |
| P3.1～3.3 | Host 双向 stdio、JSON-RPC、事件映射、实时预览、取消和 Workspace 聚合。见 `backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_adapter.py` 和 `applications/customer_service/trace_stream.py` |
| P3.4 | `agent_runtime/controls.py`、`codex/interactions.py`、`runtime_routes.py`、Workspace 的 `ExecutionControls.tsx`。支持查询交互、一次审批、回答、追加指令和取消。指令绑定 Run、租约代次、轮次和幂等键。仅允许当前工作目录的 pwd 或 ls 申请一次批准，拒绝写文件、网络授权及秘密问题 |
| P3.5 | 恢复原线程，复用会话所有权、并发互斥和私有存储。App Server 会话闲置 24 小时后拒绝恢复。每轮重建工作目录，只重新准备授权输入，未实现任意旧工作区文件恢复 |
| P3.6 | 管理端 `ExecutionConfigSection.tsx` 和四语文案，提供协议、审批、交互、会话模式和超时配置。后端 `worker_probe.py` 与 `api/routes.py` 控制可见性及发布 |
| P3.7 | 团队发现、健康检查、派单和续作使用同一套协议准入检查。已验证真实响应流和原线程恢复，尚未放行生产 |

## P3.7 验收记录

扩展后端回归 178 项通过，另行复测包含撤权断言的 3 个 App Server 团队场景，全部通过。管理端构建、四语检查、架构检查及 Ruff 通过。

- 系统助手可以发现 App Server 团队。按协议检查适配器注册及 Worker 心跳，批量诊断时每种协议只查一次 Worker。开发租户撤销信任后，搜索隐藏相关员工和团队，已有 ID 无法绕过派单检查。单人、串行和并行派单测试使用模拟执行结果。混合版本测试使用隔离 PostgreSQL 中的探测记录。
- 本次固定测试请求共 3 次。第一次直接验证 DeepSeek Responses 返回 HTTP 200 和预期文本。随后在隔离 Linux 环境，通过本地中继将两次固定提示的真实 SSE 响应交给 Codex 0.177.0，首轮输出匹配，第二轮新进程成功恢复原线程并生成新存储记录。两次从发起上游请求到收到首块数据分别为 569 ms、257 ms。样本仅供连通性验证，不能推断服务等级或用户首字延迟。
- 中继替换了上行请求体，没有转发业务输入、历史记录或工具定义。因此仍需验证网关实际请求兼容性、上下文连续性及工具调用。不得在 CI 自动重复调用付费模型。
- 复测入口为 `tests/test_codex_admin.py`、`tests/test_pa_delegation.py`、`tests/test_agent_workspace.py::test_ai_team_persists_members_and_dispatches_to_current_executor`、`tests/test_runtime_worker_probes.py`、`tests/test_codex_availability_reason.py`、`tests/agent_execution/test_codex*.py` 和 `tests/test_trace_stream.py`。运行前准备下文列出的测试环境变量。

## 上线前待办

1. 获得新的调用授权后，在独立验证租户走实际网关和执行凭据链路，联跑 API、Worker、Workspace。检查子员工审批、断线重连、租约接管、重复响应和主 Agent 上下文隔离。
2. 记录首事件延迟、错误率、线程恢复、取消后的残留进程和审批审计。发现跨租户可见、越权执行、旧轮次审批生效或进程未清理时立即停止试点。生产启用须单独评审和修改开发环境门禁。
3. 回退演练时停止新派单，等在途任务结束或取消，恢复 CLI 配置并重新发布，清空 `AGENT_CODEX_VALIDATION_TENANTS` 后重启 API 和 Worker。为 CLI 新建会话，保留原有绑定与审计。生产放行另行评审。

## P3.6 联调记录

- Playwright 通过本地 Vite、FastAPI 和隔离 PostgreSQL 创建员工。验证 App Server 经 ReAct 切回 CLI 时清除旧审批策略，以及 App Server 版本固定、会话、交互、超时、保存重载、发布、切回 CLI 和两个历史版本互相回退。历史版本切换不改草稿。
- 测试使用真实 Codex 0.177.0 可执行文件进行能力探测。模型网关使用测试凭据，没有向外部模型发送请求。通过插入旧版本探测记录模拟混合 Worker。旧 Worker 在线时禁止回退到 App Server，返回 409 并保留发布版本，CLI 可回退。旧心跳过期后恢复可用。
- 后端在专用测试库运行 `python -m pytest tests/test_codex_admin.py -q`。前端仅对隔离环境运行，设置 `E2E_BASE_URL` 指向 127.0.0.1 上的管理端，`ND_CODEX_TEST_TOKEN` 为测试管理员令牌，`ND_CODEX_TEST_PROFILE` 为唯一可用、已发布 v1 且支持工具调用的 Chat 方案 ID。在 frontend 目录执行 `npm run test:e2e -- codex-app-server.spec.ts --trace=off`。测试会创建员工和发布版本，结束后销毁测试库。

## 前期验证记录

- 隔离 Linux + PostgreSQL 中下列后端集合连续三轮各 134 项通过。之后又增强了真实进程测试，在模型响应前经数据库发送 steer，收到确认后中断。增强后的真实进程子集另跑 3 项通过，尚未重跑整套三轮。
- Workspace 构建和 `assistant.spec.ts` 15 项通过，含 390 与 1440 像素。管理端类型检查、构建及四语 5301 条文案检查通过。开发过程中架构检查、Ruff 与差异检查通过，交接后请对最终版本复跑。
- 从 backend 目录运行。需可创建临时数据库的 TEST_DATABASE_URL，以及指向 Linux Codex 0.177.0 的 NEXUSDESK_TEST_CODEX_BIN。检查输出，避免把跳过的用例计为通过。

```sh
python -m pytest -q --tb=short tests/agent_execution/test_codex*.py tests/test_trace_stream.py tests/test_pa_delegation.py::test_turn_controls tests/test_execution_fencing.py::test_native_session_binding_is_committed_by_current_run_owner
python -m pytest -q tests/test_runtime_worker_probes.py tests/test_pa_delegation.py
```

第二行是建议补跑的扩展回归。第一行的三轮结果不包含整套扩展回归。
