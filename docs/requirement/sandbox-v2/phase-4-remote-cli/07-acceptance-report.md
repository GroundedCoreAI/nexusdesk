# Phase 4 · Codex CLI 沙箱内执行与启动观测 — 验收报告

> 状态：**有条件通过（本地 CLI 路径通过；P0-BLOCKER 与分项观测待补）**
> 创建：2026-12-27 · 依据：`05-acceptance-plan.md`（A1–A3、C1–C2）、`06-test-report.md`

## 1. 验收范围与责任

目标基线 `64e507ad` + 工作区改动。本地 Docker 验证覆盖沙箱内 Codex CLI 与子进程隔离；不包含真实模型首响、Run Inspector 分段指标及切换演练。

## 2. 验收环境

`nexusdesk-opensandbox-dev`（HTTPS 18443）、`nexusdesk-tools:d-local`、独立 PostgreSQL 17 测试库、SDK 1.3.1。

## 3. 功能验收记录

| # | 判定 | 执行记录与实际结果 | 证据 |
|---|---|---|---|
| A1 | 部分通过 / pending_env | 合成 CLI 回合与命令中断在沙箱内完成，宿主无 codex 进程；完整 Python 编辑+测试+Server 断连待真实服务器 | 06 §2–3；Phase 0 取消探针 |
| A2 | `pending_env` | 8 个 Skill ZIP 摘要一致，但远程摘要校验与缺二进制拒绝未执行 | Phase 1/5/7 镜像离线测试 |
| A3 | `pending_env` | 分段指标未采集；模型首响延迟、P50/P95 与无原始 prompt 事件需在 Run Inspector 核对 | 06 P4-IT-03 |

## 4. 硬门槛判定

| # | 判定 | 数据 / 证据 |
|---|---|---|
| C1 | 通过（本地范围） | 容器 user=ubuntu、privileged=false、cap_drop 8 项、pids 128、mem 1Gi、cpu 1、无 docker.sock、无管理密钥 env |
| C2 | `pending_env` | 禁用/回滚演练属阶段 9，本地未执行 |

## 5. 遗留问题清单

| # | 级别 | 问题 | owner | 期限 |
|---|---|---|---|---|
| L1 | **P0-BLOCKER** | ISS-01：试验脚本 `/workspace/trial.py` 权限拒绝 | 协议/QA 负责人 | 真实服务器部署前 |
| L2 | P2 | ISS-07：分段指标与实际模型首响未采集 | 运行时/观测负责人 | 真实服务器业务流程联调时 |

## 6. 结论

**结论：有条件通过（仅限本地 CLI 隔离与合成回合）。** L1 关闭前不得引用 `codex_trial.py` 结果作为验收证据；L2 需在真实服务器补测后放行完整阶段 4。

## Local retest addendum · 2026-12-27

ISS-01 and ISS-06 passed locally. ISS-07 has SDK timings only. Run Inspector and live model evidence are pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-01 and ISS-06 closed locally** (no local P0/P1 blocker): 63/63 synthetic CLI runs passed with verified cleanup; command interruption preserves the instance.
- **ISS-07 remains P2 partial**: SDK-level timing separation only; Run Inspector and live model first token pending real server.
- **Decision: local CLI path verified; full Phase 4 acceptance pending Run Inspector / live model evidence and dedicated Linux qualification.**

**2026-12-29 round 3:** 3/3 CLI profiles, receipt/interaction trials and 278 targeted tests re-passed; app image Codex binary removed. ISS-07 P2 and live Run Inspector evidence remain open.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server fixture approval, rejection, interruption and disconnect passed. Business CLI execution stays disabled.

**Independent QA verification · 2026-12-29 22:25:** local CLI fixtures and 278 targeted tests re-passed; 129 dispatch closed. **Full Phase 4 acceptance remains blocked** pending one real business Codex Run with Run Inspector timings (ISS-03 / ISS-07).

**Independent live business acceptance · 2026-12-30:** real scoped Codex business Runs passed with no local fallback. **Decision: QA business path passed;** ISS-07 P2 (Run Inspector / first-token timing) and independent browser UI walkthrough remain open.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` remote Codex 0.177.0 Runs passed on `sbv2-live-1230-08`, no local Codex fallback in either 129 app or local Quickstart; browser-side UI fixes verified by engineering Chromium. **Decision: QA business path passed; ISS-07 P2 and independent tester browser walkthrough remain open.**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** remote Codex Runs and cross-conversation concurrent queue passed with no local fallback. **Decision: QA remote CLI path passed; ISS-07 P2 and tester browser walkthrough remain open.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** remote Codex timing display verified in deployed console; no local fallback observed. **Decision: QA remote CLI path passed; P2 production SLO and tester browser walkthrough remain open.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** remote Codex phase display verified in deployed console and workbench; no local fallback observed. **Decision: QA remote CLI path passed; P2 production SLO and tester browser walkthrough remain open.**
