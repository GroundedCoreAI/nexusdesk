# Phase 0 — Identity and enforcement prerequisites

> Status: Phase 0 implementation and local acceptance recorded in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## 1. Scope and responsibility

One acceptance owner may also execute verification. No separate UAT or multi-role signatures. This phase does not authorize Phase 1 or high-risk production capability enablement.

## 2. Preconditions and environment

Synthetic Docker PostgreSQL fixture, applicable tests passed, no open P0/P1, and target SHA recorded. Phase 1 readiness remains blocked until Phase 0 acceptance is recorded.

## 3. Functional acceptance

| ID | Steps | Pass criterion | Evidence / trace |
|---|---|---|---|
| A1 | Execute P0-IT-01 with U1/U2, T1/T2 and owned/unresolved conversations. | Named identity/ownership denials occur before handler/data; matching binding succeeds. | AC-1, P0-IT-01, 06 report |
| A2 | Execute P0-IT-02 across queue, restart and retry, then remove a binding field. | Exact immutable binding restores; incomplete retry has no side effect. | AC-2, P0-IT-02, 06 report |
| A3 | Execute every 08 inventory row and inspect direct-gateway disposition. | Every reachable protected path has policy and ledger evidence; denied paths run zero handlers. | AC-3, P0-IT-03, P0-CM-03, 06 report |
| A4 | Execute query/proposal/write fixtures for each role. | Only an applicable query passes all existing checks; non-query resources are denied. | AC-4, P0-IT-04, 06 report |
| A5 | Execute all Phase 0 mode-table rows, unconditional enforce rejection and ledger-failure injection. | Each row has its specified result and failure is closed at the single documented point. | AC-5, P0-IT-05, 06 report |
| A6 | Execute cross-tenant/business/workspace negative fixture and sample its record. | Denial occurs before handler execution and record contains scope without secrets. | AC-6, P0-IT-06, 06 report |

## 4. Key manual checks

1. Read one allow and one denial record and confirm reason, scope, correlation and no secret/payload.
2. Review the 08 inventory appendix against the reachable adapter list and confirm every row is routed, gated or disabled.
3. Confirm the configured mode cannot be changed by client/model input.

## 5. Hard gates

| ID | Gate | Evidence |
|---|---|---|
| C1 | No identity or tenant/business/workspace leakage and no denied handler execution. | A1–A4, A6 and corresponding assertions |
| C2 | Additive migration and both rollback paths preserve required data and never restore bypass. | P0-CM-01, A5 |
| C3 | No credential exposure; decision records are complete and ledger failure is fail-closed. | P0-CM-02, A3, A5 |

Performance, capacity, CI provenance and real/historical traffic samples are not gates. High-risk enablement requires a separate approval bound to SHA, tenant scope, evidence and revocation conditions.

## 6. Decision and record

Pass requires evidence for every applicable A/C and no P0/P1. Conditional pass is limited to non-gate P2/P3 with owner/date. Missing evidence is pending, never pass. After execution produce `07-acceptance-report.md` with one acceptance record.

| Owner | Executor | Date | Target SHA | Decision | Evidence / remaining items |
|---|---|---|---|---|---|
| Assign before acceptance | May be owner | Not executed | Record actual SHA | Pending | Reference 06 and residual owners/dates |

Phase 1 ready-enforce is out of scope, not missing Phase 0 evidence. Inventory rows may pass through safe explicit disabling with zero upstream calls. This does not permit unbound production Tool execution.
