# Phase 0 — Functional test report

> Status: Executed. See the results and regression evidence below.
> Date: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md), [technical design](03-technical-design.md), and [test plan](04-test-plan.md)
> Executor: Codex
> Original regression candidate: `c225fc2dde8d5c0fa3fbf299b2e060e0efe30afb` plus the working-tree backend changes. Backend candidate digest: `4a5d385e38016578ed84a75d7a9a74a5d8f5c09b2b6a39993943033a79d5c710`.

> Review-corrected candidate: base HEAD `ecfb007` plus the staged backend binary diff SHA-256 `2237659128930c94217fd113cc8c3c0eb83753b3d5ef95c7ba5e69b7220b89c0`. See Appendix B for the scoped rerun.

## 1. Scope and environment

The run covered authenticated ownership and rejection, durable queue attempts, approved Tool dispatch, role and policy checks, mode validation, pre-dispatch audit, scope isolation, and the Alembic upgrade and guarded rollback. Tests ran on macOS with Python 3.12.13, local ASGI clients, synthetic users and business records, and PostgreSQL 17 from the `pgvector/pgvector:pg17` image in an isolated Docker instance. Migration cases created and disposed of individual test databases. No production or historical customer data was used.

`phase0` below refers to `backend/tests/test_authorization_phase_0.py`. The regression run also covers existing API, runtime, Tool and Skill contracts. Performance, CI provenance, live production enablement and Phase 1 readiness are outside this phase.

## 2. Execution summary

| Check | Result | Evidence |
|---|---|---|
| Original authorization and selected regression | 418 passed, 1 skipped | Appendix A, before review corrections |
| Integration-based PR candidate | 420 passed, 1 skipped | Appendix C |
| Review correction regression | 135 passed, 2 warnings | Appendix B, authorization and three formatted files |
| Final full regression | 420 passed, 1 skipped, 108 warnings | Fresh PostgreSQL database at `0083_authorization_bindings`, 2026-12-05 recheck |
| Ruff lint | Pass | `ruff check src tests migrations/versions/0083_authorization_bindings.py` |
| Formatting | 32 of 37 changed Python files pass, including the three corrected regression files. Five existing test files still need formatting at both base HEAD and this candidate; this is not an all-changed-files pass. Whole-source check: 52 files, compared with 54 at base HEAD. | Ruff 0.16.8; see Appendix B |
| Architecture and patch integrity | Pass | `scripts/check_architecture.py`, `git diff --check` |
| Migration graph | One head, `0083_authorization_bindings` (current recheck; 0082 in the original run) | `alembic heads` and PostgreSQL migration cases |

## 3. Unit case evidence

| ID | Location | Environment | Observed result |
|---|---|---|---|
| P0-UT-01 | `phase0::test_binding_validates_authenticated_identity_and_owner` | Python | Authenticated owner matched. Forged scope, different owner and unresolved owner returned their named denials. |
| P0-UT-02 | `phase0::test_binding_restores_complete_shape_and_denies_incomplete_or_conflicting` | Python | Round trip preserved the binding. Missing or crossed tenant, business, workspace and principal fields failed validation. |
| P0-UT-03 | `phase0::test_direct_gateway_disabled`, `test_query_policy_and_prehandler_ledger`, `test_flag_rollback_and_database_ledger_failure` | Python and PostgreSQL | Direct HTTP dispatch made no transport call. The approved query ran after the ledger commit. Policy and ledger failure did not invoke the handler. |
| P0-UT-04 | `phase0::test_query_policy_and_prehandler_ledger`, `test_query_missing_permission_denies_before_handler` | PostgreSQL-backed fixture | Viewer, operator and admin passed the existing checks for the reviewed query. A test-only viewer fixture without `ticket.read` denied with `MISSING_PERMISSION` in off/shadow, persisted the denial and never invoked the handler. Proposal and write were denied for all three roles. Unmapped HTTP read was denied. |
| P0-UT-05 | `phase0::test_authorization_mode_available`, `test_authorization_mode_rejected`, `test_mode_rollback_does_not_invalidate_queued_run` | Python | Off and shadow loaded. Unknown values failed validation; enforce reported `ENFORCE_NOT_READY`. Both allowed modes produced the same runtime fingerprint. |
| P0-UT-06 | `phase0::test_query_policy_and_prehandler_ledger`, `test_persisted_ticket_scope` | PostgreSQL | Allowed and denied rows contained the expected decision, principal/scope, resource, action, reason, policy version, correlation ID and empty grant-ID list. Ticket IDs and arguments were absent. |

## 4. Integration case evidence

| ID | Location | Environment | Observed result |
|---|---|---|---|
| P0-IT-01 | `phase0::test_http_authenticated_binding_and_spoof_rejection`, `test_postgres_admission_worker_restart_and_retry` | ASGI, real local login and PostgreSQL | A forged body returned `IDENTITY_MISMATCH`. The owner could open the run. The other user could not read, stream, cancel or trace it, read its conversation, request a handoff or resubmit. A historical run request did not claim ownership. Denials persisted with a one-connection pool. |
| P0-IT-02 | `phase0::test_postgres_admission_worker_restart_and_retry` | PostgreSQL and recreated worker | The first claim restored the complete binding. Retry changed the run ID and retained the other fields. Removing workspace stopped the retry at `RUN_SCOPE_MISSING`. No runtime call or business terminal hook ran for the invalid attempt. |
| P0-IT-03 | `phase0::test_persisted_ticket_scope`, `test_direct_gateway_disabled`, `test_connection_http_is_disabled_before_credentials`, `test_skill_live_query_disabled_even_with_legacy_flag`; workspace/live and base tests in the inventory | ASGI, PostgreSQL and local transports | The production runtime factory exposed and ran the scoped built-in query. The disabled HTTP adapters, base runtime, workbench and Skill live query made no upstream call. Workbench simulation still returned the validated fixture. |
| P0-IT-04 | `phase0::test_query_policy_and_prehandler_ledger`; `test_platform_postgres.py::test_ticket_proposal_confirm_is_idempotent` | PostgreSQL | Production role fixtures permitted the reviewed query; a test-only permission removal denied it in off/shadow (`test_query_missing_permission_denies_before_handler`). Query policy and the allowlist still applied. The model could not create a proposal. The separate administrative ticket confirmation remained idempotent. |
| P0-IT-05 | `phase0::test_authorization_mode_rejected`, `test_query_policy_and_prehandler_ledger`, `test_flag_rollback_and_database_ledger_failure` | Settings and disposable PostgreSQL | Off and shadow denied invalid binding, policy and scope. An unavailable PostgreSQL ledger denied dispatch in both modes. Shadow recorded the grant evaluator as unavailable. Enforce failed settings validation. |
| P0-IT-06 | `phase0::test_query_policy_and_prehandler_ledger`, `test_persisted_ticket_scope` | PostgreSQL, real ticket handler | Crossed binding dimensions denied with zero handler calls. The real ticket handler returned no ticket data from another tenant, business, workspace or conversation. Each scoped resource denial was persisted with the caller's scope and correlation ID. |

## 5. Common checks

| ID | Location | Environment | Observed result |
|---|---|---|---|
| P0-CM-01 | `phase0::test_populated_upgrade_and_guarded_downgrade`, `test_backfill_uses_only_unambiguous_playground_creation_audit`, `test_flag_rollback_and_database_ledger_failure` | Disposable PostgreSQL | Populated upgrade and pre-data downgrade preserved legacy rows. Only a unique same-scope server creation audit backfilled ownership. The flag rollback preserved binding and audit rows and retained policy denials. The schema downgrade refused to remove populated authorization data. |
| P0-CM-02 | `phase0::test_query_policy_and_prehandler_ledger`, `test_http_authenticated_binding_and_spoof_rejection` | ASGI and PostgreSQL | RunView omitted the binding. Audit rows used the minimal schema and did not store arguments, credentials or response data. |
| P0-CM-03 | `phase0::test_entrypoint_inventory_tracks_gateway_constructors_and_disabled_transport` and the behavioral cases in P0-IT-03 | Source and runtime | The inventory matches the production gateway constructors. Real dispatch and disabled-entry tests cover the recorded dispositions. See [entry-point inventory](08-implementation-breakdown.md#2-entry-point-inventory-artifact). |

## 6. Regression scope

Runtime queue and retry, SSE, React tool event contracts, local identity, ticket confirmation, Tool egress and transport, managed Tool workspace simulation, durable replay, memory configuration, Skill test execution, application preview and prior execution-preview audits. Transport-specific tests exercise the transport directly with local fixtures. The production API tests assert the explicit Phase 0 dispatch boundary.

One existing regression case was skipped because channel releases cannot declare the built-in `propose_ticket` tool. It is outside the accepted query slice. An intermittent memory-review case failed on an earlier combined run, passed when rerun separately, and passed in the final combined run. The final run emitted 110 warnings, including Alembic configuration deprecations, SQLAlchemy connection cleanup warnings in the memory suite, and a duplicate FastAPI operation ID.

## 7. Defect and correction log

| ID | Severity | Finding | Correction and verification |
|---|---|---|---|
| D-01 | P1 | Early admission selected the assistant before checking its conversation owner. Rejection could also require a second connection while a transaction was still held. | Verify owner first and persist denial after the admission transaction exits. The single-connection fixture exercises both paths. |
| D-02 | P1 | Existing boundary checks omitted alternate trace, routing and handoff paths. | Apply owner checks before bound conversation and run content is returned. API tests verify representative read, mutation and trace denials. |
| D-03 | P1 | A rejected worker binding would run the ordinary terminal business hook. | Persist the terminal runtime error and event without invoking the hook. The retry fixture asserts that the hook and runtime handler are never called. |
| D-04 | P2 | SSE compatibility and Skill handoff simulation regressed during the first implementation pass. | Preserve the unbound SSE seam and restore the handoff contract. The selected regression covers both. |

## 8. Residual items

- Historical rows with missing, conflicting or unsupported evidence remain unowned. A protected request cannot claim them. The reports do not infer any ownership from real customer data.
- Live HTTP Tools and live HTTP tests are disabled, as are unreviewed Runtime knowledge and memory Tools and all proposal/write dispatch. Ordinary non-Tool service flows, Tool registration and schema simulation remain available.
- Phase 1 grant evaluation and production enablement are separate. Shadow reports an unavailable comparison.
- The full CI suite was not run locally. Ruff whole-source formatting debt predates this change.

## Appendix A — Execution snapshot

Re-run from `backend/` with `TEST_DATABASE_URL` pointing to a disposable PostgreSQL 17 database with the pgvector extension available. Migrate the database to head first. Use a role that can create disposable databases for the migration cases.

```sh
uv run --no-sync pytest -q -rs \
  tests/test_authorization_phase_0.py tests/test_access_control.py tests/test_runtime_scope.py \
  tests/test_runtime_baseline.py tests/test_runtime_engine.py tests/test_runtime_postgres.py \
  tests/test_tool_workspace.py tests/test_tool_egress.py tests/test_tool_post.py \
  tests/test_tool_credentials.py tests/test_tool_replay_postgres.py tests/test_platform_postgres.py \
  tests/test_extension_contracts.py tests/test_memory_search_tool.py tests/test_memory_config_postgres.py \
  tests/test_skill_library_api_postgres.py tests/test_service_application_v2_services.py \
  tests/test_service_application_v2_preview_api.py tests/test_agent_execution_phase3_preview.py
```

The backend digest is SHA-256 of the binary Git diff from HEAD for `backend/` followed by the sorted untracked backend paths and their contents, each separated by a NUL byte. Reports and local test credentials are outside this digest.

```text
architecture gate passed
All checks passed!
0082_authorization_bindings (head)
SKIPPED [1] tests/test_memory_config_postgres.py:304: channel runs authorise only application skills; propose_ticket is not declarable on a release yet
418 passed, 1 skipped, 110 warnings in 87.93s (0:01:27)
```

The snapshot above is historical from the original run. After the integration rebase, the current head is `0083_authorization_bindings`, verified on 2026-12-05. The review-corrected candidate digest is SHA-256 of `git diff --cached --binary HEAD -- backend/` at base HEAD `ecfb007`.

## Appendix B — Review corrections (2026-12-05)

The T2/T3 file references in 08 now point to the implemented binding, admission,
worker and gateway paths. Section 10 of 09 records current closure; its historical
signed review is retained, and the checklist and report links are current.

`test_query_missing_permission_denies_before_handler[off/shadow]` removes
`ticket.read` from the viewer catalog only for the test, using pytest monkeypatch
cleanup. All three production roles currently have that permission. The case
asserts `MISSING_PERMISSION`, failed execution, zero handler calls, and a durable
denial with matching principal, resource, mode and call correlation.

The initial assertion assumed a bare error response; it was corrected to account
for the existing execution metadata envelope. An initial local invocation also
used an invalid database URL scheme; the corrected invocation normalizes the
SQLAlchemy driver URL. Neither failed attempt is counted as passing evidence.

Ruff 0.16.8 formatted `test_runtime_baseline.py`, `test_runtime_engine.py`, and
`test_tool_post.py`. The added authorization test is formatted as well. Checking
all 37 changed Python files yields 32 formatted and five requiring formatting:
`test_extension_contracts.py`, `test_memory_config_postgres.py`,
`test_memory_search_tool.py`, `test_platform_postgres.py`, and
`test_tool_workspace.py`. Each of those five also fails the same check on its
base-HEAD contents. They are retained as existing formatting debt, not recorded
as a successful whole-change formatting check.

Final review-correction command (from `backend/`, with the isolated test database):

```sh
uv run --no-sync pytest -q -rs --tb=short \
  tests/test_authorization_phase_0.py tests/test_runtime_baseline.py \
  tests/test_runtime_engine.py tests/test_tool_post.py
```

```text
135 passed, 2 warnings in 19.08s
```

Both warnings are existing Alembic `path_separator` deprecations. Ruff lint,
the architecture gate, the four-file format check and patch whitespace checks
passed. The earlier 418-pass run is historical regression evidence; the review
rerun covers the changed tests rather than claiming that entire selection was
executed again.

## Appendix C — Integration-based PR candidate (2026-12-05)

Base: `ecfb007d301dae398c0c192ca8e430ff1e644d19`. Backend binary diff SHA-256: `2237659128930c94217fd113cc8c3c0eb83753b3d5ef95c7ba5e69b7220b89c0`.

Phase 0 migration `0083_authorization_bindings` follows the integration revision
`0082_knowledge_draft_index`. The single-head graph and clean PostgreSQL upgrade
passed. The Appendix A selection ran again on this candidate, including both
permission denial cases.

```text
0083_authorization_bindings (head)
420 passed, 1 skipped, 109 warnings in 87.60s (0:01:27)
```

The skip has the same cause as Appendix A. Ruff lint, architecture and the
format check for 29 changed source, migration and selected test files passed.

## Appendix D — CI regression follow-up (2026-12-05)

The first [PR CI run](https://github.com/GroundedCoreAI/nexusdesk/actions/runs/47480422006)
reported 13 failures across unit and PostgreSQL jobs. The follow-up preserves
unbound run submission against historical migration fixtures and updates
routing, authenticated playground, ticket approval, and memory tests to
exercise their supported entry points. The live Tool cases verify denial.

The nine affected test modules, including the Phase 0 authorization suite,
ran on a fresh PostgreSQL database migrated to head: **115 passed, 9 skipped**.
The related non-PostgreSQL routing and execution compatibility selection also
passed: **14 passed**.
