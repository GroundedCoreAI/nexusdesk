# Phase 0 · 远程执行协议验证 — 验收报告

> 状态：**不通过（本地 Docker 存在 P0-BLOCKER；专属 Linux 验收 pending_env）**
> 创建：2026-12-27 · 依据：`05-acceptance-plan.md`（A1–A3、C1–C2）、`06-test-report.md`

## 1. 验收范围与责任

基线 `64e507ad` + 工作区改动；本地 Docker Desktop 独立验证，不含专属 Linux 主机、真实模型凭证与独立评审。本记录是本地测试结论，不替代专属 Linux 验收或用户 UAT。

## 2. 验收环境

| 环境 | 配置 | 承担场景 |
|---|---|---|
| `nexusdesk-opensandbox-dev` | server/execd/egress 固定摘要；HTTPS 网关 18443；镜像 1554d0104e27 | A1–A2、C1–C2 的本地部分 |
| 本机 Python 3.12.13 / SDK 1.3.1 | 真实 SDK、零重试、私有 CA | 生命周期与隔离证据 |

## 3. 功能验收记录

| # | 判定 | 执行记录与实际结果 | 证据 |
|---|---|---|---|
| A1 | 部分通过 / pending_env | 管理密钥未进入容器 env，无 docker.sock，默认拒绝出站；真实模型代理端点与禁止对端路径尚未在专属 Linux 上核对 | 06 §2–3；隔离探针 |
| A2 | 部分通过 / pending_env | 合成夹具完成 Codex CLI `synthetic_turn` 与 stdio `initialized`；`commands.interrupt` 229 ms 终止并验证 destroy 404、无残留；专属 Linux 上的 `codex_trial.py` 因 ISS-01 阻塞 | 06 P0-IT-02；ISS-01 |
| A3 | `pending_env` | 仅本地 stdio 初始化成功；审批、打断、断线往返无远程双向通道证据，按设计保持关闭，未静默切换 CLI | 06 P0-IT-03 |

## 4. 硬门槛判定

| # | 判定 | 数据 / 证据 |
|---|---|---|
| C1 | 通过（本地范围） | 所有探针使用独立 correlation_id，创建后核对分页归属，销毁后 404 且列表为空；无 sentinel 被误删 |
| C2 | 通过（本地范围） | 仅销毁自有实例；测试未变更镜像 pin；未启用不支持的双向协议 |

## 5. 遗留问题清单

| # | 级别 | 问题 | owner | 期限 |
|---|---|---|---|---|
| L1 | **P0-BLOCKER** | ISS-01：`codex_trial.py` 写入 `/workspace/trial.py` 权限拒绝，阻塞专属 Linux 单一试验 | 协议/QA 负责人 | 真实服务器部署前必须修复 |
| L2 | P0-BLOCKER | A3 远程双向通道未验证；不得作为可用能力放行 | 交互协议负责人 | 阶段 6 放行前 |
| L3 | P2 | ISS-06：区分 `Sandbox.kill()` 与 `commands.interrupt()` 语义 | SDK 使用方 | 纳入调用规范 |

## 6. 结论

**结论：不通过（本地协议基础路径通过，存在 P0-BLOCKER 与 pending_env）。** 修复 L1 后重跑专属 Linux 试验；L2 未关闭前双向能力保持关闭，不得进入阶段 6 生产启用。

## Local retest addendum · 2026-12-27

ISS-01 fixed in 60 Desktop samples. ISS-06 command interruption preserved the instance. Synthetic controls passed. Dedicated qualification remains open. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-01 closed locally** (P0-BLOCKER removed for local Docker): `desktop_trial.py` 3/3 profiles and 60/60 samples completed with verified cleanup; shared fixture uses `/workspace/project/trial.py`.
- **ISS-06 closed**: `commands.interrupt` verified in `receipt_trial.py` (277 ms, instance preserved).
- **Remaining P0-BLOCKER**: dedicated Linux qualification with a published workload digest; remote duplex approval/interrupt/disconnect over a real relay (A3) still not qualified.
- **Decision: local blockers cleared; formal Phase 0 acceptance still pending dedicated Linux evidence.**

**2026-12-29 round 3:** all local protocol probes re-passed (3/3 desktop_trial, receipt local_pass, interaction 6/6, 278 targeted tests). No new local P0; dedicated Linux qualification with published workload digest and remote duplex relay remain **P0-BLOCKER (pending_env)**.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Six synthetic server scenarios passed. Dedicated business qualification remains pending.

**Independent QA verification · 2026-12-29 22:25:** local protocol trials re-passed (3/3 + receipt local_pass + interaction 6/6); 129 account/file/gateway isolation verified; ISS-12 targeted fix confirmed. **No new local P0**; dedicated business Codex qualification (ISS-03) remains **P0-BLOCKER** and dispatch stays closed.

**Independent live business acceptance · 2026-12-30:** all five QA focus areas passed over real business APIs on 129/120 (Excel V1→V2 with SUM 25 and chart; approve/reload/deny/interrupt; source continuity across instances; cross-account isolation). **Decision: QA business flow passed.** Browser-side UI walkthrough, production release sign-off, full CI and 120 disk quota for untrusted execution remain separate gates.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` API trials and local protocol probes passed; reported UI/approval/event-stream fixes verified via engineering Chromium (`09-consolidated-process-report.md`). **Decision: QA scope passed; formal Phase 0 acceptance still pending independent Linux qualification and release sign-off (P0-BLOCKER), full CI green (P1).**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** `default` real-business API acceptance passed across all 8 enabled areas with 0 non-terminal runs. **Decision: QA functional acceptance passed; formal Phase 0 release qualification remains P0-BLOCKER (ISS-03 residual / ISS-09), full CI P1.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** all five focused areas passed on `default` with 0 non-terminal runs. **Decision unchanged: QA focused acceptance passed; formal release qualification remains P0-BLOCKER (ISS-03 residual / ISS-09), full CI P1.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** all four focused areas passed on `default` with business Codex enabled; no new protocol defect; 0 running/queued runs. **Decision unchanged: QA focused acceptance passed; formal release qualification remains P0-BLOCKER (ISS-03 residual / ISS-09), full CI P1.**
