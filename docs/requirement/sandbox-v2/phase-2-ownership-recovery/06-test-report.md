# Sandbox v2 · Phase 2 · Line B test report

> Local execution complete · 2026-12-27 · Codex · [Test plan](04-test-plan.md) · 64e507ad plus local changes

## 1. Scope and environment

macOS, Python 3.12 and isolated Docker PostgreSQL 17 with pgvector. Independent async connections and synthetic lifecycle receipts. No inference, external SDK effects, production credentials or tenant data. Test names below refer to backend/tests/test_codex_sandbox_runs.py unless stated otherwise.

## 2. Execution summary

13 lifecycle tests and 15 sandbox regressions passed. No skips. Live fault injection remains deferred by the Line B scope decision. The full repository suite remains with CI.

## 3. Unit scenarios

| ID | Scenario | Evidence | Environment | Result |
|---|---|---|---|---|
| P2-UT-01 | Fingerprint and actor/tenant conflicts | TestLifecycle.test_race_and_queue | PostgreSQL | Pass |
| P2-UT-02 | Duplicate matches across pages | test_duplicate_pages and TestLifecycle.test_quarantine | Synthetic client and PostgreSQL | Pass |
| P2-UT-03 | Late completion | TestLifecycle.test_cancel_late_and_hold | PostgreSQL | Pass |

## 4. Integration scenarios

| ID | Scenario | Evidence under TestLifecycle | Result |
|---|---|---|---|
| P2-IT-01 | Racing admissions and queue cancellation | test_race_and_queue, test_shared_quota | Pass with simulated remote |
| P2-IT-02 | Lost receipts, restart and epoch fencing | test_lost_receipts, test_restart_fences_owner, test_missing_receipt_and_empty_listing, test_quarantine | Pass with simulated remote |
| P2-IT-03 | Cancel, deadline and lost destroy | test_cancel_late_and_hold, test_running_deadline, test_wrong_deployment_cannot_reap, test_timeout_and_drift | Pass with simulated remote |

## 5. Common checks

| ID | Scenario | Evidence | Environment | Result |
|---|---|---|---|---|
| P2-CM-01 | Forward migration and fencing | Fresh head and 0122 with one synthetic sandbox_jobs row upgraded to 0123. sandbox_reservation and row retained. Both restart cases rejected stale completion. | PostgreSQL 17 | Pass |
| P2-CM-02 | Rollback | Empty 0123 downgraded and upgraded. Populated downgrade rejected with Retain Codex execution evidence and revision unchanged. test_success_and_rollback and restart tests cover disabled admissions. | PostgreSQL 17 | Pass |

## 6. Regression

test_sandbox_business_retest.py, test_sandbox_react.py, test_sandbox_simulation_checks.py and test_opensandbox_adapter.py passed with 16 existing SDK proxy deprecation warnings.

## 7. Defects and corrections

| ID | Severity | Observation | Correction and verification |
|---|---|---|---|
| D1 | Test setup | Three legacy tests stopped at a stale script hash | Verified fixture.sha256, updated test pin and reran all three |
| D2 | Test setup | Mutating the deadline for a timeout test triggered the intended fingerprint conflict | Used a real one-second deadline with a stalled command and reran |

## 8. Residual risks

Line A must supply a qualified disposable host and approved image before real SDK testing. Synthetic tests cannot prove host enforcement. Repository-wide source formatting found 37 unrelated files. Changed Python files passed individually.

## Appendix A · Local output

```text
13 passed in 2.14s
15 passed, 16 warnings in 11.47s
All checks passed!
6 files already formatted
architecture gate passed
```

## 6. Local Docker verification (2026-12-27, independent run)

Dedicated PostgreSQL 17 (pgvector) database `nexusdesk_sandbox_v2_check` created fresh and migrated to head `0124_codex_artifacts` (tables `codex_sandbox_runs`, `codex_sandbox_terminals`, `sandbox_jobs` present). Backend suites including `test_codex_sandbox_runs.py`, `test_sandbox_gateway.py`, `test_sandbox_artifacts.py`, `test_sandbox_business_retest.py` and all phase regressions: **266 passed, 1 skipped** (skip: optional `moto` absent in local venv); `ruff check` on 13 new sandbox modules: **All checks passed**.

| Check | Result | Evidence |
|---|---|---|
| P2-UT-01 / P2-UT-02 / P2-UT-03 | Pass | `test_codex_sandbox_runs.py` (13 lifecycle tests) and 266-passed run |
| P2-IT-01 / P2-IT-02 / P2-IT-03 | Pass with simulated remote | Same suite; live SDK fault injection remains `pending_env` |
| P2-CM-01 | Pass (fresh DB) | Fresh migration to `0124_codex_artifacts`; retained Quickstart DB also `0124_codex_artifacts` |
| P2-CM-02 | `pending_env` | Rollback/drain rehearsal belongs to Phase 9 |

Real SDK ownership checks over local Docker: correlation_id metadata round-trip, paginated `list_sandbox_infos` unique owned match, `get_sandbox_info` after destroy → 404 (or `SANDBOX_NOT_FOUND`), and post-cleanup listing empty. No sentinel or foreign instance was touched.

### Issues and blocking levels

| # | Level | Issue | Impact / action |
|---|---|---|---|
| ISS-06 | P2 | `Sandbox.kill()` terminates the whole sandbox (foreground stream error `ended without a terminal event`, subsequent destroy returns `SANDBOX_NOT_FOUND`); command cancellation requires `commands.interrupt(execution_id)` (verified 229 ms, exit_code -1, destroy 404) | Document/codify correct interrupt API in SDK adapters; no P0/P1 in ledger logic |
| ISS-10 | P0-BLOCKER (live acceptance only) | Lost create/destroy acknowledgement and dropped-response fault injection against the real OpenSandbox SDK remain unobserved; all current evidence uses a synthetic remote | Blocks live Phase 2 acceptance and Phase 3 production routing; requires dedicated Linux fault-injection trial |

## Local retest addendum · 2026-12-27

ISS-10 real SDK receipt drops passed locally with a surviving sentinel. ISS-06 used command interruption. Dedicated worker recovery remains pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-10 | **Locally closed** | P0-BLOCKER → dedicated worker recovery only | `qa/opensandbox/receipt_trial.py --record …/receipts.jsonl` exit 0, `outcome=local_pass`: dropped 202 after create and 204 after delete, fresh manager recovered one uniquely owned handle (`11b71259-…`), `interrupt_ms=277`, `post_dropped=202`, `cleanup=404_and_empty`, separate sentinel survived |
| ISS-06 | **Closed** | P2 → none | `commands.interrupt(execution_id)` terminated a running execution while preserving the instance |
| Ledger/drain regressions | **Pass** | none | Backend suites on fresh PG17 DB `0124_codex_artifacts`: 268 passed, 0 skipped |
| Dedicated worker recovery | Open | **P0-BLOCKER (live acceptance)** | Requires deployed worker + independent observer on dedicated Linux |

Post-trial API list empty; no leftover sandbox containers.

## Independent retest · 2026-12-29 (round 3)

`receipt_trial.py` re-passed (`outcome=local_pass`, `cleanup=404_and_empty`, sentinel survived); `interaction_trial.py` 6/6 with all cleanup 404; targeted ledger/gateway/artifact suites within 278 passed, 0 skipped; gateway instance list empty. ISS-10 and ISS-06 remain locally closed. Dedicated worker recovery with an independent observer and 4-Worker production fault injection remain **P0-BLOCKER (pending_env)** per `server-e2e-integration-test-plan.zh-CN.md` IT-D4.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server SDK receipt loss after 202 and 204 passed with a surviving sentinel and verified cleanup. Worker takeover remains pending.

## Independent QA verification · 2026-12-29 22:25

Local `receipt_trial.py` re-passed (`local_pass`, dropped 202/204, sentinel survived, `404_and_empty`); `interaction_trial.py` 6/6 with cleanup 404; targeted ledger suites within 278 passed, 0 skipped; gateway list empty. Server-side lost-receipt evidence for correlation `0f131e3f…` accepted from `09-consolidated-process-report.md`. ISS-10 locally closed; **cross-Worker takeover and production 4-Worker fault injection remain P0-BLOCKER (ISS-03/ISS-09, pending_env)**.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — On the server, four concurrent recovery workers competed after owner lease expiry. One uncertain receipt was recorded. The stale owner was fenced. Process-level failover remains unverified.

## Independent live business acceptance · 2026-12-30

Real business Runs completed on 129/120 across distinct sandbox instances (Excel V1 `9ad809bd…`, V2 `e099508a…`; approve `71ccad53…`, deny/cancel; source `1d37c53e…` → `61d93753…`), each bound to one Run/conversation owner with cross-account isolation verified (`CONVERSATION_OWNER_MISMATCH` for admin, 403 for approver). Local `receipt_trial` `local_pass`; server lost-receipt evidence in `09-consolidated-process-report.md` and 4-Worker competition in `09-consolidated-process-report.md`. **Process-level failover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 11:00 (round 6):** local `receipt_trial` re-passed (`local_pass`, sentinel survived, `404_and_empty`), `desktop_trial` 3/3, `interaction_trial` 6/6, local gateway empty. On 129 `default`, five business Runs (`d28f205c…`, `239ebe06…`, approve/deny/interrupt) completed with per-Run ownership; `sandbox_runner` and `sandbox_approver` receive 403 `workbench_access_pending` on `default`, `sandbox_admin` 200. Engineering isolated SIGKILL/drain rehearsal accepted from `09-consolidated-process-report.md` (`qa-recovery.a01QalAo` stale owner fenced; `qa-recovery.yLqqzCUu` drain two cancelled receipts). **ISS-10 closed; process-level cross-Worker failover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** sandbox creation/destruction and abnormal recovery verified: 11 completed QA business runs, one interrupted/cancelled and one timed-out orphan all terminal, **0 running/queued runs** in `default` and `sandbox-test`; local `receipt_trial` `local_pass`; server SIGKILL/drain evidence in `09-consolidated-process-report.md`. **ISS-10 closed; process-level cross-Worker failover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** admin observability list total 29 (26 completed, 2 cancelled, 1 failed) with **0 running/queued** after nested restore, concurrency, approval-isolation and revocation runs; revoked run `772c6a64…` terminated `IAM_DENY` without manual intervention and interactions returned `[]`. **ISS-10 closed; process-level cross-Worker failover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** early SSE stream closure on `3deb5785…` (approve path) and `3e296496…` (cancel path) produced `cleanup=verified`, `phase=finished`, `outcome=succeeded`/`cancelled`, 0 artifacts, interactions `[]`; next run `queue_ms` 5 (no leaked reservation); ops summary for all 39 visible runs `cleanup=verified`/`phase=finished`, zero unresolved cleanups. **ISS-10 closed; process-level cross-Worker failover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**
