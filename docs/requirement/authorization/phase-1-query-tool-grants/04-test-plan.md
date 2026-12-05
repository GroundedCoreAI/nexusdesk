# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## 1. Scope and principles

Use synthetic fixtures, controlled time, a fake model and Docker PostgreSQL. Additive tables in existing PostgreSQL are allowed; no new service/deployment. See [06](06-test-report.md) for the executed subset and remaining verification. Performance, capacity, CI provenance and traffic volume are not gates.

## 2. Environment and fixtures

Create U1/U2, tenants T1/T2, businesses/workspaces W1/W2, all roles, one exact allowlist row, one malformed/ambiguous mapping, disabled and version-mismatched resources, active/expired/revoked grants, ROLE ALLOW + USER DENY, non-admin/admin actors, concurrent runs and `P1-FIX-NONREAD` (non-read manifest, write-capable handler stub and proposal path). Use a controlled expiry fixture duration, not a production constant.

## 3. Unit tests

| ID | Case | Expected assertion | Trace |
|---|---|---|---|
| P1-UT-01 | Parse exact keys and resolve one active mapping. | Canonical grammar accepts only one active mapping; malformed/encoded/ambiguous/unavailable/version-mismatched inputs return named reasons. | FR-1, AC-1 |
| P1-UT-02 | Evaluate grant identity/lifecycle and admin boundary. | Non-admin has no mutation; duplicate seed is idempotent; ROLE/USER DENY wins; ACTIVE expiry precedes replacement; audit schema is complete. | FR-2, AC-2 |
| P1-UT-03 | Feed each of the five cumulative check failures and a positive query. | Only all-five-pass reaches handler; each failure yields its reason and zero handler calls; non-read fixture is denied. | FR-3, AC-3 |
| P1-UT-04 | Compare immutable baseline fields with mutated live fields/revision. | Role, grant, config, resource and expiry mutations trigger live revalidation; runs cannot exchange bindings; UI-open does not create baseline. | FR-4, AC-4 |
| P1-UT-05 | Classify named shadow scenarios and rollback. | Taxonomy is deterministic; unsafe allow/mix-up/bypass block enforce; explainable extra deny remains deny; flag rollback retains data. | FR-5, AC-5 |
| P1-UT-06 | Build tenant A/B decision records. | B cannot use A’s grant; record has B scope and required fields without secret/payload. | FR-2–FR-4, AC-6 |

## 4. Integration tests

| ID | Case | Steps and observable assertion | Trace |
|---|---|---|---|
| P1-IT-01 | Allowlist resolution | Resolve every appendix row; submit malformed, encoded, duplicate, disabled and version-mismatched keys. Assert one active resolution only for reviewed rows and zero handler calls for negatives. | FR-1, AC-1 |
| P1-IT-02 | Admin seed/lifecycle | Call seed unauthenticated/non-admin and admin twice; expire/revoke; add ROLE ALLOW + USER DENY and replacement. Assert no unauthorized rows, idempotent counts, deny precedence, EXPIRED transition and audit fields. | FR-2, AC-2 |
| P1-IT-03 | Cumulative enforcement | Run missing IAM/policy/grant/Profile/scope, positive query and `P1-FIX-NONREAD` in off/shadow/enforce. Assert only positive query handler executes and all other invocations are zero. | FR-3, AC-3 |
| P1-IT-04 | Snapshot/live revalidation | Open UI, send first message, mutate each live field/revision, expire context and resume two runs. Assert baseline timing, current revision comparison, run-specific immutable fields and denial after each mutation. | FR-4, AC-4 |
| P1-IT-05 | Shadow/cutover | Execute each named scenario; inject new allow, principal/scope mix-up, bypass, explainable extra deny and ledger failure. Assert taxonomy, enforce blocking and flag-only rollback with retained grants/audits. | FR-5, AC-5 |
| P1-IT-06 | Grant isolation | Seed identical resource only for T1/W1; call as T2/W2. Assert denial before handler and decision record scoped to T2/W2. | FR-2–FR-4, AC-6 |

## 5. Common checks

| ID | Check | Observable assertion | Trace |
|---|---|---|---|
| P1-CM-01 | Migration and rollback | Upgrade populated DB; compare grant/audit/revision row counts; perform flag rollback and verify retention; run guarded downgrade only in empty/pre-grant or approved-export fixture. | FR-2, FR-5 |
| P1-CM-02 | Audit and public output | Sample management and decision records and RunView; required fields exist, credentials/prompt/protected payload do not. | FR-2–FR-4 |
| P1-CM-03 | Allowlist/handler inventory | Enumerate 08 appendix; every active grant resolves to exactly one active Tool/version; non-read and unlisted Tools have no grant/handler path. | FR-1, FR-3 |

## 6. Regression and exit criteria

Run existing runtime admission, worker retry/resume, ticket lookup, Tool gateway policy/harness/ledger and identity permission suites. P0 unauthorized disclosure/data loss and P1 wrong authorization, missing audit or invalid rollback block. All applicable UT/IT/CM and AC pass; skips remain explicit. Produce `06-test-report.md` only after execution.
