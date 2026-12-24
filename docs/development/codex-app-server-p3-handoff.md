# NexusDesk Codex App Server · P3 交接

截至本次交接，按开发与验证工作量粗估完成约 80%。剩余约 20% 集中在入口一致性、端到端验证和灰度验收。生产仍锁定，放行时间取决于真实环境和发布负责人。

## 接手先看

- 本地工作树为 `D:\deepseek-code\nexusdesk-codex-app-server`，分支为 `feat/codex-app-server`，HEAD 为 `8679f360`。P3.1～P3.7 改动尚未提交、推送或合并。仅从远程拉取分支拿不到这些改动。
- 先运行 `git status -sb` 和 `git ls-files --others --exclude-standard`。新增的适配器、迁移、控件和测试尚未跟踪，单独保存 `git diff` 会漏文件。请保留整个工作树。
- 当前默认走 CLI。仅在隔离开发环境运行 `python -m alembic upgrade head`，确认版本为 `0117_runtime_controls`。按 `backend/.env.example` 给 API 和 Worker 配置同一 Codex 0.177.0、可信租户和验证租户。仅 development 环境下两个租户名单的交集可用，所有在线 Worker 均需通过探测。

## 已落地

| 阶段 | 主要实现与入口 |
| --- | --- |
| P3.1～3.3 | Host 双向 stdio、JSON-RPC、事件映射、实时预览、取消和 Workspace 聚合。见 `backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_adapter.py` 和 `applications/customer_service/trace_stream.py` |
| P3.4 | `agent_runtime/controls.py`、`codex/interactions.py`、`runtime_routes.py`、Workspace 的 `ExecutionControls.tsx`。支持查询交互、一次审批、回答、追加指令和取消。指令绑定 Run、租约代次、轮次和幂等键。仅允许当前工作目录的 pwd 或 ls 申请一次批准，拒绝写文件、网络授权及秘密问题 |
| P3.5 | 恢复原线程，复用会话所有权、并发互斥和私有存储。App Server 会话闲置 24 小时后拒绝恢复。每轮重建工作目录，只重新准备授权输入，未实现任意旧工作区文件恢复 |
| P3.6 | 管理端 `ExecutionConfigSection.tsx` 和四语文案，提供协议、审批、交互、会话模式和超时配置。后端 `worker_probe.py` 与 `api/routes.py` 控制可见性及发布 |
| P3.7 | 已完成本地回归和开发门禁。未接真实供应商，未做生产灰度或放行 |

## 建议按顺序收尾

1. 补齐团队发现及健康检查。检查 `business_capabilities/agent_config/global_resources.py` 的两处 CLI 筛选和 `applications/platform_runtime/team_health.py` 的 CLI 注册判断。确保与团队调度、租户名单及 Worker 就绪状态一致。验证撤销资格后不会继续派单。
2. 补管理端浏览器测试。覆盖白名单内外、混合版本 Worker、协议切换保存后重载、发布和回退 CLI。联跑真实 API、Worker、Workspace，验证子员工审批、超时、断线重连、租约接管和重复响应。检查主 Agent 上下文只收到结果。
3. 在独立验证租户使用已授权的真实模型服务，记录首事件延迟、失败率、恢复成功率、取消后残留进程、审批审计和跨租户隔离。真实 Codex 进程联测目前使用本地模拟 Responses 服务，审批和问答主要依赖模拟 RPC。
4. 回退演练时停止新派单，等在途任务结束或取消，恢复 CLI 配置并重新发布，清空 `AGENT_CODEX_VALIDATION_TENANTS` 后重启 API 和 Worker。为 CLI 新建会话，保留原有绑定与审计。生产放行另行评审。
5. 最终复跑下列检查，审阅未跟踪文件后再按仓库规范提交。P3 尚未获推送或合并指令。

## 验证记录

- 隔离 Linux + PostgreSQL 中下列后端集合连续三轮各 134 项通过。之后又增强了真实进程测试，在模型响应前经数据库发送 steer，收到确认后中断。增强后的真实进程子集另跑 3 项通过，尚未重跑整套三轮。
- Workspace 构建和 `assistant.spec.ts` 15 项通过，含 390 与 1440 像素。管理端类型检查、构建及四语 5301 条文案检查通过。开发过程中架构检查、Ruff 与差异检查通过，交接后请对最终版本复跑。
- 从 backend 目录运行。需可创建临时数据库的 TEST_DATABASE_URL，以及指向 Linux Codex 0.177.0 的 NEXUSDESK_TEST_CODEX_BIN。检查输出，避免把跳过的用例计为通过。

```sh
python -m pytest -q --tb=short tests/agent_execution/test_codex*.py tests/test_trace_stream.py tests/test_pa_delegation.py::test_turn_controls tests/test_execution_fencing.py::test_native_session_binding_is_committed_by_current_run_owner
python -m pytest -q tests/test_runtime_worker_probes.py tests/test_pa_delegation.py
```

第二行是建议补跑的扩展回归。第一行的三轮结果不包含整套扩展回归。
