# Phase 0 · 远程执行协议验证 — 测试报告

> 状态：本地 Docker 验证已执行，存在 1 项 P0-BLOCKER；专属 Linux 协议验收仍待执行
> 创建：2026-12-27 · 执行：本地 Docker 独立验证 · 依据：`04-test-plan.md`（P0-UT/IT/CM）、`02-requirements.md`
> 基线：`64e507ad` + 工作区改动；SDK `opensandbox==1.3.1`；Codex CLI `0.177.0`

## 1. 测试范围与环境

| 环境 | 配置 | 用途 |
|---|---|---|
| Docker Desktop 4.96.3 / Engine 29.9.2（linux/arm64） | Compose `nexusdesk-opensandbox-dev`：server `sha256:2e529fbadc4ac…`、execd `sha256:773e18fdef80…`、egress `sha256:848590c0e396…`；HTTPS 网关 `https://127.0.0.1:18443`（私有 CA） | 真实 SDK 生命周期、网络隔离、资源限制 |
| 工作负载镜像 | `nexusdesk-tools:d-local` = `sha256:1554d0104e274907…`（Ubuntu 24.04，uid 1000 `ubuntu`，Codex CLI 0.177.0） | 合成模型夹具与 CLI/stdio 验证 |
| 本机 Python | 3.12.13，pytest 9.1.1，opensandbox 1.3.1 | 后端集成与 SDK 探针 |

skip / pending_env：`codex_trial.py` 明确要求专属 Linux 主机，本机为 macOS，因此不运行该脚本；改以等价的本地 SDK 探针完成可观测部分。双向通道（审批/打断/断线）与远程证据仍为 `pending_env`。

## 2. 执行总览

| 项 | 结果 | 证据 |
|---|---|---|
| 网关认证 | health 200；匿名列出 401；带密钥列出 200（空） | 本地 HTTPS 请求 |
| QA 离线协议套件 | 25 passed（unittest 25 OK；pytest 25 passed） | `qa/opensandbox` |
| 真实 SDK 生命周期探针 | 12/12 检查通过，总耗时 3213 ms | `/tmp/nexusdesk_local_probe.py` |
| 隔离与文件回环探针 | 9/9 检查通过 | `/tmp/nexusdesk_local_isolation_probe.py` |
| 命令取消探针 | 4/4 检查通过，中断 229 ms | `/tmp/nexusdesk_local_cancel_probe.py` |
| 代表性耗时 | create 1729 ms、inspect 5 ms、list 6 ms、stage 7 ms、execute 872 ms、egress 261 ms、destroy 320 ms | 单次缓存镜像样本 |

## 3. 用例逐条结果

| 编号 | 场景 | 结果 | 证据 |
|---|---|---|---|
| P0-UT-01 | 镜像/过期时间篡改在上传前拒绝 | 通过（离线） | `qa/opensandbox/test_retest.py`、`test_line_a.py` |
| P0-UT-02 | 跨读拆分 JSON 与截断尾 | 通过（离线） | `qa/opensandbox` 25 passed |
| P0-UT-03 | JSON-RPC 非预期响应 ID 拒绝 | 通过（夹具内） | `codex_fixture.py::rpc_reply` + 沙箱执行 |
| P0-IT-01 | 仅允许已授权端点，管理凭证不进入工作负载 | 部分通过 | 容器 env 无 `OPEN-SANDBOX-API-KEY`、无 docker.sock；`NetworkPolicy(defaultAction=deny)`；真实模型代理端点未接入 |
| P0-IT-02 | 固定文件任务、事件观测、取消与销毁核对 | 部分通过 | 合成夹具 `stdio_initialized` + `synthetic_turn`；`commands.interrupt` 229 ms、exit_code -1；destroy 404、列表无残留；`box.kill()` 语义见 ISS-06 |
| P0-IT-03 | 审批与打断往返后断线；或明确关闭双向通道 | `pending_env` | 仅本地 stdio 初始化通过，远程双向通道未验证，不得静默改用 CLI |
| P0-CM-01 | 实例归属与意图对账；无越权删除 | 通过 | correlation_id 元数据、分页lookup 唯一匹配、探针清理后 API 列表为空 |
| P0-CM-02 | 仅删除自有实例；变更 pin 后证据失效 | 通过 | 所有测试实例均经 `box.destroy()` 并验证 404；无遗留容器 |

## 4. 问题与阻塞等级

| # | 级别 | 问题 | 影响与处置 |
|---|---|---|---|
| ISS-01 | **P0-BLOCKER** | `qa/opensandbox/codex_trial.py` 将夹具写入 `/workspace/trial.py`（`working_directory="/workspace"`），但镜像 `1554d0104e27` 中 `/workspace` 为 `root:root 755`，execd 以 uid 1000 运行，实测 HTTP 500 `error creating the upload staging file for /workspace/trial.py: permission denied`。`qa/opensandbox/README.md` L2 要求 `/workspace` 与 `/workspace/scripts` 可写，与 `sandbox/README.md` 镜像契约矛盾 | 阻塞专属 Linux 上的 `codex_trial.py` 验收。改用 `/workspace/project/trial.py` 已实测 12/12 通过；建议修正试验脚本与文档路径，不通过放宽 `/workspace` 属主规避 |
| ISS-06 | P2 | `Sandbox.kill()` 会终止整个沙箱，导致前台命令流报 `Foreground command stream ended without a terminal event`，且随后 destroy 返回 `SANDBOX_NOT_FOUND` | 命令级取消必须使用 `commands.interrupt(execution_id)`；SDK 使用方需区分 sandbox kill 与 execution interrupt |

## 5. 结论

本地 Docker 已验证协议路径的创建、归属、合成 CLI/stdio 初始化、默认拒绝出站、命令级取消与清理。因 ISS-01（P0-BLOCKER）及 ISS-03（远程双向通道 `pending_env`），本阶段**不具备专属 Linux 验收通过条件**；修复 ISS-01 后可在真实 Linux 环境执行 `codex_trial.py`，远程双向能力未qualify 前保持关闭。

## Local retest addendum · 2026-12-27

ISS-01 fixed in 60 Desktop samples. ISS-06 command interruption preserved the instance. Synthetic controls passed. Dedicated qualification remains open. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux qualification only | `codex_trial.py` now uses `/workspace/project/trial.py` and `cwd=/workspace/project`; `desktop_trial.py --samples 1` passed 3/3 profiles (6/6 records: `synthetic_turn`, `initialized`, `sdk_404_pending_observer`); 60-sample rerun also 60/60 clean |
| ISS-06 | **Closed** | P2 → none | `receipt_trial.py` verified `commands.interrupt` with a live execution ID (277 ms), terminal nonzero status, post-dropped 202 and follow-up command in the same instance |
| ISS-03 (A3 synthetic portion) | Partial | P0-BLOCKER retained for production | `interaction_trial.py` passed synthetic approve/decline/interrupt/disconnect over private Unix socket; remote relay/live model remains open |
| Dedicated Linux qualification | Open | **P0-BLOCKER** | macOS host; requires dedicated Linux with published workload registry pin |

QA offline suite: 30 passed; backend platform suite: 268 passed, 0 skipped; gateway list empty after all probes.

## Independent retest · 2026-12-29 (round 3)

After the 2026-12-28/29 server and code fixes, `desktop-check` exit 0; `desktop_trial.py --samples 1` 3/3 profiles passed; `receipt_trial.py` `local_pass` (dropped 202/204, sentinel survived, `404_and_empty`); `interaction_trial.py` 6/6 scenarios passed (only `accept` produced the marker); QA offline 30 passed; targeted sandbox/Codex suites 278 passed, 0 skipped; gateway 200/401/200 and empty instance list. ISS-01, ISS-06, ISS-10 remain closed locally. Dedicated Linux qualification and remote duplex relay remain **P0-BLOCKER (pending_env)**; server-side reverse path/disk gates from `line-f-integration/09-consolidated-process-report.md` remain open. Newly observed ISS-12 (P1, full-suite regressions from runtime composition changes) does not affect these protocol checks.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Six synthetic server scenarios passed. Dedicated business qualification remains pending.

## Independent QA verification · 2026-12-29 22:25

- Local Docker (`sbv2-iss12-20261229-2006`): `desktop-check` 0; `desktop_trial` 3/3; `receipt_trial` `local_pass` (sentinel survived, `404_and_empty`); `interaction_trial` 6/6; gateway 200/401/200 with zero leftovers.
- 129 accounts (`sandbox-test`): admin/runner/approver login 200; `sandbox-limited` (experience.read/simulation.run/knowledge.read) and `Sandbox QA Approval` (approval.read/process) intact; admin-only authorization console 403 for runner/approver, 401 anonymous.
- 129 files: fixture `dcd90e56…` runner download 39 B (`sha256 6113755c…`), approver 403, admin 404; runner upload 202 → ready → exact download → delete 204 → 404; approver upload 403.
- 129 gateway: worker probe `configuration_required` (dispatch closed); observability shows 1 model chat call, 0 tool calls. 120→129 TLS 204/403 accepted from `09-consolidated-process-report.md` (private listeners unreachable from this Mac).
- ISS-12 targeted regressions fixed; full-suite CI confirmation **P1**; ISS-03, ISS-09 and 120 disk quota remain **P0-BLOCKER** for business qualification.

## Independent live business acceptance · 2026-12-30 (`sbv2-live-1230-07`)

Live QA on `https://129.204.22.146/workspace/`, `sandbox-test`, `sandbox_runner`, employee **沙箱业务验收 Codex V3** (`cc141018-…`), node `120.78.135.217`, Codex 0.177.0; worker probe `opensandbox_verified`.

| Focus | Result | Evidence |
|---|---|---|
| 1 CSV → Excel V1 | Pass | conversation `39f778e8…`, run `9ad809bd…`, file `2f00ff74…`: `=SUM(B2:B3)`, cached 25, charts 0, SHA matched |
| 2 Excel V1 → V2 chart | Pass | run `e099508a…`, file `d6654ee0…`: parent V1, charts 1, V1 hash unchanged |
| 3 Approval / reload / deny / interrupt | Pass | reload kept pending `command` `pwd` (`a25b9f9b…`), `approve_once` → completed with `/workspace/project` (run `71ccad53…`); `deny` → failed with no project; `cancel` while pending → cancelled with no project |
| 4 Source continuity | Pass | conversation `7ddf3c26…`, run `1d37c53e…` `save_source main.py` (marker `SBVF-QA-1230-f5f86dd8`, SHA `23052375…`); run `61d93753…` `read_source` confirmed + `save_source helper.py` (same SHA) |
| 5 Permission isolation | Pass | `sandbox_admin` 403 `CONVERSATION_OWNER_MISMATCH` / 404 files; `sandbox_approver` 403 all; `sandbox_runner` 200 |

Remaining: independent browser-side UI walkthrough, production fault recovery / independent release sign-off, 120 ext4 writable-layer quota (untrusted execution closed), and full CI (local full suite 3778 passed / 20 failed / 17 skipped; targeted 281 passed).

**Independent QA verification · 2026-12-30 11:00 (round 6 · `default` workspace · `sbv2-ui-1230-1033` / `sbv2-live-1230-08`):** local protocol re-passed: `desktop-check` 0, `desktop_trial` 3/3, `receipt_trial` `local_pass` (`404_and_empty`), `interaction_trial` 6/6, image offline 12 passed, QA offline 35 passed, local gateway list empty. On 129 `default`, V1/V2 business runs and approve/deny/interrupt passed via API (`d28f205c…`, `239ebe06…`); pending `pwd` survived reload (`reload_same=true`). Full backend suite on fresh DB: 3782 passed / 19 failed / 17 skipped — 13 order/state-dependent failures (2 auth 401, 10 `CapacityError`, 1 replay) pass when isolated on a clean DB; 6 are macOS-only host-process/cgroup `pending_env`. **No new local P0**; ISS-03 residual P0 and ISS-09 remain open.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** protocol/crash-recovery probes and real business lifecycle passed: V1/V2 `d8612e2e…`/`8d4bdcc4…` (SUM 25, charts 0→1, SHA verified), source continuity `34b5b22e…`→`61dd381d…` (marker `SBVF-QA-R7-853e9016`), approve/deny/cancel with `reload_same=true`, concurrent queue `fbbadd86…`/`764138ca…` (queued then both completed), permissions isolation, zero non-terminal runs in both workspaces. Note: repeated QA logins triggered 429 `local_login_rate_limited` (30/IP per 15 min) — operational guardrail, not a functional defect. **P0-BLOCKER unchanged:** ISS-03 residual, ISS-09, 120 ext4 quota.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** two-directory project restore `35f5fd74…`→`7d5274bf…` (`src/main.py`=24518, `tests/main.py`=81234, `input_ms` 6→1071); same-conversation 409 `conversation_busy` for both pending and simultaneous double submit (single run); four cross-run approval attempts 409 `control_turn_closed`; mid-approval session revoke → stale token 401 `invalid_local_session`, account disable → run `772c6a64…` `failed`/`IAM_DENY` with output fenced; zero non-terminal runs. Note: admin observability detail is owner-scoped (403 `CONVERSATION_OWNER_MISMATCH` for another user's run). **P0-BLOCKER unchanged:** ISS-03 residual, ISS-09, 120 ext4 quota.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** ops summary endpoint `observability/sandbox/{rid}` 200 `private, no-store` with 8 allowlisted fields only (`sandbox.audit` admin-only, `assignable=true`/`delegable=false`); `X-Sandbox-Phase: 1` opt-in phase header on owner-checked interaction poll with unchanged JSON array contract; queued run `waiting`→`finished` with `queue_ms` 53285 and workbench label 等待沙箱资源; early SSE close → `cleanup=verified` on approve and cancel paths; 39/39 visible runs `cleanup=verified`, 0 non-terminal. **P0-BLOCKER unchanged:** ISS-03 residual, ISS-09, 120 ext4 quota.
