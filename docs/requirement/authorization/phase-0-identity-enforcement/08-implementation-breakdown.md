# Phase 0 — Identity and enforcement prerequisites

> Status: Reviewed planning baseline; implementation and tests not started. Residual gates are recorded in 09-requirements-review.md.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by 馥影.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## 1. Dependency-ordered tasks

Planning tasks D1–D3 are complete for this revision: scope, source/migration reconciliation and executable coverage were revised. Coding follows T1–T5; reports follow execution.

| Task | Deliverable | Files | Integration points | Depends on | Trace |
|---|---|---|---|---|---|
| T1 | Trusted binding, evidence-backed ownership backfill and reason codes | `backend/src/agent_platform/core_platform/authorization/bindings.py`; `agent_runtime/repository.py` | conversation/run repositories | D1–D3 | FR-1, AC-1 |
| T2 | Durable worker restore and no tenant-only fallback | `backend/src/agent_platform/core_platform/authorization/worker_scope.py`; `agent_runtime/worker.py` | queue/retry handlers | T1 | FR-2, AC-2 |
| T3 | Inventory-driven enforcement adapter and contract test | `backend/src/agent_platform/core_platform/authorization/entrypoints.py`; `runtime_composition.py`; proposed test module | Tool adapters/gateway | T2 | FR-3, AC-3 |
| T4 | Reviewed mapping and query-only boundary | `backend/src/agent_platform/core_platform/authorization/resources.py`; `platform_tools.py` | Profile/ExecutionPolicy/handler predicates | T3 | FR-4, AC-4 |
| T5 | Server mode/readiness and fail-closed ledger adapter | `platform_settings/settings.py`; `authorization/ledger.py` | existing settings/ledger | T4 | FR-5, AC-5 |
| T6 | Implement and run P0 UT/IT/CM; write actual report | `backend/tests/test_authorization_phase_0.py` (proposed), `06-test-report.md` | all above | T1–T5 | 04 all cases |
| T7 | Evaluate A/C and record one acceptance decision | `07-acceptance-report.md` | evidence from T6 | T6 | 05 all gates |

## 2. Entry-point inventory artifact

This table is the required Phase 0 inventory artifact. It must be completed with exact module/function evidence before implementation freeze. The contract test enumerates this table and fails if any reachable path lacks policy and ledger evidence.

| Entry point | Caller authentication | Policy hook | Ledger event | Disposition | Evidence reference | Reviewer |
|---|---|---|---|---|---|---|
| Normal Tool invocation | server-authenticated run | existing Tool gateway policy | allow/deny decision | routed / gated / disabled | record exact module:function | assign |
| HTTP Tool adapter | server-authenticated request + run binding | HTTP adapter policy hook | allow/deny decision | routed / gated / disabled | record exact module:function | assign |
| Base runtime adapter | server-authenticated run | runtime composition policy | allow/deny decision | routed / gated / disabled | record exact module:function | assign |
| Connection/live adapter | server-authenticated run | connection/live policy | allow/deny decision | routed / gated / disabled | record exact module:function | assign |
| Skill test adapter | test-only trusted fixture | test harness policy | test decision | disabled outside tests or explicitly gated | record exact module:function | assign |
| Direct gateway | server-authenticated run only | gateway policy; no bypass | allow/deny decision | disabled until gated; never implicit | record exact module:function | assign |

“Disabled” means unreachable from production dispatch and covered by a negative test. “Gated” means it has an explicit server-side identity/policy check and emits the same decision record before handler execution. A row cannot be marked routed without both evidence references.

## 3. Reality differences and dispositions

### R1 — Historical ownership

Use the precedence in 03. Conflicts and missing evidence remain unowned; first-reader identity is never accepted.

### R2 — Existing snapshots

`agent_runtime/schemas.py` already defines execution snapshot payloads. Reuse compatible contracts after inspection; do not claim authorization snapshots already exist or create duplicate stores blindly.

### R3 — Candidate data is not an existing Tool

`ticket_lookup` is conversation-scoped; `sample_operations_status` is a sample capability, not platform-wide monitoring. Never seed or route speculative adapters.

### R4 — Deferred scope

Document ACL/content authorization and operational execution are excluded. INVOKE is only the internal action for an approved read query. Grant administration and audit persistence do not expand user business permissions.
