# Phase 0 — Identity and enforcement prerequisites

> Status: Reviewed planning baseline; implementation and tests not started. Residual gates are recorded in 09-requirements-review.md.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by 馥影.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## Problems to solve

Authenticated request identity is not yet a durable authorization contract across conversation, run and worker. Direct Tool entry points must be inventoried before claiming uniform enforcement, and every protected decision must produce a secret-free decision record.

## Business goals

| Goal | Outcome |
|---|---|
| G1 | Bind every conversation and run to the authenticated principal, tenant, business/workspace and assistant version. Reject spoofed authority, cross-user reuse and unowned historical claims. |
| G2 | Persist the trusted binding before queueing and restore it on retry, resume and worker restart. Missing or conflicting scope denies before handler execution. |
| G3 | Inventory every reachable Tool entry point and route each protected call through policy and ledger, or explicitly disable/gate it. |
| G4 | Map existing permission points to applicable query Tools or mark them not applicable without weakening ExecutionPolicy or handler predicates. |
| G5 | Provide server-owned `authorization.mode=off|shadow|enforce`, default `off`; Phase 0 may not enter `enforce` until the Phase 1 readiness state is installed and reviewed. |

## Success indicators

Each AC has an executable evidence path, all reachable entries are covered by the inventory contract, and no unresolved P0/P1 remains. Performance, capacity, CI provenance and production traffic volume are not acceptance gates.

## Scope

Business queries, platform runtime/status queries and implemented alert queries are candidates only. Knowledge search invocation is conditional on existing access controls; document content permissions and Document ACL are excluded. No business writes, operational execution, shell, approval, arbitrary SQL or organization grants. “No new infrastructure” means no new service or deployment; additive tables in the existing PostgreSQL database, security/audit persistence and grant administration are in scope as control-plane operations, not user-granted business writes.

## Risks and constraints

Historical ownership is backfilled only from the evidence precedence in the technical design; unresolved rows remain unowned. Rollback must retain identity, ledger and audit protections and must never restore an insecure legacy path. High-risk production enablement remains a separate approval from phase acceptance.
