# Phase 3 · Line C test report

> Local checks complete, remote evidence pending · 2026-12-27 · Codex developer check · [Test plan](04-test-plan.md), [requirements](02-requirements.md)

## 1. Scope and environment

64e507ad plus the working tree. Python 3.12, Docker PostgreSQL 17, dedicated synthetic tenants, real encrypted execution credential repository and one-use broker. The tests substitute membership results, published catalog contents, the streaming upstream and a business handler. They exercise the real route resolver, Run binding, execution policy, SQL transactions and private ASGI applications. No production credentials or remote work were used.

## 2. Summary

| Check | Result |
|---|---|
| Targeted pytest | 54 passed, including 14 gateway checks, no skips |
| Local TLS replay | One additional passing temporary test with two loopback Uvicorn listeners and an ephemeral certificate. Separate paths, schema discovery, stream, management schema denial and withdrawal checked. ASGI host names represented the private destinations. |
| Migration | Fresh database to head, empty downgrade to 0123 and re-upgrade passed. Retained app reached 0123a_codex_gateway. |
| Static checks | Ruff lint and architecture passed. Nine affected files passed formatting. Repository-wide source formatting still lists 37 pre-existing files. |

## 3. Unit scenarios

The following cases in [test_sandbox_gateway.py](../../../../backend/tests/test_sandbox_gateway.py) use PostgreSQL for the grant decisions.

| ID | Stimulus and test | Result |
|---|---|---|
| P3-UT-01 | env and test_stream · altered tenant, attempt, audience, output and concurrent request budgets | Pass. Only one upstream request. |
| P3-UT-02 | test_operation · replace approved target or amount | Pass. No dispatch. |
| P3-UT-03 | test_withdrawal[expiry] · move expiry past the database clock | Pass. Both calls rejected and terminal cancelled. |

## 4. Integration scenarios

| ID | Test | Result |
|---|---|---|
| P3-IT-01 | test_stream | Local pass. Wrong model, host, tenant and hosted tools rejected. Usage 3 input and 1 output. Only the published fixture route received authorization. |
| P3-IT-02 | test_operation, test_read | Local pass. Concurrent duplicate dispatch produced one effect. Lost response remained unknown until independent reconciliation. Disabled read disappeared from discovery. |
| P3-IT-03 | test_midstream, test_runtime_takeover, test_silent_withdrawal, test_withdrawal | Local pass. Revocation suppressed the next event and blocked completion even without further requests. Actual sandbox interruption and egress enforcement pending. |

## 5. Common checks

| ID | Test | Environment and result |
|---|---|---|
| P3-CM-01 | test_defaults, test_stream, simulation regression | Local pass for generated environment, key-free home, request, logs and stream. Replay and simulation plans rejected. Remote child, artifact and network inspection pending. |
| P3-CM-02 | test_drain, test_withdrawal, test_operation | Local pass. Repeated drain safe. Re-enabling did not restore a revoked ticket. Unknown dispatch did not repeat. |

## 6. Regression

Included test_codex_sandbox_runs.py, test_codex_model_gateway_route.py, test_codex_credential_error_classification.py and test_sandbox_simulation_checks.py. The full suite remains with CI.

## 7. Defects addressed

D1 · Review found that a silent workload could reach success without another authentication check. Added heartbeat and terminal checks under the attempt lock. Both silent withdrawal cases passed. D2 · Runtime and sandbox leases can change independently. Added separate epoch validation and tested takeover.

## 8. Remaining risks

R1 · No qualified remote endpoint in qa/opensandbox/candidate.json. Repeat with a verified Linux host, dedicated IP certificates, actual published profile, real workload and independent observer before remote acceptance. R2 · ToolPort requires a reviewed live resource adapter and trusted approval integration. No production business handler is wired into the private listeners.

## 9. Evidence snapshot

- Targeted run · 54 passed in 4.72s.
- Quickstart · qa-sbv2c-1798350377-447ceb, image 628e5f48f0ac. HTTPS 200 and authenticated readiness passed. In-container synthetic transaction verified default off, completed stream, 429, one write, revocation and 403. Rollback verified by correlation lookup.
- Compose · No app environment difference before or after replacement. The supplied demo and legacy execution variables were exported to Compose. The current manifest does not pass those three variables into the app. No manifest or retained volume changes.

## 6. Local Docker verification (2026-12-27, independent run)

Backend platform suites on fresh PostgreSQL 17 DB `nexusdesk_sandbox_v2_check` (`0124_codex_artifacts`): **266 passed, 1 skipped** including `test_sandbox_gateway.py` (14 gateway checks), `test_codex_sandbox_runs.py`, `test_sandbox_artifacts.py`, and all regressions. `ruff check` on 13 new sandbox modules: **All checks passed**.

Real container-level boundary evidence from local Docker SDK probes:
- Workload env keys: `EXECD_INIT`, `HOME`, `LANG`, `OPENSANDBOX_ID`, `PATH`, `PIP_NO_INDEX`, `PLAYWRIGHT_BROWSERS_PATH`, `npm_config_offline` — no `OPEN-SANDBOX-API-KEY`, no upstream provider key.
- Mounts: only `/opt/opensandbox` runtime volume; no `/var/run/docker.sock`, no S3/user bucket mount.
- Network: `NetworkPolicy(defaultAction="deny", egress=[])`; in-sandbox request to `https://127.0.0.1:18443/health` returned `DENIED URLError`.
- Resources: `user=ubuntu`, `privileged=false`, `pids_limit=128`, `memory=1Gi`, `nano_cpus=1e9`, 8 capabilities dropped.

| Check | Result |
|---|---|
| P3-UT-01 / P3-UT-02 / P3-UT-03 | Pass (PostgreSQL + synthetic upstream/business handler) |
| P3-IT-01 / P3-IT-02 | Pass with synthetic upstream/handler; live scoped proxy + MCP sidecar `pending_env` |
| P3-IT-03 | Pass for platform fence; live mid-turn revocation and remote interrupt `pending_env` |
| P3-CM-01 | Pass (local container env/mounts/egress inspected); live observer receipts `pending_env` |
| P3-CM-02 | `pending_env` (belongs to Phase 9 cutover rehearsal) |

### Issues and blocking levels

| # | Level | Issue | Impact / action |
|---|---|---|---|
| ISS-03 | **P0-BLOCKER (production routing)** | Live scoped inference proxy, MCP gateway sidecar enforcement, mid-turn revocation over a real model, and remote interrupt are not observed outside synthetic tests; retained Quickstart app still runs `AGENT_EXECUTION_SANDBOX_PROVIDER=local` with v2 routing disabled | No production or untrusted tenant routing until real-server business-flow testing and independent approval complete |

## Local retest addendum · 2026-12-27

ISS-03 remains open for live inference, MCP enforcement and revocation. Synthetic App Server controls do not qualify the private gateways. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-03 | **Still open (partial local progress)** | **P0-BLOCKER (production routing)** | `interaction_trial.py` passed synthetic approval/decline/interrupt/disconnect over a sandbox-private Unix socket, but this does not qualify the scoped inference proxy, MCP sidecar enforcement, mid-turn revocation over a real model, concurrent turns, or transport loss beyond the control peer |
| Platform gateway tests | **Pass** | none | `test_sandbox_gateway.py` and full phase regression set: 268 passed, 0 skipped; ruff clean |
| Local container boundary | **Pass** | none | No management/upstream key in workload env, default-deny egress (`DENIED URLError`), no docker.sock or bucket mount |

Keep production routing and untrusted execution disabled until live gateways are verified on the real server.

## Independent retest · 2026-12-29 (round 3)

Local boundary unchanged and re-verified: 278 targeted platform/Codex tests passed, 0 skipped; `interaction_trial` 6/6 synthetic controls; gateway auth 200/401/200. Running retained app has `AGENT_OPENSANDBOX_CODEX_GATEWAYS_ENABLED=false`, `AGENT_OPENSANDBOX_MODEL_IP=` and `AGENT_OPENSANDBOX_MCP_IP=` (no live dispatch). Per `09-consolidated-process-report.md`, the 129→120 reverse path to both private TLS listeners timed out at TCP connect from the 120 workload, and no provider call or business Run was authorized from the sandbox. **ISS-03 remains P0-BLOCKER** for live inference proxy, MCP enforcement and mid-turn revocation; reverse route and certificate trust on 120 remain **P0-BLOCKER (pending_env locally)**.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The 120 workload reached both 129 listeners over TLS (204 readiness, 403 anonymous operations). ISS-03 still requires live authorized enforcement.

## Independent QA verification · 2026-12-29 22:25

- 129 gateway readiness: admin-only `/api/v1/agents/execution-workers` reports `configuration_required` (dispatch closed); `/api/v1/observability/gateways` shows 1 model chat call and **0 tool calls** in 24 h. Private 120→129 TLS 204/403 results accepted from `09-consolidated-process-report.md`; private listeners 172.19.0.240/241 are not reachable from this Mac and were not independently re-probed here.
- 129 account/file checks confirmed isolation: approver 403 on runner's attachment, 401 anonymous.
- Local SDK gateway 200/401/200, no management key in workload env, default-deny egress; 278 targeted tests passed.
- **ISS-03 remains P0-BLOCKER**: no live authorized sandbox provider stream, MCP tool enforcement, mid-turn revocation or workbench approval; production routing stays disabled.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — The private relay tests are reproducible on 129. Both gateways returned 204 for readiness and 403 for anonymous operations from 120. No business grants were issued.

## Independent live business acceptance · 2026-12-30

Real Qianfan-backed Codex Runs completed on 129/120 using scoped model and MCP tool gateways: `list_attachments`/`read_attachment_table`/`export_workbook` produced SUM=25 XLSX V1→V2; `inspect_project_directory` was bound to one-time `pwd` approval (`approve_once` / `deny` / `cancel` verified); `save_source`/`read_source` worked across instances; only the Run owner could read runs and deliverables (admin 403 owner mismatch, approver 403). Local backend gateway tests within 281 passed. **Remaining ISS-03 gates**: mid-turn revocation, concurrent turns, general shell privilege escalation and untrusted-tenant enforcement are not yet fully accepted; untrusted execution stays closed.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace V1/V2 runs (`d28f205c…`, `239ebe06…`) passed with MCP table read and `export_workbook` (SUM 25, charts 0→1, SHA verified); one-time `pwd` approve/deny/cancel passed with `reload_same=true` and `deny` finished as `completed` (no `engine_unavailable`). `sandbox_admin` has scoped `default` access, while `sandbox_runner`/`sandbox_approver` receive 403 `workbench_access_pending`. **ISS-03 residual P0-BLOCKER unchanged** for live revocation, concurrent turns, general shell escalation and untrusted-tenant enforcement; untrusted execution stays closed.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** real Codex inference + MCP `list_attachments`/`read_attachment_table`/`export_workbook` produced V1 `6b4d7ecb…` / V2 `b2f7d880…` (SUM 25, charts 0→1, SHA verified); one-time `pwd` approval-bound `inspect_project_directory` passed; permissions isolation confirmed (`sandbox_admin` 200, `sandbox_runner`/`sandbox_approver` 403 on `default`). **ISS-03 residual P0-BLOCKER unchanged** for live revocation, concurrent in-turn execution, general shell escalation and untrusted tenants.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** two-directory `save_source`/`read_source` restore (`src/main.py`=24518, `tests/main.py`=81234); one-time `pwd` approval isolated across runs (4 cross attempts 409 `control_turn_closed`, A completed with path, B denied without); stale session 401 and mid-approval disable → `IAM_DENY`; `sandbox_approver` 403 `workbench_access_pending` on admin's pending run. **ISS-03 residual P0-BLOCKER unchanged** for two simultaneous pending approvals (single-sandbox capacity), native persistent threads, general shell escalation and untrusted tenants.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** `sandbox.audit` permission verified assignable (workspace roles) but not delegable, held only by admin; runner/approver 403 `workbench_access_pending`, anon 401, cross-workspace 404/403, ordinary detail 403 `CONVERSATION_OWNER_MISMATCH`; audit `sandbox.summary_read` records `found=false` on authorized miss; summary has no prompt/reply/principal/token/handle/trace. **ISS-03 residual P0-BLOCKER unchanged** for two simultaneous pending approvals, native persistent threads, general shell escalation and untrusted tenants.
