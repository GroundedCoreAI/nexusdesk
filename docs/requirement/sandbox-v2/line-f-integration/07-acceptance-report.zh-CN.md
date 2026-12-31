# Sandbox v2 · Line F 集成与收尾验收报告

> 验收通过（受控范围收尾） · 2026-12-30 · [English](07-acceptance-report.md) · [验收方案](05-acceptance-plan.md) · [测试过程汇总报告](09-consolidated-process-report.md)

## 1. 验收结论

| 项目 | 内容 |
| :--- | :--- |
| **验收结论** | **通过（现有功能与业务主流程收尾验收通过，停止功能扩展）** |
| **验收人** | **JackChow** |
| **验收日期** | 2026-12-30 |
| **验收环境** | 129 应用服务器（`sbv2-live-1230-12`，Web/Workspace `1230-11`，PostgreSQL `0125_codex_phase_metrics`）+ 120 沙箱服务器（OpenSandbox `external` 模式，固定镜像 `sha256:134c0e48b37ad026aff4ecb063d109837929d073e8c5d763583c6569509e82a5`，单节点并发上限 `1`） |
| **基线参考** | 远端特性分支 `64e507ad` + 服务端实测版本 `sbv2-live-1230-12` |

## 2. 已验收范围与证据摘要

在当前受控/受信任业务范围内，Sandbox v2 核心业务主流程均已验证通过，无其他功能性或业务性阻塞问题：

1. **外部 OpenSandbox 连通与固定镜像准入**：129 通过私有 SSH/TLS 通道连接 120（`external` 模式），使用固定摘要镜像；129 侧无本地 Codex 回退路径及 Docker Socket 暴露。
2. **受控模型代理与 MCP 网关授权**：真实模型流式推理走受控代理，沙箱内无长期供应商密钥；MCP 写审批、参数绑定防重及执行中会话/账号吊销（`401 invalid_local_session` → `IAM_DENY`）已在 [测试过程汇总报告](09-consolidated-process-report.md) 验证。
3. **附件注入、办公交付与多目录项目恢复**：DB 与 MinIO/S3 附件按需注入、CSV 转 Excel 办公产物交付、跨实例产物复用以及多目录项目保存/恢复（`src/main.py`、`tests/main.py`）均已验证。
4. **交互控制、并发隔离与异常清理回执**：批准/拒绝/打断、同会话并发保护（`409 conversation_busy`）、跨会话审批隔离（`409 control_turn_closed` / `403`）、Workbench 阶段头（`X-Sandbox-Phase: 1`）、排队提示（`等待沙箱资源`）及 SSE 早断流后的清理回执（`39/39` 条运行均为 `cleanup=verified`、`phase=finished`，零残留占用）已在 [测试过程汇总报告](09-consolidated-process-report.md) 验证。
5. **可观测性与传输恢复**：Run Inspector 7 项耗时指标、`sandbox.audit` 脱敏运维摘要接口（`GET /observability/sandbox/{rid}`）及隔离传输中断清理演练（`qa/server_recovery.sh transport`）已在 [测试过程汇总报告](09-consolidated-process-report.md) 验证。

## 3. 后续专项收尾事项（已确认，单独跟踪）

除以下已确认并安排专项处理的收尾事项外，当前沙箱 v2 功能与业务无其他阻碍性问题：

1. **运维可观测性非阻塞微调**：明确区分终态凭证失效标记（`revoked=true`）与 `IAM_DENY`，以及在脱敏摘要中按需透出安全的超时错误码。
2. **代码合并与全量 CI 验证**：完成本地改动合入 `integration` 并通过 `push / PR` 跑通全量 CI。
3. **独立浏览器端到端验收**：完成独立测试人员在 129 控制台与工作台上的完整浏览器 E2E 签收。
4. **当前版本部署与回滚验证**：锁定 `sbv2-live-1230-12`（`0125_codex_phase_metrics`）的候选与回退镜像摘要，演练排空与回滚恢复（不自动回退数据库迁移）。
5. **保留安全与资源边界**：持续保留 120 单并发容量限制（`capacity = 1`）、CPU/RAM/PID 资源限制、默认拒绝出站（`egress`）与 `cleanup=verified` 异常清理机制；**保持不可信多租户执行、Phase 7 专业工具、Phase 8 预热池、原生持久化会话及多沙箱并发审批处于关闭状态**，后续有明确业务需求时再针对性扩展。
