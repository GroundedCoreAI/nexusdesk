# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## 1. Scope and responsibility

One acceptance owner may also execute verification. No separate UAT or multi-role signatures. Phase 1 acceptance does not itself authorize high-risk production enablement.

## 2. Preconditions and environment

Phase 0 acceptance is recorded for the dependency SHA; synthetic Docker PostgreSQL fixture is available; applicable tests pass; no P0/P1 is open; target SHA is recorded.

## 3. Functional acceptance

| ID | Steps | Pass criterion | Evidence / trace |
|---|---|---|---|
| A1 | Execute P1-IT-01 for every 08 allowlist row and all malformed/ambiguous/disabled/version cases. | Exactly one active reviewed mapping resolves; all negative cases fail closed with zero handler calls. | AC-1, P1-IT-01, 06 report |
| A2 | Execute P1-IT-02 as unauthenticated, non-admin and admin; repeat seed and lifecycle mutations. | Trust boundary, idempotency, deny precedence, expiry transition and audit fields all pass. | AC-2, P1-IT-02, 06 report |
| A3 | Execute P1-IT-03 across five missing-check cases, positive query and non-read fixture in all modes. | Only the fully authorized read query executes; all other handlers execute zero times. | AC-3, P1-IT-03, 06 report |
| A4 | Execute P1-IT-04 and inspect UI-open/first-message timing plus two concurrent runs. | Immutable/live boundary and revision revalidation behave as specified; no run binding exchange or stale allow. | AC-4, P1-IT-04, 06 report |
| A5 | Execute P1-IT-05 and inspect every mismatch category, ledger failure and flag rollback. | Unsafe allow, mix-up and bypass block enforce; explainable extra deny remains deny; grants/audits remain after rollback. | AC-5, P1-IT-05, 06 report |
| A6 | Execute P1-IT-06 with identical key in T1 and T2. | T2 denial occurs before handler and record contains T2/W2 scope without secrets. | AC-6, P1-IT-06, 06 report |

## 4. Key manual checks

1. Review each 08 allowlist row for mapping evidence, subject/effect/condition, approver and effective date; unapproved rows cannot seed.
2. Read one management audit row and one decision row; confirm required fields and no credentials/prompt/protected payload.
3. Confirm mode and seed operations cannot be controlled by client/model input and that non-read fixture remains unreachable.

## 5. Hard gates

| ID | Gate | Evidence |
|---|---|---|
| C1 | No tenant/business/workspace grant leakage or denied handler execution. | A1, A3, A4, A6 and corresponding assertions |
| C2 | Migration and flag rollback preserve grant/audit/revision data; guarded downgrade rule is evidenced. | P1-CM-01, A5 |
| C3 | Admin trust boundary, audit completeness, secret-free output and ledger fail-closed behavior. | P1-IT-02, P1-CM-02, A3/A5 |

Performance, capacity, CI provenance and real/historical traffic samples are not gates. Five-business-day shadow observation is advisory only. High-risk enablement requires a separate approval bound to SHA, tenant scope, evidence and revocation conditions.

## 6. Decision and record

Pass requires evidence for every applicable A/C and no P0/P1. Conditional pass is limited to non-gate P2/P3 with owner/date. Missing evidence is pending, never pass. After execution produce `07-acceptance-report.md` with one acceptance record.

| Owner | Executor | Date | Target SHA | Decision | Evidence / remaining items |
|---|---|---|---|---|---|
| JackChow | JackChow | 2026-12-05 | backend binary diff SHA-256 `87a6c3408bb1ebb403b34b1e65c5035bff793fe9225e4ca0b31cbe4861ab5027` | Passed (full acceptance) | See 07 and §10 of 10; documented evidence limits acknowledged. Production enablement is separate. |
