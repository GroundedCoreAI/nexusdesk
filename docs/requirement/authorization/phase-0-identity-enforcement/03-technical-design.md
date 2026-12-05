# Phase 0 — Identity and enforcement prerequisites

> Status: Phase 0 implementation and local acceptance recorded in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## Change overview

Paths are relative to repository root; new authorization modules and revisions are proposals until migration/code inspection resolves them.

| File | Change | Trace |
|---|---|---|
| `backend/src/agent_platform/core_platform/agent_runtime/repository.py` | Add ownership columns and immutable per-run principal/scope payload; apply evidence-backed historical backfill only. | FR-1 |
| `backend/src/agent_platform/core_platform/agent_runtime/worker.py` | Restore and validate the complete binding on every attempt; never fall back to tenant-only access. | FR-2 |
| `backend/src/agent_platform/applications/platform_runtime/runtime_composition.py` | Connect each inventory row to the existing policy/harness/ledger or mark it disabled/gated. | FR-3 |
| `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py` | Maintain the reviewed mapping manifest and preserve Profile/ExecutionPolicy/handler predicates. | FR-4 |
| `backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py` | Validate the mode and perform the single readiness gate; clients cannot set mode. | FR-5 |
| `backend/src/agent_platform/core_platform/authorization/bindings.py` (new, proposed) | Binding validation and reason codes. | FR-1, FR-2 |
| `backend/src/agent_platform/core_platform/authorization/ledger.py` (new, proposed) | Secret-free decision-record adapter and fail-closed ledger write. | FR-3, FR-5 |

## Data model and migrations

Integration synchronization (2026-12-05): `0082_knowledge_draft_index` is now the existing head. Phase 0 uses `0083_authorization_bindings` after it. Phase 1 tentatively uses `0084_authorization_grants`; recheck the graph before Phase 1 implementation.

Add nullable historical owner/assistant binding fields to `runtime_conversations` and a complete durable principal/scope reference to `runtime_runs`. New protected runs require all fields. Preserve old rows; unidentified ownership remains unowned. Write evidence-backed backfill records separately and never assign ownership to the first reader.

### Historical ownership evidence precedence

Use, in order: (1) an authenticated server-side conversation-owner record; (2) an existing durable run binding linked to the conversation; (3) an immutable server audit/event record with principal and scope. If sources conflict, do not choose one: mark the row unresolved and retain the conflict evidence reference. Client payloads, model output, first-reader identity and inferred tenant membership are never acceptable evidence. A protected read of an unresolved row denies with `OWNER_UNRESOLVED` and cannot claim it.

## Core flow

Authenticated request → ownership validation → durable run binding → worker restore → existing policy → applicable resource decision → committed decision → scoped handler → query result. The decision record must contain principal, tenant/business/workspace, resource, action, decision, reason code, matched grant IDs (empty in Phase 0), policy version and correlation ID; it must exclude credentials, prompts and protected payloads.

## Mode and readiness

Settings validation is the sole rejection point for unknown mode values. The same server-owned settings path rejects `enforce` unconditionally with `ENFORCE_NOT_READY` in Phase 0. Phase 1 owns the future acceptance/migration/seed readiness implementation; Phase 0 must not fake readiness with a boolean. `off` disables only new L2 grant enforcement; identity, existing policy, scope and ledger remain active. Any required ledger write failure returns `LEDGER_WRITE_FAILED` and blocks protected execution.

## Test outline

UT covers binding validation, reason codes, mode matrix and decision-record shape. PostgreSQL IT covers ownership, worker restore, cross-scope denial and ledger failure. CM covers migration rollback and the inventory artifact/contract test. See [test plan](04-test-plan.md).

## Rollout and rollback

Apply additive migrations with mode off. A flag-only rollback sets mode to off and retains all binding, grant and audit rows. A destructive downgrade is permitted only before any production grant/binding is written, or after an approved export with row-count and audit-retention evidence; it is not an ordinary rollback. Rollback never removes Phase 0 identity/policy/ledger protections.

## Coordination round 1 clarifications

The actual checkout reviewed for this implementation is `c225fc2`. Source header `e2683e7` identifies the original planning basis only. Retain the public RunRequest schema; trusted bindings travel via server-only arguments/contracts. An existing invocation name and a business-readable authorization ID are distinct: ToolDefinition permits underscore names, while built-in contributions may have no database Registry UUID. Do not add a mandatory Registry UUID for built-ins.

Historical backfill is conservative: only an already verifiable server-owned source may populate bindings. Unsupported/conflicting historical evidence stays unresolved; a general event-mining backfill utility may be deferred without granting access. Control-plane audit writes are permitted; business write/approval Tool handlers remain denied.

Expiry tests use controlled fixtures. Use the existing authenticated-session validity plus durable binding validation; if an additional run expiry field is implemented, expired contexts must deny and cannot be silently renewed from client data. No fixed production duration is an acceptance condition.

## Implementation decisions (2026-12-05)

Only the reviewed, conversation-scoped `customer-service/ticket_lookup` handler is
eligible. The existing Agent Tool allowlist, IAM permission and ExecutionPolicy
still apply. No live HTTP mapping has reviewed resource ownership and handler
scope evidence, so all Phase 0 HTTP dispatch is disabled, including workbench,
connection, Skill and base-runtime execution. Registry editing and schema
simulation continue. This does not extend document-content authorization.

Conversation owner fields are set on authenticated creation, or by migration
from a unique same-scope playground creation audit actor tied to an enterprise
user. Conflicting evidence remains in the source audit. Ordinary unbound
support and channel conversations keep their shared management semantics.
Protected Runtime submission and playground reads apply the ownership gate. Unresolved history
remains unowned. Bound execution attempts carry a server-generated identity,
role, full scope, assistant snapshot and conversation reference. Each retry
preserves the identity and snapshot and receives its own run identifier.
Unbound service callers may continue existing non-Tool execution.
The authorization ledger commits the dispatch decision before a query handler
runs. A scoped lookup that cannot resolve its resource appends a denial with the
same correlation ID, without exposing whether the ticket exists elsewhere.
An invalid worker binding can update the run terminal state and event only.
It does not invoke business completion hooks. A mode change leaves the Runtime
fingerprint and queued bindings intact.
