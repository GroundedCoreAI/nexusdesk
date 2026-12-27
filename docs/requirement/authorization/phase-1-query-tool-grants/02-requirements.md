# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## User stories

- US-1: As a resource maintainer, I need exact keys and explicit Tool mappings so that a grant cannot resolve ambiguously (G1).
- US-2: As an administrator, I need authenticated, idempotent grant provisioning and lifecycle audit so that changes are attributable and repeatable (G2).
- US-3: As an authorization evaluator, I need all cumulative checks to pass so that a grant cannot bypass IAM, policy, Profile or handler scope (G3).
- US-4: As a run owner, I need immutable run context plus live revision checks so that revocation and disablement take effect without changing another run’s identity (G4).
- US-5: As an operator, I need explainable shadow mismatches and reversible cutover so that a new allow or ledger failure cannot create an unsafe path (G5).

## Glossary and state boundary

- **L0–L3**: identity/scope, existing policy, resource/grant decision and handler data scope. The decision ledger is cross-cutting.
- **ExecutionPolicy/Profile**: existing server-side policy and Profile allowlist; neither alone is a grant.
- **INVOKE**: the action for an approved read query, not operational execution.
- **Immutable run fields**: principal ID, tenant/business/workspace IDs, assistant version, conversation ID and run ID captured at binding/first message; they are never replaced by another run.
- **Live fields**: role membership, active grant rows, resource registration/disabled state, configuration/policy version and tenant authorization revision. These are read from the authoritative database during each protected decision.
- **Authorization baseline**: first-message snapshot of the immutable fields and observed policy/grant revision. It is distinct from Phase 0 conversation ownership binding, which may be established when the conversation/run is created.

## Functional requirements

### FR-1 — Readable resource mapping

| Item | Contract |
|---|---|
| Trigger | Register or resolve a resource key for a protected Tool call. |
| Input | Canonical key, explicit Registry/built-in mapping, active Tool identity and version; model/client text is untrusted. |
| Output | Exactly one active reviewed Tool resolves. Malformed (`RESOURCE_KEY_INVALID`), duplicate (`RESOURCE_KEY_AMBIGUOUS`), unavailable (`RESOURCE_UNAVAILABLE`) or version-mismatched (`RESOURCE_VERSION_MISMATCH`) keys fail closed. |
| Failure | No grant decision or handler call occurs; write a secret-free decision record. |
| Trace | US-1, G1 |

### FR-2 — Grant persistence and provisioning

| Item | Contract |
|---|---|
| Trigger | Admin seed/create/revoke/expire operation. |
| Input | Authenticated administrative actor, tenant, subject type ROLE or USER, subject ID, exact resource key/version, action, effect, effective/expiry times and reason. |
| Output | Unauthenticated/non-admin callers return `ADMIN_REQUIRED` and create no rows. Active duplicates are idempotent within `(tenant, subject, resource, action, effect)`; USER/ROLE constraints are enforced; ROLE/USER DENY precedence is deterministic; expired ACTIVE rows become EXPIRED before replacement. |
| Failure | Every accepted or rejected management action writes an `audit_records` row with actor, tenant, subject, resource, action, effect, reason, outcome and timestamp; no secrets or payloads. |
| Trace | US-2, G2 |

### FR-3 — Cumulative query authorization

| Item | Contract |
|---|---|
| Trigger | Protected query Tool dispatch after identity binding. |
| Input | In order: IAM permission, ExecutionPolicy result, tenant/resource grant set, Profile allowlist and trusted handler scope. |
| Output | The five checks all pass before a read query handler runs. Any failure returns `IAM_DENY`, `POLICY_DENY`, `GRANT_DENY`, `PROFILE_DENY` or `HANDLER_SCOPE_DENY`; proposal/write/approval fixtures return `RESOURCE_NOT_QUERY_ONLY`. |
| Failure | Zero handler calls and one complete decision record; grant presence never widens a missing earlier check. |
| Trace | US-3, G3 |

### FR-4 — Snapshot freshness and audit

| Item | Contract |
|---|---|
| Trigger | UI open, first message, each protected call, role/grant/config/resource mutation or concurrent run resume. |
| Input | Immutable run fields from the baseline plus live fields and current tenant revision in the same decision transaction. |
| Output | UI open creates no authorization baseline; first message creates one. A revision mismatch forces live revalidation. Role change, grant revoke, config change, resource disablement or expired context denies as applicable; one run cannot use another run’s binding. |
| Failure | No stale allow; decision record identifies old/current revision and reason without protected payload. |
| Trace | US-4, G4 |

### FR-5 — Shadow and rollback

| Item | Contract |
|---|---|
| Trigger | `off`, `shadow` or `enforce` evaluation and an operator rollback. |
| Input | Named scenario set: positive query, missing grant, explicit deny, cross-user, cross-tenant/business/workspace, disabled Tool, expired context, unsafe new allow, explainable extra deny, policy/ledger failure and proposal/write fixture. |
| Output | Shadow preserves the existing outcome and classifies mismatch as `UNEXPLAINED_NEW_ALLOW`, `PRINCIPAL_SCOPE_MIXUP`, `BYPASS`, `EXPLAINABLE_EXTRA_DENY` or `MATCH`. Enforce blocks the first three and ledger failure; explainable extra deny remains a deny. Flag-only rollback sets mode off and retains grants/audits. |
| Failure | No rollback removes Phase 0 identity/policy/ledger protections; destructive downgrade is guarded by the pre-grant/approved-export rule. |
| Trace | US-5, G5 |

## Configuration

L2 authorization is always enforced; there is no server mode to set. Context expiry is a server-configured value; tests use a controlled fixture duration and do not assert an unapproved production default. No client TTL override.

## Nonfunctional requirements

Tenant/business/workspace isolation, parameterized SQL, deterministic deny precedence, atomic tenant revision updates and secret-free audit are mandatory. Existing Tool invocation schemas remain compatible.

## Acceptance criteria

| ID | Scenario | Expected | Trace |
|---|---|---|---|
| AC-1 | Resolve each allowlist row and try malformed, encoded, ambiguous, unavailable and version-mismatched keys. | Exactly one active reviewed Tool resolves; every invalid case fails with its named reason and zero handler calls. | FR-1 |
| AC-2 | Run seed as non-admin/admin twice; expire, revoke, add ROLE ALLOW + USER DENY and replacement rows. | Non-admin creates no rows; seed is idempotent; deny wins; ACTIVE→EXPIRED occurs before replacement; audit fields are complete. | FR-2 |
| AC-3 | Exercise missing IAM, policy, grant, Profile, handler scope, successful query and synthetic proposal/write/approval Tool in off/shadow/enforce. | Only the five-check positive query reaches handler; every other case has zero handler calls and a reason record. | FR-3 |
| AC-4 | Open UI, send first message, mutate role/grant/config/resource, expire context and resume two concurrent runs. | No UI baseline; first message creates one; live revision detects each mutation; immutable fields remain run-specific and stale/disabled state denies. | FR-4 |
| AC-5 | Execute the named shadow scenarios, inject unsafe allow/extra deny/principal mix-up/bypass/ledger failure, then flag rollback. | Mismatch taxonomy and enforce outcomes match FR-5; rollback is flag-only and retains grants/audits. | FR-5 |
| AC-6 | Grant identical resource only in tenant/business/workspace A and call it from B with the same key. | B denies before handler; decision record contains B scope and no secret/payload. | FR-2, FR-3, FR-4 |
