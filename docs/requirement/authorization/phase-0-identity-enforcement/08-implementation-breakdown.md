# Phase 0 — Identity and enforcement prerequisites

> Status: Implemented and locally verified. See [06](06-test-report.md) and [07](07-acceptance-report.md).
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 0 requirements review.
> Phase: 0; source checkout: e2683e7.

## 1. Dependency-ordered tasks

Planning tasks D1–D3 established the phase scope, migration position and executable coverage. The table traces implementation and verification tasks.

| Task | Deliverable | Files | Integration points | Depends on | Trace |
|---|---|---|---|---|---|
| T1 | Trusted binding, evidence-backed ownership backfill and reason codes | `backend/src/agent_platform/core_platform/authorization/bindings.py`; `agent_runtime/repository.py` | conversation/run repositories | D1–D3 | FR-1, AC-1 |
| T2 | Durable worker restore and no tenant-only fallback | `backend/src/agent_platform/core_platform/authorization/bindings.py`; `agent_runtime/admission.py`; `agent_runtime/worker.py` | queue/retry handlers | T1 | FR-2, AC-2 |
| T3 | Inventory-driven enforcement adapter and contract test | `backend/src/agent_platform/core_platform/tool_gateway/service.py`; `runtime_composition.py`; `backend/tests/test_authorization_phase_0.py` | Tool adapters/gateway | T2 | FR-3, AC-3 |
| T4 | Reviewed mapping and query-only boundary | `backend/src/agent_platform/core_platform/authorization/resources.py`; `platform_tools.py` | Profile/ExecutionPolicy/handler predicates | T3 | FR-4, AC-4 |
| T5 | Server mode/readiness and fail-closed ledger adapter | `platform_settings/settings.py`; `authorization/ledger.py` | existing settings/ledger | T4 | FR-5, AC-5 |
| T6 | Implement and run P0 UT/IT/CM; write actual report | `backend/tests/test_authorization_phase_0.py`, `06-test-report.md` | all above | T1–T5 | 04 all cases |
| T7 | Evaluate A/C and record one acceptance decision | `07-acceptance-report.md` | evidence from T6 | T6 | 05 all gates |

## 2. Entry-point inventory artifact

This inventory records the production entry points and verified dispositions. The contract test detects new production gateway constructors, and the referenced behavioral tests exercise each recorded disposition.

| Entry point | Caller authentication | Policy hook | Ledger event | Disposition | Implementation and test evidence |
|---|---|---|---|---|---|
| Normal Tool invocation | Durable initiating user and full scope | `PlatformTools._execute` → `ExecutionPolicy.evaluate_tool` → `ToolExecutionHarness.execute` | `DecisionLedger.record` commits before handler entry | Gated for `ticket_lookup` | `test_query_policy_and_prehandler_ledger`, `test_persisted_ticket_scope` |
| HTTP Tool adapter | Bound workspace global runs only | PA-5 admits current published GET versions through runtime policy, live ownership and lease checks, schema validation and network pinning. Other HTTP handlers remain unavailable. | Decision and operation logs | Workspace reads only | `test_workspace_get_and_cli_bridge`, `test_query_policy_and_prehandler_ledger`, `test_direct_gateway_disabled` |
| Base runtime adapter | Base run, no reviewed HTTP mapping | `runtime_services` binds no Tool schemas; `RuntimeFactory.for_run` uses base runtime with disabled gateway | No protected dispatch | Disabled | `test_end_to_end_demo_blocks_http_and_persists_events`, `test_http_authenticated_binding_and_spoof_rejection` |
| Connection live test | Existing service-app management permission | `ApplicationConnectionService.test` refuses HTTP before decrypting credentials | No protected dispatch | Disabled | `test_connection_http_is_disabled_before_credentials` |
| Workbench live test | Admin | `tool_gateway.routes.test` returns `ENTRYPOINT_UNGATED` | No protected dispatch | Disabled | `test_permissions_validation_simulation_and_live_test`, `test_post_release_inherited_secret_and_confirmed_live_test` |
| Skill live Tool test | Existing Skill test route permission | `SkillTestExecutor._query` blocks regardless of legacy flag | No protected dispatch | Disabled | `test_skill_live_query_disabled_even_with_legacy_flag` |
| Direct gateway | No server-bound dispatch authority | `ToolGateway.execute` returns `ENTRYPOINT_UNGATED` | No protected dispatch | Disabled | `test_direct_gateway_disabled` |
| Schema/simulation check | Admin | `tool_gateway.routes.test` validates without network or handler | Existing management semantics | Non-executing | `test_permissions_validation_simulation_and_live_test` |

Implementation reviewer: Codex development review (tool dispatch, runtime composition, and public entry functions).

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

## 4. Implementation evidence handoff

The tests listed in the inventory establish each implementation disposition.
See [P0-IT-03 and P0-CM-03](06-test-report.md#4-integration-case-evidence)
and [A3](07-acceptance-report.md#2-functional-acceptance). Live test and
unreviewed Tool restrictions are intentional compatibility changes.
