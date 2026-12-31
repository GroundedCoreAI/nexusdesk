# Sandbox v2 · Phase 2 · Line B acceptance record

> Local self-check complete, live acceptance pending · 2026-12-27 · [Acceptance plan](05-acceptance-plan.md) · [Tests](06-test-report.md)

## 1. Scope and owner

Codex performed a developer self-check of the ledger and worker at 64e507ad plus local changes. Phase 1 dedicated host qualification and live SDK fault evidence remain outstanding. No production route or untrusted tenant execution was enabled.

## 2. Environments

| Environment | Evidence |
|---|---|
| Docker PostgreSQL 17 and synthetic client | A1–A3, C1–C2 in the test report |
| Retained Quickstart on 46437 | qa-sbv2b-1798349674423, healthy app only replacement, HTTPS 200 and authenticated readiness. PostgreSQL and mock-business IDs unchanged. No environment drift. |

## 3. Functional checks

| ID | Local decision | Evidence |
|---|---|---|
| A1 | Pass with simulated client | P2-IT-01. Deployed transactional smoke verified duplicate submission, one active slot and queued cancellation. |
| A2 | Pass with simulated client | P2-IT-02. One effect, stale writer denied, ambiguous matches retained. |
| A3 | Pass with simulated client | P2-IT-03. Interrupt and unknown hold survived late completion. |

Manual check A3. The deployed progress projection distinguished cancelled/pending from cancelled/verified. The smoke transaction was rolled back and no fixture row remained.

## 4. Hard gates

| ID | Local decision | Evidence |
|---|---|---|
| C1 | Pass | P2-CM-01 and deployed 0123 with both new tables and original sandbox_reservation |
| C2 | Pass | P2-CM-02. Admissions default off. The original endpoint client must remain available to reconcile. |

## 5. Outstanding work

| ID | Status | Owner and due point |
|---|---|---|
| L1 | pending_env | Line A supplies a qualified disposable Linux service and pinned image. Line B must bind the real client and repeat A1–A3 with independent receipts before full Phase 2 acceptance. |

## 6. Decision

Local Line B scope passed. Full phase acceptance remains pending L1. The implementation requires independent review of migration, ownership and runtime boundaries before release. Production routing and untrusted execution require separate authorization.

| Owner and executor | Date | Target | Evidence |
|---|---|---|---|
| Codex, developer self-check | 2026-12-27 | 64e507ad plus working tree, image 6f2fdd70c175 | [Test report](06-test-report.md), L1 |

## 5. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | Pass (simulated remote) | 266 passed backend run including `TestLifecycle.test_race_and_queue` and `test_shared_quota` |
| A2 | Pass (simulated remote) | `test_lost_receipts`, `test_restart_fences_owner`, `test_quarantine`; live SDK lost-ack evidence still `pending_env` |
| A3 | Pass (simulated remote) | `test_cancel_late_and_hold`, `test_running_deadline`; local SDK cancel probe confirms `commands.interrupt` 229 ms and destroy 404 |
| C1 | Pass (fresh + retained DB) | Fresh DB `nexusdesk_sandbox_v2_check` and retained DB both at `0124_codex_artifacts` |
| C2 | `pending_env` | Drain/rollback rehearsal belongs to Phase 9 |

**Blocking issues in this phase:** ISS-10 **P0-BLOCKER (live acceptance only)** — real SDK fault injection missing; ISS-06 P2 — `Sandbox.kill()` vs `commands.interrupt()` semantics. **Decision: local ledger pass, live acceptance not passed.**

## Local retest addendum · 2026-12-27

ISS-10 real SDK receipt drops passed locally with a surviving sentinel. ISS-06 used command interruption. Dedicated worker recovery remains pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-10 locally closed**: real SDK dropped-202/dropped-204 fault injection passed (`outcome=local_pass`), unique owned handle recovered, sentinel survived, cleanup `404_and_empty`.
- **ISS-06 closed**: `commands.interrupt` with live execution ID (277 ms), instance preserved.
- **Remaining P0-BLOCKER**: dedicated Linux worker recovery with independent observer.
- **Decision: local blockers cleared; live Phase 2 acceptance still pending dedicated target.**

**2026-12-29 round 3:** real SDK dropped-receipt recovery and sentinel survival reproduced locally; no new local blocker. Production 4-Worker race/lost-receipt rehearsal with independent observer remains **P0-BLOCKER (pending_env)**.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — Server SDK receipt loss after 202 and 204 passed with a surviving sentinel and verified cleanup. Worker takeover remains pending.

**Independent QA verification · 2026-12-29 22:25:** local receipt/interaction trials and 278 targeted tests re-passed. **Cross-Worker recovery and live production fault injection remain P0-BLOCKER**; live Phase 2 acceptance still pending.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — On the server, four concurrent recovery workers competed after owner lease expiry. One uncertain receipt was recorded. The stale owner was fenced. Process-level failover remains unverified.

**Independent live business acceptance · 2026-12-30:** QA business Runs and ownership isolation passed on 129/120. **Process-level worker failover, production in-flight drain and rollback rehearsal remain P0-BLOCKER (ISS-09);** full Phase 2 live acceptance still requires independent sign-off.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` per-Run ownership and `receipt_trial` `local_pass` verified; isolated SIGKILL and drain rehearsals accepted from `09-consolidated-process-report.md`. **Decision: QA recovery scope passed; process-level takeover and production in-flight drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** sandbox lifecycle and abnormal recovery passed with 0 non-terminal runs in both workspaces; isolated SIGKILL/drain evidence accepted. **Decision: QA recovery scope passed; process-level cross-Worker failover and production drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** 0 non-terminal runs after all focused tests; revocation terminated the pending run as `IAM_DENY` with verified cleanup path. **Decision: QA recovery scope passed; process-level cross-Worker failover and production drain/rollback remain P0-BLOCKER (ISS-09).**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** owner-side cleanup receipts after stream disconnect verified through API and console; 0 non-terminal runs. **Decision: QA recovery scope passed; process-level cross-Worker failover, host partition and production drain/rollback remain P0-BLOCKER (ISS-09).**
