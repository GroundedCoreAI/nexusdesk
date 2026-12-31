# Phase 9 · 生产切换、回滚与旧链路退出 — 验收报告

> 状态：**不通过（生产切换/回滚演练 pending_env，存在 P0-BLOCKER）**
> 创建：2026-12-27 · 依据：`05-acceptance-plan.md`（A1–A3、C1–C2）、`06-test-report.md`

## 1. 验收范围与责任

目标基线 `64e507ad` + 工作区改动。本地 Docker 仅作静态与隔离核对，不包含类生产双机、真实模型与生产流量；本记录不构成生产切换或不可信多租户放行。

## 2. 验收环境

| 环境 | 配置 | 承担场景 |
|---|---|---|
| 保留 Quickstart 46437 | `AGENT_EXECUTION_SANDBOX_PROVIDER=local`，0124 迁移头，应用镜像无 codex | A1 静态部分、C1 部分 |
| `nexusdesk-opensandbox-dev` | 独立 Compose 项目、固定摘要、HTTPS 18443 | 清理与隔离核对 |
| 独立 PostgreSQL 17 测试库 | `0124_codex_artifacts` | 后端回归 |

## 3. 功能验收记录

| # | 判定 | 执行记录与实际结果 | 证据 |
|---|---|---|---|
| A1 | 部分通过 / pending_env | 应用镜像无 codex 二进制，独立服务与保留应用可并存；断开 OpenSandbox 后 ReAct 行为未演练 | 06 P9-IT-01 |
| A2 | `pending_env` | 前向/回滚与未确认 destroy 演练未执行 | 06 P9-IT-02 |
| A3 | 通过（本地回归） | 离线计算、模拟、回放测试零真实沙箱调用；受控批次与撤权演练待真实服务器 | 06 P9-IT-03 |

## 4. 硬门槛判定

| # | 判定 | 数据 / 证据 |
|---|---|---|
| C1 | 部分通过 | 本地容器资源/出站限制与无管理密钥已核对；宿主进程清单与独立回滚未演练 |
| C2 | `pending_env` | 冻结、排空、隔离未知占用、撤销临时权限需在真实服务器演练 |

## 5. 遗留问题清单

| # | 级别 | 问题 | owner | 期限 |
|---|---|---|---|---|
| L1 | **P0-BLOCKER** | ISS-03：远程路由依赖能力（模型代理、MCP sidecar、双向协议、跨实例恢复）未完成真实服务器验证 | 平台负责人 | 切换前 |
| L2 | **P0-BLOCKER** | ISS-09：在途排空、损失回执与回滚演练缺失 | 运维/发布负责人 | 切换前 |
| L3 | P0-BLOCKER（关联） | ISS-01：Phase 0 试验脚本权限问题 | 协议/QA 负责人 | 切换前 |

## 6. 结论

**结论：不通过（本地静态核对通过，生产切换条件未满足）。** 下一步在真实服务器完成沙箱业务流程测试、阶段 0/3/6 远程证据与阶段 9 切换演练，并形成独立放行记录前，生产路由保持关闭。

## Local retest addendum · 2026-12-27

ISS-01 fixed. Correction for P9-IT-01: the retained app includes Codex 0.177.0 outside PATH. ISS-03 and ISS-09 remain open. Local drain regression passed without a live rollback pair. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-01 closed locally**; local backend/QA/image suites all passed with zero skips.
- **ISS-11 (P9-IT-01) confirmed P0-BLOCKER**: app image still ships `codex-cli 0.177.0` at `/opt/nexusdesk/codex/bin/codex`; PATH-only checks must not be used to claim remote-only execution.
- **ISS-03 and ISS-09 remain P0-BLOCKER** for live enforcement and production-like rollback/drain rehearsal.
- **Decision: unchanged — production cutover not approved; no rollout until P9-IT-01, ISS-03 and ISS-09 are closed with independent sign-off.**

**2026-12-29 round 3:** **ISS-11 (P9-IT-01 static) closed** — app image no longer contains a Codex binary at PATH or `/opt/nexusdesk/codex/bin/codex`; all local sandbox trials re-passed. New **ISS-12 P1**: full backend suite has 21 persistent regressions on a fresh DB from the latest deployment/runtime-composition changes; fix before release CI. **ISS-03 and ISS-09 remain P0-BLOCKER** (real-server reverse path, XFS/disk quota, trusted input staging, live provider/MCP authorization and rollback rehearsal). **Production cutover still not approved.**


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The v1 CPU check and 120 to 129 TLS path passed. ISS-12 targeted regressions passed pending full CI. Disk isolation, ISS-03 and ISS-09 still block cutover.

**Independent QA verification · 2026-12-29 22:25:** 129 account permissions, MinIO/file isolation and local sandbox protocol all verified; ISS-11 closed and ISS-12 targeted regressions fixed. **Decision: cutover still not approved.** Remaining gates: 120 disk quota (paused), ISS-03 (live business Codex Run / MCP / workbench / worker takeover), ISS-09 (drain + rollback rehearsal), and full CI confirmation of ISS-12 (P1). Business Codex dispatch stays disabled.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — The isolated drain cancelled running and queued reservations with verified cleanup. A release rollback and live in-flight model cancellation remain open.

**Independent live business acceptance · 2026-12-30:** all five scoped QA focus areas passed on `sbv2-live-1230-07` via real business APIs; QA drained rollback was performed per `09-consolidated-process-report.md`. **Decision: QA business acceptance passed; production cutover still not approved.** Remaining gates: independent browser UI walkthrough (P1), full CI green (P1), production-grade fault recovery / independent release sign-off and 120 disk quota for untrusted execution (**P0-BLOCKER, ISS-09**).

**Independent QA verification · 2026-12-30 11:00 (round 6 · `default` / `sbv2-ui-1230-1033` / `sbv2-live-1230-08`):** 7 reported fixes verified through engineering Chromium + independent API trials (CSV auto-parse, reload-persisted approval, event-stream recovery, deny without `engine_unavailable`, MCP table-read guidance, 21 isolated DB cases, isolated SIGKILL/drain); 0 outstanding cleanup; frontend 43 passed, local Quickstart healthy. Independent full backend suite on fresh DB: 3782 passed / 19 failed / 17 skipped — 13 order/state-dependent pass isolated, 6 macOS-only host-process/cgroup `pending_env`. **Decision: default-workspace QA business retest passed; production cutover still not approved.** Remaining blockers: ISS-03 residual capability boundaries, ISS-09 production-grade fault recovery / independent release sign-off and 120 ext4 quota paused (**P0-BLOCKER**), full CI green and tester-driven browser UI walkthrough (**P1**).

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas · `default`):** all 8 enabled feature areas passed via real business APIs; 0 non-terminal runs in `default` and `sandbox-test`. **Decision: QA functional acceptance of enabled scope passed; production cutover still not approved.** Remaining blockers unchanged: ISS-03 residual capability boundaries, ISS-09 production-grade fault recovery / independent release sign-off and 120 ext4 quota (**P0-BLOCKER**), full CI green and tester-driven browser UI walkthrough (**P1**).

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** all five focused areas passed via public API and deployed console; 0 non-terminal runs. **Decision: QA focused acceptance passed; production cutover still not approved.** Remaining blockers unchanged: ISS-03 residual, ISS-09 production-grade fault recovery / independent release sign-off and 120 ext4 quota (**P0-BLOCKER**), full CI green and tester-driven browser UI walkthrough (**P1**).

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** all four focused areas passed via public API, deployed console and workbench; 0 non-terminal runs; engineering two-host transport check not independently repeatable without SSH. **Decision: QA focused acceptance passed; production cutover still not approved.** Remaining blockers unchanged: ISS-03 residual, ISS-09 production-grade fault recovery / independent release sign-off and 120 ext4 quota (**P0-BLOCKER**), full CI green and tester-driven browser UI walkthrough (**P1**).
