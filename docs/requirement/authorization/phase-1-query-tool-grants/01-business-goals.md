# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## Problems to solve

Existing role/action permissions do not express reviewed exact query-resource grants. Phase 1 must add grants without weakening Phase 0 identity, scope, policy or ledger protections.

## Business goals

| Goal | Outcome |
|---|---|
| G1 | Resolve exact business-readable resource keys to one active Tool using the reviewed mapping/allowlist; malformed, ambiguous, unavailable and version-mismatched keys fail closed. |
| G2 | Persist tenant-scoped ROLE and exceptional USER ALLOW/DENY grants with lifecycle, expiry, audit and idempotent admin provisioning. |
| G3 | Require IAM permission, ExecutionPolicy, applicable grant, Profile allowlist and trusted handler scope in that order; `INVOKE` means only an approved read query. |
| G4 | Keep immutable per-run identity/scope/assistant/conversation fields while revalidating live role, grant, configuration and resource state against a tenant authorization revision before every protected call. |
| G5 | Use a named shadow scenario set and mismatch taxonomy to compare outcomes; support flag-only rollback and guarded migration downgrade without restoring a bypass. |

## Success indicators

Each AC has an executable evidence path, the reviewed allowlist and negative Tool fixture are reproducible, and no unresolved P0/P1 remains. Performance, capacity, CI provenance and production traffic volume are not acceptance gates.

## Scope

Only the reviewed read-query allowlist is eligible. Knowledge search invocation is conditional on existing access controls; document content permissions and Document ACL are excluded. No business writes, operational execution, shell, approval, arbitrary SQL or organization grants. “No new infrastructure” means no new service/deployment; additive PostgreSQL tables, grant administration and audit persistence are in scope as control-plane operations, not user-granted business writes.

## Risks and constraints

Phase 0 acceptance is required. Listing a candidate Tool does not authorize seeding it. A high-risk production enablement requires separate approval bound to SHA, tenant scope, evidence and revocation conditions.
