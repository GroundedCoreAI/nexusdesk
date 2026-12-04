# Phase 0 — Identity and enforcement prerequisites

> Status: Reviewed planning baseline; implementation and tests not started. Residual gates are recorded in 09-requirements-review.md.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by 馥影.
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

Observed latest migration is `0081_knowledge_center`. Proposed Phase 0 revision `0082_authorization_bindings` follows it; Phase 1 `0083_authorization_grants` follows Phase 0. Recheck the migration graph and reallocate numbers before coding.

Add nullable historical owner/assistant binding fields to `runtime_conversations` and a complete durable principal/scope reference to `runtime_runs`. New protected runs require all fields. Preserve old rows; unidentified ownership remains unowned. Write evidence-backed backfill records separately and never assign ownership to the first reader.

### Historical ownership evidence precedence

Use, in order: (1) an authenticated server-side conversation-owner record; (2) an existing durable run binding linked to the conversation; (3) an immutable server audit/event record with principal and scope. If sources conflict, do not choose one: mark the row unresolved and retain the conflict evidence reference. Client payloads, model output, first-reader identity and inferred tenant membership are never acceptable evidence. A protected read of an unresolved row denies with `OWNER_UNRESOLVED` and cannot claim it.

## Core flow

Authenticated request → ownership validation → durable run binding → worker restore → existing policy → applicable resource decision → handler scope → ledger write → query result. The decision record must contain principal, tenant/business/workspace, resource, action, decision, reason code, matched grant IDs (empty in Phase 0), policy version and correlation ID; it must exclude credentials, prompts and protected payloads.

## Mode and readiness

Settings validation is the sole rejection point for unknown mode values. A readiness gate in the same server-owned settings path rejects `enforce` with `ENFORCE_NOT_READY` unless the Phase 0 acceptance marker, Phase 1 migration, reviewed seed artifact and Phase 1 readiness marker all exist. `off` disables only new L2 grant enforcement; identity, existing policy, scope and ledger remain active. Any required ledger write failure returns `LEDGER_WRITE_FAILED` and blocks protected execution.

## Test outline

UT covers binding validation, reason codes, mode matrix and decision-record shape. PostgreSQL IT covers ownership, worker restore, cross-scope denial and ledger failure. CM covers migration rollback and the inventory artifact/contract test. See [test plan](04-test-plan.md).

## Rollout and rollback

Apply additive migrations with mode off. A flag-only rollback sets mode to off and retains all binding, grant and audit rows. A destructive downgrade is permitted only before any production grant/binding is written, or after an approved export with row-count and audit-retention evidence; it is not an ordinary rollback. Rollback never removes Phase 0 identity/policy/ledger protections.
