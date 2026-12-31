# Phase 9 · 生产切换、回滚与旧链路退出 — 测试报告

> 状态：本地 Docker 仅完成镜像/配置静态核对；生产切换与回滚演练 `pending_env`，存在 P0-BLOCKER（远程路由未放行）
> 创建：2026-12-27 · 依据：`04-test-plan.md`（P9-UT/IT/CM）、`02-requirements.md`

## 1. 测试范围与环境

| 环境 | 配置 | 用途 |
|---|---|---|
| 保留 Quickstart 应用容器 | `nexusdesk-qa-retain-quickstart-authz-20261212-app-1`，`AGENT_EXECUTION_SANDBOX_PROVIDER=local`，镜像 `qa-osb-desktop-20261227181431` | 旧链路保留、无应用内 Codex 二进制核对 |
| 保留业务库 | PostgreSQL `ddfb497cc10e`，alembic `0124_codex_artifacts` | 迁移状态核对 |
| 独立 OpenSandbox 项目 | `nexusdesk-opensandbox-dev`，HTTPS 18443 | 新服务独立性与清理能力 |

## 2. 执行总览

| 项 | 结果 | 证据 |
|---|---|---|
| 应用镜像内 Codex CLI | 无（`command -v codex` → `NO_CODEX`） | 应用容器 |
| 工作负载镜像内 Codex CLI | `codex-cli 0.177.0` | `nexusdesk-tools:d-local` |
| 保留应用 HTTP `/health` | 200 | `https://127.0.0.1:46437/health` |
| 迁移头 | `0124_codex_artifacts`（保留库与独立测试库一致） | `alembic_version` |
| 后端 Codex/沙箱回归 | 266 passed, 1 skipped | 阶段计划回归文件集合 |

## 3. 用例逐条结果

| 编号 | 场景 | 结果 | 证据 |
|---|---|---|---|
| P9-UT-01 | Codex Run 永不选择本地目标 | 通过（配置/离线） | 后端 Codex 注册与目标选择回归套件 |
| P9-UT-02 | 不兼容镜像集下保持禁用并继续清理 | `pending_env` | 未演练生产回滚 |
| P9-UT-03 | 缺失/过期/错租户发布绑定拒绝且普通业务可用 | 通过（离线） | `test_sandbox_gateway.py` 及 266 passed |
| P9-IT-01 | 两套部署镜像无应用内 Codex；断开 OpenSandbox 时 ReAct 可用 | 部分通过 | 应用镜像无 codex 二进制；断开场景未演练 |
| P9-IT-02 | 在途任务前向/回退，未确认 destroy 不重复副作用 | `pending_env` | 无类生产双机与回滚演练 |
| P9-IT-03 | 受控批次、撤权、离线计算/模拟/回放零真实调用 | 通过（本地回归） | `test_sandbox_business_retest.py`、`test_sandbox_simulation_checks.py` |
| P9-CM-01 | 宿主进程清单、资源/出站限制、独立回滚 | 部分通过 | 容器隔离已核对；独立回滚未演练 |
| P9-CM-02 | 冻结新尝试、排空/隔离残余、撤销临时权限 | `pending_env` | 生产切换演练待真实服务器 |

## 4. 问题与阻塞等级

| # | 级别 | 问题 | 影响与处置 |
|---|---|---|---|
| ISS-03 | **P0-BLOCKER** | 远程推理代理、MCP 网关 sidecar 强制、远程双向通道与跨实例恢复未在真实服务器验证；保留应用仍为 `AGENT_EXECUTION_SANDBOX_PROVIDER=local`，v2 生产路由未启用 | 禁止切换生产 Codex 路由；真实服务器部署后按阶段 3/6 补测并独立评审 |
| ISS-09 | **P0-BLOCKER** | 在途排空、损失回执与回滚演练未执行；无类生产双机与已验证的上一版本回滚组合 | 切换前必须演练并保留原端点清理能力；不得自动回退迁移 |
| ISS-01 | P0-BLOCKER（关联） | `codex_trial.py` 写入 `/workspace/trial.py` 权限拒绝，阻塞专属 Linux 协议证据链 | 见 Phase 0 ISS-01，切换前需关闭 |

## 5. 结论

本地 Docker 证明新旧服务生命周期独立、保留应用无 Codex 二进制且迁移头一致，离线计算与模拟回归通过。生产切换因 ISS-03/ISS-09 不具备放行条件；真实服务器业务流程测试与切换演练是下一步必要工作。

## Local retest addendum · 2026-12-27

ISS-01 fixed. Correction for P9-IT-01: the retained app includes Codex 0.177.0 outside PATH. ISS-03 and ISS-09 remain open. Local drain regression passed without a live rollback pair. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux only | 63/63 synthetic CLI runs passed with verified cleanup |
| ISS-11 (P9-IT-01) | **Confirmed open** | **P0-BLOCKER** | Retained Quickstart image `qa-sbv2-retest-20261227190112`: `command -v codex` → `NO_CODEX_IN_PATH`, but `/opt/nexusdesk/codex/bin/codex` → `/opt/nexusdesk/codex/vendor/aarch64-unknown-linux-musl/bin/codex` reports `codex-cli 0.177.0`. P9-IT-01 ("no app-side Codex binary") fails if the fixed path is inspected; default PATH lookup alone is insufficient |
| ISS-03 | **Open** | **P0-BLOCKER** | Live inference/MCP enforcement, mid-turn revocation, remote relay and session restore remain unqualified |
| ISS-09 | **Partial / open** | **P0-BLOCKER** | Local drain regression and PostgreSQL rollback test passed with simulated remote; no production-like pair, reviewed previous release, or live rehearsal |
| Local regressions | **Pass** | none | Backend 268 passed, 0 skipped; QA offline 30 passed; image offline 12 passed; ruff clean |

Retained app healthy at `https://127.0.0.1:46437`, DB `0124_codex_artifacts`; no production routing enabled.

## Independent retest · 2026-12-29 (round 3)

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-11 (P9-IT-01 static) | **Closed** | P0-BLOCKER → production disconnect rehearsal only | `Dockerfile` codex-cli build stage removed; running `sbvf-qianfan-20261229-0053`: `command -v codex` → `NO_CODEX_IN_PATH`, `/opt/nexusdesk/codex/bin/codex` → `No such file or directory`. App `/api/v1/health` 200, DB `0124_codex_artifacts` |
| ISS-01 / 02 / 04 / 05 / 06 / 10 | **Closed / mitigated locally** | none locally | `desktop-check` 0; `desktop_trial` 3/3; `receipt_trial` local_pass; `interaction_trial` 6/6; targeted sandbox/Codex suites 278 passed, 0 skipped; image 12 passed; QA 30 passed; ruff clean |
| ISS-12 (new) | **Open** | **P1 (CI / release health)** | Full backend suite on shared DB: 3751 passed, 34 failed, 17 skipped; on a fresh migrated DB 21 failures persist from the latest deployment/runtime-composition changes (`PlatformServices.skill_sandbox` / `runtime.groups` AttributeError, `AGENT_CODEX_CREDENTIAL_ENV_KEY` docs count, module inventory, `authorization_owner_id` migration column, `execution_run_stream` duplicate key). Not sandbox-v2 functional failures, but full CI is red |
| ISS-03 / ISS-09 | **Open** | **P0-BLOCKER** | Server gates per `09-consolidated-process-report.md`: cgroup v1 CPU file, ext4 2 GiB disk quota (needs XFS project quota), 129→120 reverse path, trusted input staging, real provider/MCP from 120, live rollback/drain rehearsal |

Business dispatch remains disabled on the retained app (`AGENT_OPENSANDBOX_CODEX_ENABLED=false`, `AGENT_EXECUTION_SANDBOX_PROVIDER=local`).


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The v1 CPU check and 120 to 129 TLS path passed. ISS-12 targeted regressions passed pending full CI. Disk isolation, ISS-03 and ISS-09 still block cutover.

## Independent QA verification · 2026-12-29 22:25

| Area | Result | Blocking level |
|---|---|---|
| 129 accounts / permissions | admin/runner/approver login 200; `sandbox-limited` and `Sandbox QA Approval` roles intact; console admin-only (403 runner/approver, 401 anonymous) | closed for QA scope |
| 129 file management | fixture download 39 B exact for runner, 403 approver, 404 admin; runner upload 202 → ready → exact download → delete 204 → 404; approver upload 403 | closed for QA scope |
| Gateway / dispatch | 129 worker probe `configuration_required`; observability 1 model chat, 0 tool calls; local gateway 200/401/200; 120→129 TLS 204/403 accepted from `09-consolidated-process-report.md` | P0-BLOCKER for live business enforcement (ISS-03) |
| Local app / backend | `sbv2-iss12-20261229-2006` has no app-side Codex binary (ISS-11 closed); DB `0124_codex_artifacts`; 278 targeted tests, 30 QA offline, 12 image offline, ruff clean; desktop_trial 3/3, receipt local_pass, interaction 6/6 | closed locally |
| ISS-12 | Targeted fix confirmed (dev 427+123+6; our re-run of 15 previously failing modules: 169 passed, 6 macOS-only host/cgroup cases `pending_env`) | **P1** until full CI passes |
| 120 disk quota | Paused by instruction; untrusted execution remains forbidden | **P0-BLOCKER** |
| ISS-03 / ISS-09 | Real business Codex turn, tool enforcement, workbench approval, worker takeover; in-flight drain and rollback rehearsal | **P0-BLOCKER** |

Operational follow-up: recheck both SSH relay bridge addresses and systemd socket units after server restart; renew the two relay certificates before 2027-03-29 UTC.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — The isolated drain cancelled running and queued reservations with verified cleanup. A release rollback and live in-flight model cancellation remain open.

## Independent live business acceptance · 2026-12-30 (`sbv2-live-1230-07`)

All five QA focus areas passed on real 129/120 business APIs (see [09-consolidated-process-report.md](../line-f-integration/09-consolidated-process-report.md) and phase 0/5/6 records). Local retained app `sbv2-business-1230-07-1798564601` healthy, no app-side Codex binary, DB `0124_codex_artifacts`, targeted backend suite 281 passed; full backend suite 3778 passed / 20 failed / 17 skipped (legacy macOS host-process/cgroup, auth-401 and DB-capacity cases; **P1** for CI).

| Remaining gate | Level |
|---|---|
| Independent browser-side UI walkthrough | P1 (QA task) |
| Production-grade fault recovery, independent release review and sign-off | **P0-BLOCKER (ISS-09)** |
| 120 ext4 writable-layer disk quota; untrusted tenant execution | **P0-BLOCKER** |
| Full CI green confirmation (local 20 legacy/env failures) | **P1** |

**Independent QA verification · 2026-12-30 11:00 (round 6 · `default` / `sbv2-ui-1230-1033` / `sbv2-live-1230-08`):** 129 `default` business V1/V2 (`d28f205c…`, `239ebe06…`) and approve/deny/interrupt APIs passed; engineering Chromium verified the 7 reported UI/engine fixes (CSV auto-parse, reload-persisted approval, event-stream recovery, deny without `engine_unavailable`, MCP table-read guidance) with 0 outstanding cleanup; local Quickstart `sbv2-controls-1230-1798598171` healthy; frontend suite 43 passed (engineering), image offline 12 passed, QA offline 35 passed, local trials 3/3 + `local_pass` + 6/6. Full backend suite on fresh DB: **3782 passed / 19 failed / 17 skipped**; 13 order/state-dependent failures (2 auth 401, 10 `CapacityError`, 1 replay) pass when isolated on a clean DB, 6 are macOS-only host-process/cgroup `pending_env` — CI still not green (**P1**). **Remaining P0-BLOCKER:** ISS-03 residual capability boundaries, ISS-09 production-grade fault recovery / independent release sign-off, 120 ext4 writable-layer quota paused (untrusted execution closed). **Production cutover still not approved.**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** all eight enabled feature areas passed on `sbv2-ui-1230-1033` / `sbv2-live-1230-08` via real business APIs: (1) Codex inference + MCP; (2) file upload/read/generate/download/versioning; (3) multi-turn source continuity; (4) approve/deny/interrupt; (5) reload + stream-loss recovery (Chromium evidence); (6) cross-conversation concurrent queue; (7) user permission/file isolation; (8) sandbox lifecycle + abnormal cleanup (0 non-terminal runs). Operational note: QA login bursts triggered 429 `local_login_rate_limited` (30/IP/15 min) temporarily; not a functional defect. **Production cutover still not approved; P0-BLOCKER unchanged** (ISS-03 residual, ISS-09, 120 ext4 quota paused), **P1** full CI and tester-driven browser UI walkthrough.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** nested restore, 409 `conversation_busy`, cross-run approval 409 `control_turn_closed`, mid-approval revocation→`IAM_DENY`, and console Run Inspector timings (7 values) all passed; 0 non-terminal runs. Note: admin observability is owner-scoped (`CONVERSATION_OWNER_MISMATCH` for other users' runs). **Production cutover still not approved; P0-BLOCKER unchanged** (ISS-03 residual, ISS-09, 120 ext4 quota paused), **P1** full CI and tester-driven browser UI walkthrough.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** sandbox operations权限、工作台执行阶段、排队提示、断流后清理回执 all passed; business Codex remained enabled; console 沙箱运维 tab rendered `verified` receipts; 39/39 runs `cleanup=verified`, 0 running/queued, audit `sandbox.summary_read` 26 entries. Note: `revoked=true` is a normal terminal grant marker; non-allowlisted `error_code` (e.g. `run_timeout`) redacted to `other`. **Production cutover still not approved; P0-BLOCKER unchanged** (ISS-03 residual, ISS-09, 120 ext4 quota paused), **P1** full CI and tester-driven browser UI walkthrough.
