# Sandbox v2 · Phase 8 · Optimize allocation with optional clean standby — Acceptance

> Proposed · 2026-12-27 · P1 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2.1, 4.1, 5 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess segmented timing report and a decision to retain zero idle or enable a bounded trial. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 5](../phase-5-files-office/05-acceptance-plan.md).

Environment · Two Workers, shared atomic claim state, one pinned policy group, cancellation and store outage fixtures. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Compare cached small input, larger file transfer and delayed model fixtures | P50 and P95 dimensions are interpretable, user wait is separate and Quickstart keeps zero idle | AC-1 | P8-IT-01 |
| A2 | Race workers for one standby and inspect before staging and after completion | One owner, no preloaded user material, used instance destroyed and never reissued | AC-2 | P8-IT-02 |
| A3 | Exercise a miss, queue cancellation, state store loss and a lost claim response | No duplicate instance, no bypass of quota and no user data in a disputed instance | AC-3 | P8-IT-03 |

A measurement-only decision to keep zero idle does not qualify a pool. If the optional pool is deferred, report A2 and A3 as pending and keep it disabled. This does not block Phase 9.

## 4. Manual check

A1 · Confirm that the report separates transfer cost, instance creation and model delay.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Reconcile every idle, claimed, draining and unknown instance against the shared budget. No completed instance returns to idle | P8-CM-01 |
| C2 | Set maximum idle to zero, drain obsolete blank instances by verified ownership, allow active runs to finish and reconcile unknowns. Retain on-demand OpenSandbox execution when safe. | P8-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
