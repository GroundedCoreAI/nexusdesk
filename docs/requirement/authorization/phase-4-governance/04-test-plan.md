# Phase 4 — Governance: Test plan

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [technical design](03-technical-design.md).

## Scope and fixtures

Use synthetic tenants, businesses, workspaces, users and resources. Run pure evaluator cases and targeted PostgreSQL cases using isolated Docker fixtures. Use local stub transports and fake model captures where a consumer exists. Advance expiry with the fixture clock rather than waiting. Scope CI and performance measurements as evidence outside acceptance gates.

## Cases

| ID | Invocation | Expected evidence | Trace |
|---|---|---|---|
| P4-UT-01 | Pure contract fixture for Scoped decision explorer | Decode a cursor bound to scope A under scope B; assert the same unavailable result as a missing cursor target. | FR-1, AC-1 |
| P4-IT-01 | Synthetic API/worker fixture for Scoped decision explorer | Seed tied timestamps, foreign scope and expired rows; page across two pages, probe foreign correlation ID, and export as audit operator. Assert stable ordering, expiration and no private payload. | FR-1, AC-1 |
| P4-UT-02 | Pure contract fixture for Atomic bulk administration | Change batch digest or revision after preview; assert validation denies prior to any write. | FR-2, AC-2 |
| P4-IT-02 | Synthetic API/worker fixture for Atomic bulk administration | Preview two grants, fault item 2, assert zero new grant rows, unchanged revision, one failed audit; retry clean and assert two rows, one revision bump and refreshed decision. | FR-2, AC-2 |
| P4-UT-03 | Pure contract fixture for Simulation and alerts | Compare equal and changed reason codes without a transport; scope B probing A returns unavailable. | FR-3, AC-3 |
| P4-IT-03 | Synthetic API/worker fixture for Simulation and alerts | Invoke internal comparison twice; assert parity and no live Tool call. Drive each named trigger twice within its fixture coalescing window and assert one scoped alert per trigger. | FR-3, AC-3 |
| P4-UT-04 | Pure contract fixture for Emergency authorization | Same requester/approver, wrong scope or expired timestamp cannot issue an emergency grant. | FR-4, AC-4 |
| P4-IT-04 | Synthetic API/worker fixture for Emergency authorization | With separate strongly authenticated actors, approve and use one exact fixture. Assert one use alert, append-only audit, independent reviewer entry and expiry/revocation before next access. Writer cannot rewrite prior records. | FR-4, AC-4 |
| P4-CM-01 | Startup, rollout and rollback | Test each 03 mode with missing principal, invalid scope, stale revision, decision-store fault and unavailable ledger. Verify readiness denial, shadow parity, off rollback and row retention. Exercise clean/populated migration when applicable. | FR-1, AC-1; 03 modes |
| P4-CM-02 | Sample one ALLOW and one DENY plus a management mutation | Validate every field in the shared decision contract, actual matched IDs where applicable, correct scope/revision and absence of private payload; verify redacted export where in scope. | FR-1, AC-1; 03 audit |

Execute relevant Phase 0/1 regressions and record actual node IDs and results in 06.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

**Governance delegation fixture:** Give a sub-administrator authority for workspace A only. Assert governance actions within A succeed, the same calls for workspace B deny before mutation, and emergency self-approval denies even inside A.

The implemented acceptance fixture uses the reviewed v1 Ticket Lookup grant evaluator for P4-IT-03 with committed operational sources. It uses the [emergency runbook](emergency-runbook.md) with injected verifier and resource checks for P4-IT-04. A browser exercise uses a controlled API to verify the console flow. The real FastAPI and PostgreSQL exercise covers the backend authorization boundary.

The review follow-up adds a 60-attempt boundary burst against PostgreSQL, pure exact-window tests, fail-closed Enforce startup, registered HTTP emergency lifecycle, concurrent single-use coverage, and migration with populated previous-candidate quota and emergency history. The five lane test files under `backend/tests/test_authorization_phase4_*.py` preserve the original scenario function names.
