# Phase 0 — Identity and enforcement prerequisites

> Status: Phase 0 implementation and local acceptance recorded in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## 1. Scope and principles

Use synthetic fixtures, controlled time, a fake model and Docker PostgreSQL. “No new infrastructure” permits additive tables in the existing database but no new service/deployment. Tests are planned, not executed. Performance, capacity, CI provenance and traffic volume are not gates.

## 2. Environment and fixtures

Create users U1/U2, tenants T1/T2, businesses/workspaces W1/W2, all three roles, one owned and one unresolved historical conversation, a bound run, a disabled resource, a query Tool, a proposal/write Tool, a direct-gateway fixture and an injectable ledger failure. Use a test expiry setting (for example 5 minutes) and controlled clock; do not assert a production default.

## 3. Unit tests

| ID | Case | Expected assertion | Trace |
|---|---|---|---|
| P0-UT-01 | Call binding validator with matching server identity, spoofed principal, mismatched scope and unresolved owner. | Returns success only for the matching tuple; returns `IDENTITY_MISMATCH`, `CONVERSATION_OWNER_MISMATCH`, `OWNER_UNRESOLVED` respectively. | FR-1, AC-1 |
| P0-UT-02 | Serialize/restore a complete run binding, then remove tenant or workspace and attempt tenant-only fallback. | Round trip preserves every field; incomplete/conflicting payload returns `RUN_SCOPE_MISSING`/`RUN_SCOPE_CONFLICT`; handler is not selected. | FR-2, AC-2 |
| P0-UT-03 | Feed allow/deny results and ledger outcome into each inventory adapter. | Deny never invokes handler; missing hook is `ENTRYPOINT_UNGATED`; failed ledger write is `LEDGER_WRITE_FAILED`. | FR-3, AC-3 |
| P0-UT-04 | Evaluate viewer/operator/admin against query, proposal and write manifests; remove `ticket.read` from a test-only viewer fixture in off/shadow. | Missing permission returns `MISSING_PERMISSION`, persists a denial and makes zero handler calls. Only query manifest with existing permissions passes; non-query returns `RESOURCE_NOT_QUERY_ONLY`. | FR-4, AC-4 |
| P0-UT-05 | Validate `off`, `shadow`, Phase 0 `enforce` rejection and an unknown value against the decision table. | Exactly the table outcome occurs; unknown values fail settings validation; not-ready enforce returns `ENFORCE_NOT_READY`. | FR-5, AC-5 |
| P0-UT-06 | Build an allow and cross-tenant decision record. | Required fields are present; credentials, prompt and protected payload are absent. | FR-1, FR-3, AC-6 |

## 4. Integration tests

| ID | Case | Steps and observable assertion | Trace |
|---|---|---|---|
| P0-IT-01 | Identity/ownership | Persist U1/T1/W1 binding; call as U2 or T2; call unresolved history; call as U1. Assert named denial, zero handler calls for negatives and success for the matching tuple. | FR-1, AC-1 |
| P0-IT-02 | Worker durability | Queue a bound run, restart worker, retry, then delete one binding field. Assert restored fields equal the original and incomplete retry has no business write/read side effect. | FR-2, AC-2 |
| P0-IT-03 | Inventory coverage | Invoke every row in the 08 appendix through allow and deny fixtures, including direct gateway. Assert each reachable row emits policy/ledger evidence and denied rows invoke zero handlers. | FR-3, AC-3 |
| P0-IT-04 | Existing permission boundary | Run viewer/operator/admin against query and proposal/write fixtures. Assert only the permitted query reaches handler and every other case has the expected reason code. | FR-4, AC-4 |
| P0-IT-05 | Mode/readiness and ledger failure | Start each mode, submit unknown mode, reject enforce regardless of any client readiness claim, then inject ledger failure in off/shadow. Assert startup/reload rejection point and fail-closed execution. | FR-5, AC-5 |
| P0-IT-06 | Tenant/workspace isolation | Grant identical synthetic query context to T1/W1, call from T2/W2 with crossed payload. Assert denial, zero handler calls and a record scoped to the attempted server identity. | FR-1, FR-3, AC-6 |

## 5. Common checks

| ID | Check | Observable assertion | Trace |
|---|---|---|---|
| P0-CM-01 | Migration and rollback | Upgrade populated DB; verify row counts; perform flag-only rollback and verify bindings/audit rows remain. Run guarded downgrade only in the empty/pre-grant fixture and record the gate. | FR-1, FR-5 |
| P0-CM-02 | Decision record and public RunView | Sample a ledger row and RunView; required decision fields exist only in the ledger and no credential/internal payload appears publicly. | FR-2, FR-3 |
| P0-CM-03 | Inventory contract | Enumerate the 08 inventory artifact and compare reachable adapters; fail if a reachable path lacks policy hook, ledger evidence or disposition. | FR-3 |

## 6. Regression scope

Existing runtime admission, worker retry/resume, ticket lookup, Tool gateway policy/harness/ledger and identity permission suites. Record exact node IDs during implementation.

## 7. Defects and exit criteria

P0 unauthorized disclosure/data loss and P1 wrong authorization, missing audit or invalid rollback block. All applicable UT/IT/CM and AC pass; skips and environment gaps remain explicit. Produce `06-test-report.md` only after execution.

## Coordination round 1 test applicability

Successful ready-enforce belongs to Phase 1, so it is not a skipped Phase 0 safety test. In Phase 0 both off/shadow must reject identity, policy, query-only, scope and ledger failures. No new grant comparison is claimed before the evaluator exists. Inventory tests must exercise real public adapters or their actual dispatch entry functions, not merely assert that an inventory string list matches itself. A disabled route must prove zero upstream/handler calls; non-executing simulation must prove no upstream call. Target only tests affected by subsequent changes; retain previous passing evidence with the source diff explained.
