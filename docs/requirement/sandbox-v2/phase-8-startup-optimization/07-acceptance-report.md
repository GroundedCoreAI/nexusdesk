# Phase 8 · 启动优化与可选空白预热池 — 验收报告

> 状态：**有条件通过（按需创建路径通过；预热池与 P95 测量 pending_env）**
> 创建：2026-12-27 · 依据：`05-acceptance-plan.md`（A1–A3、C1–C2）、`06-test-report.md`

## 1. 验收范围与责任

目标基线 `64e507ad` + 工作区改动。本地 Docker 仅验证零预热按需创建；不声称 P95 达标或预热池可用。

## 2. 验收环境

`nexusdesk-opensandbox-dev`、镜像 `1554d0104e27` 缓存命中、零排队、小输入（2.7 KiB）。

## 3. 功能验收记录

| # | 判定 | 执行记录与实际结果 | 证据 |
|---|---|---|---|
| A1 | `pending_env` | 仅缓存小输入单次样本（create 1729 ms、stage 7 ms、总 3213 ms），未形成可解释的 P50/P95 分布；Quickstart 保持零空闲 | 06 §2 |
| A2 | `pending_env` | 预热池未启用，无空白候选实例领取与销毁证据 | 06 P8-IT-02 |
| A3 | `pending_env` | 领取不明/状态存储丢失/排队取消未演练 | 06 P8-IT-03 |

## 4. 硬门槛判定

| # | 判定 | 数据 / 证据 |
|---|---|---|
| C1 | 部分通过 | 本地按需实例全部经销毁并验证 404、列表为空；预热池预算对账不适用 |
| C2 | 通过（本地范围） | 最大空闲为 0；按需 OpenSandbox 创建与回收正常 |

## 5. 遗留问题清单

| # | 级别 | 问题 | owner | 期限 |
|---|---|---|---|---|
| L1 | P2 | ISS-05：P50/P95 及多维度样本未采集 | 性能/观测负责人 | 真实服务器联调 |
| L2 | P2 | ISS-08：可选空白预热池未启用 | 运行时负责人 | 确认创建为主要瓶颈后再评估 |

## 6. 结论

**结论：有条件通过（默认零预热按需路径）。** 该阶段为 P1 优化项，性能目标非上线门禁；未启用预热池前不声明预热相关 A/C 通过。

## Local retest addendum · 2026-12-27

ISS-05 now has 60 samples in three profiles. ISS-08 remains at zero idle. These measurements do not qualify a production pool. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-05 closed locally**: 60/60 samples reproduced; ready P95 2070/2079/2064 ms across the three profiles (all < 10 s target on cached image, zero queue), with staging and synthetic-first-response separated.
- **ISS-08 remains off by design** (P2): zero idle instances; no production prewarm claim.
- **Decision: local on-demand timing verified; production timing and standby pool remain pending execution-node measurements.**

**2026-12-29 round 3:** 3/3 profile samples re-passed and match the previous 60-sample baseline; no new timing blocker.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server diagnostics used a pinned image. No server latency distribution or Run Inspector timing claim is made.

**Independent QA verification · 2026-12-29 22:25:** local 3-profile on-demand timing reproduced; zero idle. **Decision unchanged: production timing and standby pool remain pending execution-node measurements (P2).**

**[Server timing follow-up](../line-f-integration/09-consolidated-process-report.md#phase-8-server-samples)** — 60 synthetic turns completed. Total p95 was 4058 ms for 1 KiB and 9261 ms for 2 MiB. Business first token and Run Inspector remain unmeasured.

**Independent live business acceptance · 2026-12-30:** real QA business Runs passed with zero idle instances; no P50/P95 or Run Inspector claim is made (P2 remains open).

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` QA runs passed with zero idle; engineering 25-run mixed percentiles are diagnostic only, not an SLO. **Decision unchanged: ISS-07 / ISS-08 P2 remain open** for true provider first-token metrics, Run Inspector and standby pool.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** 13 real QA business Runs passed with zero idle instances; queued→started→completed timelines observed. **Decision unchanged: ISS-07 / ISS-08 P2 remain open** for production timing SLO and Run Inspector.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** Run Inspector timing display passed against sampled runs with zero idle instances. **Decision unchanged: ISS-07 / ISS-08 P2 remain open** for production timing SLO.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** phase/timing display and queue attribution passed against sampled runs with zero idle instances. **Decision unchanged: ISS-07 / ISS-08 P2 remain open** for production timing SLO.
