# Phase 8 · 启动优化与可选空白预热池 — 测试报告

> 状态：本地单次基准已采集；P50/P95 与预热池冲突演练 `pending_env`，无阻塞缺陷
> 创建：2026-12-27 · 依据：`04-test-plan.md`（P8-UT/IT/CM）、`02-requirements.md`

## 1. 测试范围与环境

本地 Docker Desktop、`nexusdesk-opensandbox-dev`、镜像 `1554d0104e27` 已缓存、零排队、输入只有 2.7 KiB 合成夹具。默认策略为 Quickstart 零空闲实例，未启用预热池。

## 2. 执行总览

| 指标（单次样本） | 实测值 |
|---|---|
| Sandbox.create（含健康检查） | 1729 ms |
| inspect / metadata 分页 list | 5 ms / 6 ms |
| 文件写入 `/workspace/project/trial.py` | 7 ms |
| 合成 Codex CLI + stdio 夹具执行 | 872 ms |
| 默认拒绝出站探测 | 261 ms |
| destroy + 404 核对 | 320 ms |
| 端到端探针总耗时 | 3213 ms |

磁盘镜像已缓存条件下，分配至输入就绪约 1736 ms，低于架构中 10 s 就绪目标的单次观测值；但**样本数为 1，不能据此声称 P95 ≤ 10 s**。

## 3. 用例逐条结果

| 编号 | 场景 | 结果 | 证据 |
|---|---|---|---|
| P8-UT-01 | 重叠区间分离与就绪时间定义 | 通过（离线覆盖） | SDK/平台时序相关单元测试包含在 266 passed |
| P8-UT-02 | 摘要不符或 TTL 不足的空白实例丢弃 | `pending_env` | 预热池未启用（默认零空闲） |
| P8-UT-03 | 空/不可用/不确定领取结果区分 | `pending_env` | 多 Worker 共享领取状态未演练 |
| P8-IT-01 | 缓存小输入/大文件/延迟模型对比 | `pending_env` | 仅采集缓存小输入单次样本；大文件与模型延迟样本待真实服务器 |
| P8-IT-02 | 空白实例独占领取与用完销毁 | `pending_env` | 零预热策略下无候选实例 |
| P8-IT-03 | 未命中、排队取消、状态存储丢失、领取回执丢失 | `pending_env` | 需双 Worker 与故障注入环境 |
| P8-CM-01 | 空闲/已领取/排空/未知实例与预算对账 | 部分通过 | 本地每个探针结束后 API 列表为空、无残留容器；预热池预算未启用 |
| P8-CM-02 | 最大空闲设为 0 并保留按需创建 | 通过（本地范围） | 默认零空闲；按需新建实测成功并回收 |

## 4. 问题与阻塞等级

| # | 级别 | 问题 | 影响与处置 |
|---|---|---|---|
| ISS-05 | P2 | P50/P95 未测量（单样本 3213 ms），不同文件大小与模型延迟维度缺失 | 优化目标不作上线门槛；真实服务器业务流程中按镜像缓存/预热命中/文件大小采集分段指标 |
| ISS-08 | P2 | 可选空白预热池及其多 Worker 原子领取未实现/未演练 | 按路线图保持关闭；无收益时维持零预热，不构成本地发布阻塞 |

## 5. 结论

本地 Docker 验证了缓存镜像下按需创建路径可用且耗时处于目标量级，零空闲策略与清理对账成立。P50/P95 与预热池不声称通过；按设计保持零预热，真实服务器阶段再测瓶颈。

## Local retest addendum · 2026-12-27

ISS-05 now has 60 samples in three profiles. ISS-08 remains at zero idle. These measurements do not qualify a production pool. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

Independently reproduced `desktop_trial.py --samples 20` (60 fresh instances, 60/60 completed with `synthetic_turn`, `initialized`, `sdk_404_pending_observer`; nearest-rank P50/P95 ms):

| Profile | Allocation | Staging | Ready | Synthetic first response | Total |
|---|---:|---:|---:|---:|---:|
| 1 KiB | 1896 / 1921 | 18 / 20 | 2042 / 2070 | 39 / 45 | 2784 / 2807 |
| 2 MiB | 1896 / 1908 | 43 / 48 | 2064 / 2079 | 39 / 42 | 2803 / 2822 |
| 1 KiB + 500 ms delay | 1891 / 1919 | 19 / 22 | 2037 / 2064 | 541 / 544 | 3285 / 3316 |

| ID | Status | Blocking level |
|---|---|---|
| ISS-05 | **Measured, closed locally** | P2 → none (local cached-image ready P95 2079 ms < 10 s target; remeasure on intended execution nodes) |
| ISS-08 | **Deliberately off** | P2 (zero idle; no prewarm pool justified by local benchmark) |
| Queue / two-worker claims | Open | P1 `pending_env` for standby pool opt-in |

No application queue was involved; model latency affects only the synthetic response/total columns, not readiness.

## Independent retest · 2026-12-29 (round 3)

`desktop_trial.py --samples 1` re-passed all 3 profiles (small 2684 ms, large 2841 ms, delay 3298 ms total on single samples), consistent with the 2026-12-27 60-sample distribution. ISS-05 remains closed locally; ISS-08 remains off by design; execution-node timing and Run Inspector segmentation remain `pending_env` (**P2**).


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server diagnostics used a pinned image. No server latency distribution or Run Inspector timing claim is made.

## Independent QA verification · 2026-12-29 22:25

Local `desktop_trial --samples 1` re-passed all 3 cached-image profiles with zero idle instances; no server latency distribution or Run Inspector segmentation was measured on 129/120, and no standby pool was enabled. **ISS-05 closed locally; ISS-08 off by design; server latency distribution remains P2 pending_env under business dispatch.**

**[Server timing follow-up](../line-f-integration/09-consolidated-process-report.md#phase-8-server-samples)** — 60 synthetic turns completed. Total p95 was 4058 ms for 1 KiB and 9261 ms for 2 MiB. Business first token and Run Inspector remain unmeasured.

## Independent live business acceptance · 2026-12-30

Live QA business Runs completed on `sbv2-live-1230-07` (Excel V1/V2, approval/deny/cancel, source continuity) with no standby pool enabled (zero idle). Per-sample wall times from the QA scripts are not a P50/P95 distribution; Run Inspector segmentation and business first-token percentiles remain **P2 pending measurement**.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace 5 Runs passed on `sbv2-live-1230-08` with zero idle instances; local `desktop_trial` 3/3 passed. Engineering `09-consolidated-process-report.md` reports 25 mixed business runs (P50/P95 ms: reservation→command 3142/3832, reservation→turn start 6432/9600, turn start→first agent item 4494/11700, accepted→finished 17986/27733), explicitly not a production SLO. **ISS-07 / ISS-08 P2 unchanged**: true provider first-token metrics, Run Inspector instrumentation and standby pool remain open.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** 13 real QA business Runs passed with zero idle standby instances; per-run queued→started→completed timelines observed. **ISS-07 / ISS-08 P2 unchanged**: true provider first-token metrics, Run Inspector instrumentation and production P50/P95 SLO remain open.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** Run Inspector displayed seven integer phase timings in the deployed console matching the API (`7d5274bf…`: queue 4, allocation 3111, input 1071, engine 153, first_delta 1430, first_text 618, run_first_text 11995); unmeasured phases omitted on revoked run `772c6a64…`. **ISS-07 / ISS-08 P2 unchanged:** two QA samples, no production P50/P95, standby zero.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** timing allowlist enforced in ops summary (7 integer keys) and rendered in 沙箱运维/Run Inspector; queued runs recorded `queue_ms` 10490 and 53285, waiting run had `timing_ms={}`, holder expiry `error_code=other` (filtered). **ISS-07 / ISS-08 P2 unchanged:** no production P50/P95, standby zero.
