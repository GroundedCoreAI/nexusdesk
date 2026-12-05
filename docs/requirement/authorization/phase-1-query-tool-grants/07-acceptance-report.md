# Phase 1 — Acceptance report

> Status: Passed — owner signed full acceptance on 2026-12-05
> Date: 2026-12-05 (Asia/Shanghai)
> Basis: [Acceptance plan](05-acceptance-plan.md), [executed tests](06-test-report.md), and [independent review](10-development-test-review.md)
> Acceptance owner and executor: JackChow
> Accepted candidate: branch `codex/authorization-phase-1` working tree based on integration `2ada9dd5c7918f1e521418bc8a870b52ca6c324f`; backend binary diff SHA-256 `87a6c3408bb1ebb403b34b1e65c5035bff793fe9225e4ca0b31cbe4861ab5027`.

The Phase 0 dependency is merged and accepted. JackChow approved the Phase 1
ticket lookup grant for viewer and operator effective 2026-12-05. Local
verification exercised the synthetic readiness reference on an isolated
database. The re-review recorded in `10-development-test-review.md` closed all
P1/P2/P3 findings and left three non-gate evidence limits. The owner has
reviewed those limits and hard gate C1 and records a full pass for the accepted
candidate.

| Gate | Local follow-up | Evidence and limits |
|---|---|---|
| A1 | Pass (owner-acknowledged limit) | Exact and ambiguous/disabled key tests and approved manifest parity. Some negatives are isolated resolver cases rather than live dispatch cases; the owner accepts this as a non-gate evidence limit. |
| A2 | Pass | Authenticated and rejected seed/revoke outcomes, idempotent provisioning, USER DENY precedence, expiry replacement and CLI transport tests. |
| A3 | Pass for tested matrix | All three modes cover policy and ledger faults, legacy IAM/Profile behavior, owner/scope denial, missing grant and proposal/write/approval. Deployed enforce startup and an enforced query are covered separately; most matrix rows use controlled dispatcher fixtures. |
| A4 | Pass (owner-acknowledged limit) | Concurrent UI opens create no runs; first messages persist unique baselines. Publication, role, grant, resource disablement and TTL have targeted evidence. The full two-run resume sequence combines Phase 0 retry and separate Phase 1 freshness evidence; the owner accepts this composed evidence as a non-gate limit. |
| A5 | Pass | Synthetic readiness flow, enforce allow and deny after clearing readiness, off restart, comparison fault injection and rollback retention. |
| A6 | Pass | Cross-tenant, business and workspace calls deny before dispatch and decisions identify the attempted scope. |
| C1 | Pass (owner acknowledgement) | Tested isolation and no-dispatch matrix pass. The owner has reviewed the A1/A4 evidence limits and acknowledges the hard gate as closed. |
| C2 | Pass | Clean upgrade, empty downgrade/re-upgrade, populated downgrade refusal, and retained grants/audits on off rollback. |
| C3 | Pass for tested outcomes | Admin and audit field assertions, injected policy and ledger failures, and readiness checks passed. Rejected management audit entries omit unavailable subject/resource identity by design. |

| Acceptance owner | Executor | Date | Decision |
|---|---|---|---|
| JackChow | JackChow | 2026-12-05 | Passed (full acceptance) |

The accepted candidate is bound to the DTR follow-up regression: `132 passed, 25 warnings` on a fresh PostgreSQL 17 database at `0084_authorization_grants`.
Lint, format, architecture, patch-integrity and migration-head gates passed.
Evidence limits are recorded in §10 of `10-development-test-review.md` and were
reviewed by the owner before this decision.

Mode defaults to `off`. This acceptance record grants no high-risk production
approval. Production enablement requires a separate approval bound to the
candidate, tenant scope, evidence and revocation conditions.

Owner signature: JackChow, 2026-12-05.
