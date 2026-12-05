# Phase 0 — Identity and enforcement prerequisites

> Status: Phase 0 implementation and local acceptance recorded in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## User stories

- US-1: As the authorization boundary, I need server-derived identity and ownership bindings so that spoofed or cross-user access cannot reach protected data (G1).
- US-2: As a worker, I need a durable principal/scope binding so that retries and restarts cannot silently widen access (G2).
- US-3: As a maintainer, I need every reachable Tool path enumerated and classified so that no path bypasses policy or the ledger (G3).
- US-4: As a maintainer, I need permission/resource mappings and decision records to be explicit so that query access remains explainable without secrets (G4).
- US-5: As an operator, I need a guarded server-owned mode switch so that rollout cannot enable enforcement before its prerequisites are ready (G5).

## Glossary

- **L0–L3**: architecture enforcement layers: L0 authenticated identity/IAM/RBAC; L1 existing capability/action policy; L2 resource grant; L3 handler-enforced business/workspace data scope. The ledger is a cross-cutting control, not L3.
- **ExecutionPolicy**: the existing server-side policy predicate evaluated before a Tool handler.
- **Profile**: the existing role/profile allowlist; it is necessary but never sufficient for a grant decision.
- **INVOKE**: the internal action for executing an approved read query; it does not authorize operational execution.
- **Decision record**: a ledger entry containing principal, tenant/business/workspace scope, resource, action, decision, reason code, matched grant IDs, policy version and correlation ID; it contains no credentials, model prompt or protected payload.

## Functional requirements

### FR-1 — Trusted identity binding

| Item | Contract |
|---|---|
| Trigger | Conversation open, run creation/resume, or worker request carrying a client principal/scope claim. |
| Input | Server-authenticated principal; server-resolved tenant/business/workspace and assistant version; client claims are untrusted; conversation/run IDs are durable records. |
| Output | Persist a complete binding before protected access. Accept a matching owner; reject spoofed principal/scope (`IDENTITY_MISMATCH`), another owner (`CONVERSATION_OWNER_MISMATCH`) and unowned historical claim (`OWNER_UNRESOLVED`). |
| Failure | Deny before protected data or handler execution; append a secret-free decision record with the applicable reason code and correlation ID. |
| Trace | US-1, G1 |

### FR-2 — Durable worker scope

| Item | Contract |
|---|---|
| Trigger | Queue, retry, resume or worker restart for a bound run. |
| Input | Immutable run binding containing principal, tenant/business/workspace, assistant version, conversation ID and run ID. |
| Output | Restore the exact binding on every attempt; missing or conflicting fields return `RUN_SCOPE_MISSING` or `RUN_SCOPE_CONFLICT` and invoke no handler. |
| Failure | No tenant-only fallback and no business side effect; record the denial without credentials or protected payload. |
| Trace | US-2, G2 |

### FR-3 — Uniform Tool enforcement

| Item | Contract |
|---|---|
| Trigger | A call from any entry in the Phase 0 inventory: normal, HTTP, base runtime, connection/live/Skill test or direct gateway. |
| Input | Inventory row, resolved resource/action, trusted run binding, existing policy result and handler decision context. |
| Output | Protected calls use the policy hook and ledger. Denials return `POLICY_DENY`, `ENTRYPOINT_UNGATED` or `LEDGER_WRITE_FAILED`; direct gateway is disabled or explicitly gated and cannot call a protected handler. |
| Failure | No denied handler runs. A reachable path without policy and ledger evidence fails the inventory contract test. |
| Trace | US-3, G3 |

### FR-4 — Permission and resource inventory

| Item | Contract |
|---|---|
| Trigger | Resource registration, permission evaluation or protected query dispatch. |
| Input | Reviewed resource mapping, Profile/ExecutionPolicy result, trusted scope and handler predicate; no grant is inferred from Profile membership. |
| Output | A viewer may qualify for an approved read Profile only when all applicable checks pass; proposal/write/approval resources return `RESOURCE_NOT_QUERY_ONLY` and are never admitted. |
| Failure | Preserve existing policy and handler predicates; deny and record `MISSING_PERMISSION`, `RESOURCE_NOT_QUERY_ONLY` or `RESOURCE_UNAVAILABLE`. |
| Trace | US-4, G4 |

### FR-5 — Safe mode control

| Item | Contract |
|---|---|
| Trigger | Server startup and operator configuration reload. |
| Input | Server-owned mode value; client/model input cannot set it. |
| Output | `off` is the default; only `off`, `shadow` and `enforce` are valid. Invalid values fail startup at settings validation. Phase 0 always rejects `enforce` with `ENFORCE_NOT_READY`; no client or configuration boolean can simulate Phase 1 readiness. Phase 1 will implement migration, reviewed seed and acceptance readiness checks. `shadow` records comparison only and does not widen access. |
| Failure | Mode changes never disable L0/L1 or ledger protections. A ledger failure on a protected decision returns `LEDGER_WRITE_FAILED` and fails closed. |
| Trace | US-5, G5 |

## Mode/readiness decision table

| Mode / state | L0 identity failure | L1 policy failure | L2 grant | L3 scope failure | Ledger failure | Result |
|---|---|---|---|---|---|---|
| `off` | deny | deny | not installed in Phase 0 | deny | deny | Existing protections and query-only boundary remain |
| `shadow` | deny | deny | no evaluator yet; record unavailable, never fabricate comparison | deny | deny | Same protected execution result as off |
| `enforce` in Phase 0 | not reached | not reached | unavailable | not reached | not reached | Server settings/readiness validation rejects ENFORCE_NOT_READY |
| `enforce` ready in Phase 1 | deny | deny | allow only with applicable grant | deny | deny | Future Phase 1 contract; not a Phase 0 execution case |

Phase 0 tests must prove enforce cannot be enabled. A successful ready-enforce test belongs to Phase 1 and is explicitly not applicable here. Phase 1 owns readiness persistence and transition; no Phase 0 implementation may add a ready=True shortcut.

## Protected execution and compatibility boundary

All production Tool dispatch paths are subject to identity, existing policy, query-only and ledger checks regardless of mode. Existing channel/service callers lacking a trusted initiating user may continue non-Tool work only if existing service authorization permits it; they cannot acquire a synthetic runtime-user identity to execute Tools. Do not infer identity from model/client parameters or auto-claim old conversations. Trusted internal services must supply a server-resolved binding or protected dispatch denies. Pure schema/simulation checks with no network, data retrieval or handler execution remain available and are explicitly classified as non-executing inventory rows. Disabling an unsafe legacy/live path is an accepted Phase 0 outcome; record its user-visible reason and follow-up scope.

## Configuration

Server mode defaults to `off`. Run expiry is a configurable server setting; tests use a controlled fixture value and do not assert an unapproved production duration. Clients cannot override it.

## Nonfunctional requirements

Tenant/business/workspace isolation, parameterized SQL, immutable run bindings and secret-free decision records are mandatory. “No new infrastructure” has the scope clarification in G1’s plan: existing PostgreSQL additive tables are allowed. Existing Tool invocation schemas remain compatible.

## Acceptance criteria

| ID | Scenario | Expected | Trace |
|---|---|---|---|
| AC-1 | Submit spoofed principal/scope, reuse another user’s conversation, and claim an unowned historical conversation; then submit a matching request. | Each invalid case denies with its named reason and no handler/data; the matching request succeeds. | FR-1 |
| AC-2 | Queue a bound run, restart/retry it, then remove one required binding field and attempt a tenant-only fallback. | Exact binding is restored; missing/conflicting binding denies and produces no side effect. | FR-2 |
| AC-3 | Invoke every row in the inventory once through allow and deny fixtures, including direct gateway. | All reachable protected paths have policy/ledger evidence; denied paths execute zero handlers; direct gateway is disabled or gated. | FR-3 |
| AC-4 | Compare viewer/operator/admin with query, proposal and write manifests. | Only an approved query with existing permissions reaches the handler; proposal/write/approval is denied with a named reason. | FR-4 |
| AC-5 | Start with each mode, invalid value, enforce rejection and injected ledger failure in off/shadow. | Results match every applicable row in the mode table; invalid/not-ready values fail at the single settings/readiness point; ledger failure fails closed. | FR-5 |
| AC-6 | Use identical requests from tenant/workspace A and B with ownership and scope fixtures crossed. | Cross-tenant/business/workspace access denies before handler execution; decision record contains the attempted scope and no secret. | FR-1, FR-3 |
