# Sandbox v2 · Phase 2 · Own and recover sandbox attempts — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess attempt and cleanup ledger with admission and recovery evidence. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 1](../phase-1-deployment-images/05-acceptance-plan.md).

Environment · PostgreSQL, two Workers, disposable instances, unrelated sentinel and dropped-response fixture. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Race two workers for one attempt and queue a second at capacity | One create receipt for the winning attempt, no instance for a cancelled queue entry | AC-1 | P2-IT-01 |
| A2 | Drop create and command acknowledgements separately and restart the owner | No second create or repeated effect, no sentinel deletion, stale epoch rejected | AC-2 | P2-IT-02 |
| A3 | Cancel a long job, drop destroy acknowledgement and query original endpoint | One terminal event. Capacity returns only on confirmed absence, with no late result | AC-3 | P2-IT-03 |

## 4. Manual check

A3 · Confirm the operator can distinguish a completed task awaiting cleanup from a task still executing.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Migrate clean and populated databases. Preserve the 0114 index and verify a stale worker cannot finalize another attempt | P2-CM-01 |
| C2 | Stop admissions and retain the reconciliation worker, records and capacity holds until absence is proven. Do not downgrade away unresolved rows. | P2-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
