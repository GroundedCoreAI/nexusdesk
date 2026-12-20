# Phase 1 · Execution isolation task breakdown

> Status · Local execution and replay paths implemented. Linux qualification, integrated tests and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [01](01-business-goals.md) · [02](02-requirements.md) · [03](03-technical-design.md) · [04](04-test-plan.md) · [05](05-acceptance-plan.md) · [review](../../../architecture/sandbox/sandbox-architecture-review.md) · `codex/docs-unified-roles-review` at `618862e`<br>
> Constraints · One OpenSandbox adapter, no local fallback. Only reviewed fixtures. Preserve trusted execution, SSE and existing definition-test semantics.
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## 1. Tasks in dependency order

**1A** delivers the shared step store and reader independently of the SDK trial. **1B** requires [Phase 0 qualification](../phase-0-opensandbox-compatibility/05-acceptance-plan.md) before any real OpenSandbox dispatch. **1C** admits the agent tool only after the asynchronous test path and recovery checks are proven. **1D** verifies database-only replay and rollback.

Backend paths start at `backend/src/agent_platform/`. Below, `runtime/` means `core_platform/agent_runtime/`, `platform/` means `applications/platform_runtime/`, `services/` means `core_platform/platform_services/` and `skills/` means `business_capabilities/skill_library/`. Test files named in each group are planned additions alongside the [regression suite](04-test-plan.md#6-regression-scope).

### 1A · Shared private steps

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T1 | Recheck Alembic head. Create scoped streams and ordered steps with uniqueness, retention and safe downgrade guards. Verify upgrade on an existing database without job tables. | New `backend/migrations/versions/0113_execution_steps.py`, `backend/tests/test_execution_steps_postgres.py` | — | FR-6, AC-6, P1-CM-01, R1 |
| T2 | Implement the typed writer and page reader. Lock origin before stream, fence leases, deduplicate delivery and atomically attach event pointers. Test all three origins and pruning. | New `runtime/execution_steps.py`, modify `runtime/repository.py` | T1 | FR-6, AC-6, P1-IT-10, P1-IT-11 |
| T3 | Record model boundaries, routing, branch order, dispatch, observations, insertion and actual consumption. Redact before emission. Keep transient deltas and SSE cursor unchanged. | Modify `runtime/{engine,worker}.py`, new `backend/tests/test_react_step_capture.py` | T2 | FR-6, AC-6, P1-IT-09, P1-IT-10, R2 |
| T4 | Add authorized Run pages and a reusable scoped read projection. Test stable watermark, reauthorization, missing history and legacy fallback. | Modify `platform/api/routes.py`, `services/observability/service.py`, `backend/tests/test_run_inspector.py` | T2 | FR-6, AC-6, P1-IT-11, P1-CM-02, R2 |
| T5 | Render causal groups in the existing tabs. Merge pages by sequence, preserve metrics, show gaps and avoid counting nested durations twice. | Modify `frontend/src/shared/components/{RunOverview,ui}.tsx`, `frontend/src/i18n/`, new `frontend/tests/run-steps.spec.ts` | T3, T4 | FR-6, AC-6, P1-IT-09, P1-IT-11 |

**Handoff to Phase 2.** Publish the shared migration, writer and read contract after T1–T4 with a simulation-origin fixture and no job table. T5 supplies the shared UI. Check isolation between origins even when IDs coincide. Neither handoff depends on T6–T16.

### 1B · Standalone Skill test

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T6 | Bind the qualified SDK, secret, profile and empty approvals. Define vendor-neutral execute, cancel and inspect operations. Reject unknown backends before dispatch. | Modify `backend/{pyproject.toml,uv.lock}`, `services/platform_settings/settings.py`, `platform/{runtime_composition,platform_services}.py`, new `services/integrations/sandbox/contracts.py` | Phase 0 decision covering A1–A3 and C1–C3 | FR-2, FR-5, AC-2, AC-5, P1-UT-02, P1-UT-05, P1-CM-03 |
| T7 | Commit a unique request, fingerprint, deployment slot, correlation, deadlines and cleanup fields. Serialize admission and expiring recovery claims without holding locks across I/O. | New `backend/migrations/versions/0114_sandbox_jobs.py`, `services/integrations/sandbox/jobs.py`, `backend/tests/test_sandbox_jobs_postgres.py` | T2, T6 | FR-3, FR-6, AC-3, AC-6, P1-UT-03, P1-CM-01, R1 |
| T8 | Verify scope, digest, object path, package, entrypoint, standard-library inventory and input. Separate author and published agent approvals. | Modify `skills/{importing,service,models}.py`, new `backend/tests/test_sandbox_eligibility.py` | T6 | FR-1, FR-5, AC-1, P1-UT-01, P1-UT-07, P1-IT-01 |
| T9 | Implement the SDK lifecycle. Persist handle before dispatch, enforce limits, record stages atomically and prioritize verified destruction on all exits. | New `services/integrations/sandbox/opensandbox_client.py`, `backend/tests/test_opensandbox_adapter.py` | T7, T8 | FR-2, FR-3, FR-6, AC-2, AC-3, P1-UT-05, P1-IT-02, P1-CM-04 |
| T10 | Resolve unknown create and cleanup outcomes on demand. Test bounded retries, narrow pauses, expiring claims, ownership and late handles. | New `services/integrations/sandbox/recovery.py`, modify `jobs.py` in the same directory | T9 | FR-3, AC-3, P1-UT-06, P1-IT-06, P1-IT-07, R3 |
| T11 | Provide asynchronous submission, authorized status, cancellation and read-only step pages. Exercise restart with competing polls and no background re-dispatch. | Modify `skills/{routes,service,models}.py`, new `backend/tests/test_skill_sandbox_api_postgres.py` | T4, T10 | FR-1, FR-3, FR-6, AC-1, AC-3, AC-6, P1-IT-01, P1-IT-03, P1-IT-07, P1-IT-11, R3, R4 |
| T12 | Separate package testing from definition testing. Restore progress from request ID after disconnect. Display execution and cleanup separately. | Modify `frontend/src/features/skills/{TestWorkbench.tsx,SkillPackageCard.tsx,api.ts,contracts.ts}`, `frontend/src/i18n/`, new `frontend/tests/skill-sandbox.spec.ts` | T5, T11 | FR-3, FR-6, AC-3, AC-6, P1-IT-08, P1-IT-11, P1-CM-02 |

**Handoff to 1C.** Record the approved 2500-cent result, rejection after a changed digest, verified Linux controls, duplicate and lost-acknowledgement behavior, concurrent restart recovery, cancellation and cleanup evidence. Keep agent grants empty if any safety control or the synchronous budget is unresolved.

### 1C and 1D · ReAct and verification

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T13 | Bind a named calculation to a published version. Propagate branch identity, earlier absolute deadline and cleanup reserve. Recheck authorization at handoff. | Modify `platform/runtime_factory.py`, `services/integrations/business_tools/platform_tools.py`, `core_platform/tool_gateway/harness.py`, new `backend/tests/test_sandbox_react.py` | T12, 1B evidence | FR-4, AC-4, P1-UT-04, P1-UT-07, P1-IT-04, P1-IT-08 |
| T14 | Compare a two-round parallel run with an independent expected sequence after browser closure. Verify no repeated calls, changed metrics or billing. Inject stale lease, retention and interrupted persistence. | New `backend/tests/test_sandbox_replay_postgres.py`, extend `frontend/tests/run-steps.spec.ts` | T13 | FR-6, AC-6, P1-IT-09, P1-IT-10, P1-IT-11, C5 |
| T15 | Revoke grants, drain or quarantine active jobs, roll back the app against retained tables and run baseline regressions. Record every case separately. | `backend/tests/test_sandbox_jobs_postgres.py`, [04 §6](04-test-plan.md#6-regression-scope), future `06-test-report.md` | T14 | FR-5, AC-5, P1-IT-05, P1-CM-01, P1-CM-02, P1-CM-03 |
| T16 | Decide A1–A6 and C1–C5 against the tested SHA. Preserve independent release restrictions. | Future `07-acceptance-report.md` | T15 | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6 |

## 2. Baseline discrepancies and decisions

### R1 · One migration owner

The original review cites the next revision for jobs. [0112, lines 3–4](../../../../backend/migrations/versions/0112_roles_service_merge.py#L3) is the current head. Section 9 added shared diagnostics. Phase 1 owns both revisions in 03, first steps, then jobs. Recheck and renumber together if the head changes. Phase 2 consumes the first migration with no competing revision.

### R2 · Timeline completeness

[Detail, line 654](../../../../backend/src/agent_platform/core_platform/platform_services/observability/service.py#L654) limits recent events to 200. [Worker, line 123](../../../../backend/src/agent_platform/core_platform/agent_runtime/worker.py#L123) handles deltas separately and [engine, line 180](../../../../backend/src/agent_platform/core_platform/agent_runtime/engine.py#L180) executes concurrent branches. Use 03’s durable links, stable pages and actual feedback references. Preserve the existing timeline for legacy records. P1-IT-09 is mandatory.

### R3 · No durable execution queue

[Existing test routes, line 237](../../../../backend/src/agent_platform/business_capabilities/skill_library/routes.py#L237) cover definition tests. A process-local package test cannot resume from an in-memory payload after process loss. The 03 status route claims one due reconciliation, never a second execution. The steps route only reads.

### R4 · Resource-specific replay

[Run detail, line 1882](../../../../backend/src/agent_platform/applications/platform_runtime/api/routes.py#L1882) checks a Run owner. Standalone tests have no Run. Use the Skill resource and original actor for every step page per 03. Verify that a copied request ID grants no access in P1-IT-11.

## Development order update · 2026-12-20

Follow the [owner’s revised sequence](../README.md#development-sequence-update--2026-12-20). Develop with controlled doubles first. Keep qualification and deployment gates for real execution. See [local evidence and limitations](../local-verification.md).
