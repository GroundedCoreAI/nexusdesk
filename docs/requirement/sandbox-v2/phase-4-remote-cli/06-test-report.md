# Phase 4 · Codex CLI 沙箱内执行与启动观测 — 测试报告

> 状态：本地 Docker 核心 CLI 路径已验证；存在 1 项 P0-BLOCKER（试验脚本路径）与 Run Inspector 分项观测 `pending_env`
> 创建：2026-12-27 · 依据：`04-test-plan.md`（P4-UT/IT/CM）、`02-requirements.md`

## 1. 测试范围与环境

与 Phase 0 本地 Docker 环境一致：`nexusdesk-opensandbox-dev`、镜像 `nexusdesk-tools:d-local`（`1554d0104e27`，Codex CLI 0.177.0）、SDK 1.3.1、合成 Responses API 夹具。后端相关回归套件在独立 PostgreSQL 17（迁移至 `0124_codex_artifacts`）执行。

## 2. 执行总览

| 项 | 结果 | 证据 |
|---|---|---|
| Agent Execution / Codex 回归套件 | 266 passed, 1 skipped（仅 `moto` 缺失） | 阶段计划全部回归文件 + 新沙箱套件 |
| 真实 SDK 合成 CLI 夹具 | `stdio_initialized` 与 `synthetic_turn` 均为 true，exit 0、stderr 空 | `/tmp/nexusdesk_local_probe.py` |
| 命令取消 | `commands.interrupt` 229 ms，exit_code -1，destroy 404 | `/tmp/nexusdesk_local_cancel_probe.py` |
| 容器进程/资源观测 | 非特权、uid 1000、CPU 1、内存 1Gi、pids 128、无宿主进程逃逸 | 隔离探针 `docker inspect` |
| 静态检查 | ruff 13 个新增沙箱模块 All checks passed | `backend/.venv/bin/python -m ruff check` |

## 3. 用例逐条结果

| 编号 | 场景 | 结果 | 证据 |
|---|---|---|---|
| P4-UT-01 | 拆分 JSON 行解析与输出上限 | 通过（离线） | 后端 Codex 事件/适配单元测试 |
| P4-UT-02 | 已安装但未授权的工具被排除 | 通过（离线） | `test_skill_library_contracts.py` 与套件 266 passed |
| P4-UT-03 | 缺失/重叠时间戳不叠加 | 通过（离线） | Codex 事件/回归套件 |
| P4-IT-01 | Python 编辑测试、中断、断连、零本地 spawn | 部分通过 | 合成 Codex CLI 回合与命令中断在沙箱内完成；完整 Python 编辑+Run Inspector 事件序列待真实服务器联调 |
| P4-IT-02 | Skill 摘要与必需二进制校验 | `pending_env` | 8 个 Skill ZIP 摘要与 index.json 一致，离线镜像测试通过；远程分发拒绝路径未演练 |
| P4-IT-03 | 排队/分配/输入/Codex/模型首响分段指标 | `pending_env` | 本地仅测得 create/stage/execute 单次耗时；模型首响与 P95 未实测，事件无原始 prompt |
| P4-CM-01 | 全部子进程在绑定实例内；无本地回退 | 通过（本地范围） | 宿主无 codex 进程；工作负载容器隔离配置已核对 |
| P4-CM-02 | 禁用新尝试并保留清理与历史读取 | `pending_env` | 真实切换与回滚演练属阶段 9 |

## 4. 问题与阻塞等级

| # | 级别 | 问题 | 影响与处置 |
|---|---|---|---|
| ISS-01 | **P0-BLOCKER** | `codex_trial.py` 写 `/workspace/trial.py` 触发权限拒绝；改用 `/workspace/project/trial.py` 后 Codex CLI 与 stdio 夹具全部通过 | 阻塞专用 Linux 单一试验正式证据；见 Phase 0 ISS-01 |
| ISS-06 | P2 | `Sandbox.kill()` 与命令级 `commands.interrupt()` 语义不同 | 调用方必须使用 `interrupt(execution_id)` |
| ISS-07 | P2 | 缺少排队/分配/输入/Codex 就绪/模型首响分段指标的真实 Run Inspector 证据 | 需在真实服务器业务流程中采集 P50/P95 |

## 5. 结论

本地 Docker 证明 Codex CLI 0.177.0 与 app-server stdio 初始化可在隔离实例内完成，取消与销毁可核对。因 ISS-01 与分段观测缺口，本阶段未达到完整验收；修复试验路径后重跑专属 Linux 试验，并在真实服务器补齐分段指标。

## Local retest addendum · 2026-12-27

ISS-01 and ISS-06 passed locally. ISS-07 has SDK timings only. Run Inspector and live model evidence are pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux qualification only | `desktop_trial.py --samples 1` and 60-sample benchmark: 63/63 runs completed `synthetic_turn` + `initialized` with `sdk_404_pending_observer` |
| ISS-06 | **Closed** | P2 → none | `receipt_trial.py`: `commands.interrupt` 277 ms, nonzero terminal status, follow-up command succeeded in same instance |
| ISS-07 | **Partial** | P2 | `desktop_trial.py` separates allocate/stage/ready/synthetic-first-response/total; queue, actual engine turn, live model first token and Run Inspector integration remain open |
| C1 | **Pass (local)** | none | 268 passed backend suite, 12 passed image offline suite, 30 passed QA offline suite; no host Codex spawn |

Measured local P50/P95 (20 samples/profile): small ready 2042/2070 ms, total 2784/2807 ms; large ready 2064/2079 ms, total 2803/2822 ms; delay ready 2037/2064 ms, total 3285/3316 ms.

## Independent retest · 2026-12-29 (round 3)

`desktop_trial.py --samples 1` re-passed all 3 profiles; `receipt_trial` interruption and `interaction_trial` 6/6 passed; 278 targeted Codex/sandbox tests passed, 0 skipped; image offline 12 passed; app image `sbvf-qianfan-20261229-0053` no longer ships a Codex binary (ISS-11 closed; see Phase 9), so no local fallback path exists. ISS-07 remains P2 partial (Run Inspector and live model first token still pending real server).


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server fixture approval, rejection, interruption and disconnect passed. Business CLI execution stays disabled.

## Independent QA verification · 2026-12-29 22:25

Local `desktop_trial` 3/3, `receipt_trial` `local_pass`, `interaction_trial` 6/6, 278 targeted Codex/sandbox tests passed, image offline 12 passed; local retained app has no Codex binary (no local fallback). 129 worker probe `configuration_required` confirms no Codex dispatch; 120→129 TLS results accepted from `09-consolidated-process-report.md`. **ISS-07 P2** (Run Inspector / live model first token) and **ISS-03 P0-BLOCKER** (business CLI Run) remain open.

## Independent live business acceptance · 2026-12-30

Real Codex 0.177.0 Runs on 129/120 completed via `opensandbox_verified` worker: CSV→Excel V1 (`9ad809bd…`) and V2 (`e099508a…`), approval/deny/cancel (`71ccad53…`), source continuity (`1d37c53e…` → `61d93753…`). Worker + tool gateways were exercised through the remote adapter only; no local Codex fallback. Targeted backend suite 281 passed; local app has no Codex binary. **ISS-07 P2** remains for Run Inspector segmentation and business first-token distributions; browser-side UI walkthrough still requires independent tester acceptance.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace Codex 0.177.0 Runs passed via `opensandbox_verified` worker with no local fallback (`d28f205c…`, `239ebe06…`, three approval runs), matching `sbv2-live-1230-08` engineering browser evidence. Local app `sbv2-controls-1230-1798598171` has no Codex binary at PATH or fixed path. **ISS-07 P2 unchanged** (Run Inspector segmentation / business first-token distribution; 25-run mixed percentiles in `09-consolidated-process-report.md` do not establish an SLO); browser UI fixes verified by engineering Chromium evidence, independent tester walkthrough still open.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** scoped Codex 0.177.0 business Runs passed with no local fallback; concurrent queue across two conversations verified (`fbbadd86…` pending approval while `764138ca…` recorded `run.queued` → `run.started`, both completed after approval). **ISS-07 P2 unchanged** (Run Inspector / true first-token distribution); independent tester browser UI walkthrough open.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** Codex 0.177.0 phase timings exposed through the API and rendered in the deployed console Run Inspector for `7d5274bf…` (queue 4, allocation 3111, input 1071, engine 153, first_delta 1430, first_text 618, run_first_text 11995 ms); overlapping run `0ca3e6d3…` recorded `queue_ms` 11132 behind a pending approval (single active sandbox). **ISS-07 timing display verified for sampled runs; production P50/P95 P2 and independent tester browser walkthrough remain open.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** real Codex approval runs `220c5065…`/`833d124b…` exposed phase sequence allocating/preparing/executing/approval/recovering/finished (B also waiting) via `X-Sandbox-Phase`, run detail `sandbox_phase`, and 7 timings; queue `queue_ms` 10490 / 53285. **ISS-07 display verified; production P50/P95 P2 and independent tester browser walkthrough remain open.**
