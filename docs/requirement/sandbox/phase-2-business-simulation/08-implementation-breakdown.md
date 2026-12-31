# Phase 2 · Business simulation task breakdown

> Status · Local simulation and replay available. Combined tests and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [01](01-business-goals.md) · [02](02-requirements.md) · [03](03-technical-design.md) · [04](04-test-plan.md) · [05](05-acceptance-plan.md) · [review](../../../architecture/sandbox/sandbox-architecture-review.md) · `codex/docs-unified-roles-review` at `618862e`<br>
> Constraints · One synthetic turn, mock tools only, scripted model by default. No live session, job migration or sandbox service.

## 1. Tasks in dependency order

Start with detectors and snapshot resolution. Develop fixtures independently of OpenSandbox. Integrate persisted diagnostics after [Phase 1 T1–T4](../phase-1-execution-isolation/08-implementation-breakdown.md#1a--shared-private-steps). Reuse its T5 renderer. The Phase 1 agent rollout and the Phase 0 Linux environment are outside this dependency chain.

Backend paths start at `backend/src/agent_platform/`. Below, `apps/` means `business_capabilities/customer_service/service_apps/` and `web/` means `frontend/src/features/service-apps/`.

### 2A · Isolated dependencies and fixtures

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T1 | Install forbidden-call counters, attempted DML probes and independent committed snapshots before resolution. Seed a fake violation to prove detection even if caught or rolled back. | New `backend/tests/test_simulation_tripwires_postgres.py` | — | FR-2, AC-2, P2-IT-05, P2-CM-01, R1 |
| T2 | Extract read-only draft and release resolution. Intersect actor, app, bound version and allowed built-ins. Reject live fields and stale identity. | Modify `apps/service.py`, new `apps/simulation.py`, `backend/tests/test_simulation_snapshot.py` | T1 | FR-1, AC-1, P2-UT-01, P2-IT-01, R1 |
| T3 | Version synthetic order, proposed ticket and handoff fixtures. Reuse MockTools validation. Reject mismatched arguments and unsupported tools even after a false success reply. | Modify `business_capabilities/evaluation/service.py`, new `apps/simulation_fixtures.py`, `backend/tests/test_simulation_tools.py` | T1 | FR-2, AC-2, P2-UT-02, P2-IT-02 |
| T4 | Compose a single-turn scripted ReAct engine with empty context, fixture-only tools and no persistent checkpointer. Verify zero model transport, connector resolution or job calls. | Modify `applications/platform_runtime/runtime_factory.py`, `core_platform/agent_runtime/engine.py`, `apps/simulation.py` | T2, T3 | FR-2, FR-3, AC-2, AC-3, P2-IT-02, P2-IT-05, R2 |
| T5 | Add explicit gateway consent, scoped profile, budget and accounting using a controlled model fixture. Exercise revoked, missing and over-budget profiles. | Modify `applications/platform_runtime/runtime_factory.py`, `apps/simulation.py`, new `backend/tests/test_simulation_model.py` | T4 | FR-3, AC-3, P2-UT-03, P2-IT-03, R2 |

### 2B · Resource API, diagnostics and operator workflow

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T6 | Bind the shared step writer to the simulation ID. Validate write allowlists and scoped audit. Persist blocked and interrupted boundaries without creating a Run or job. | Modify `apps/simulation.py`, `core_platform/platform_services/persistence/store.py`, reuse `core_platform/agent_runtime/execution_steps.py` | T4, Phase 1 T1–T4 | FR-2, FR-3, AC-2, AC-3, P2-IT-05, P2-IT-06, P2-CM-01, R3 |
| T7 | Add simulation submission and read-only step pages under the application. Test independent grants, cross-origin ID collisions, revocation between pages and no repeated usage. | Modify `apps/{routes,service}.py`, new `backend/tests/test_service_app_simulations_postgres.py` | T5, T6 | FR-1, FR-3, FR-4, AC-1, AC-3, AC-4, P2-IT-01, P2-IT-06, P2-CM-03 |
| T8 | Separate preview and simulation state, disclose model mode, label proposals and discard late responses after scope changes. Reuse the scoped steps view. | Modify `web/{api,contracts}.ts`, `web/experience/CustomerInteractionWorkspace.tsx`, `web/components/RunDiagnostics.tsx`, `frontend/src/i18n/`, new `frontend/tests/service-app-simulation.spec.ts` | T7, Phase 1 T5 | FR-3, FR-4, AC-3, AC-4, P2-UT-04, P2-IT-04, P2-CM-02 |

### 2C · Prove absence of business effects and safe rollback

| ID | Task and completion condition | Files | Depends on | Trace |
|---|---|---|---|---|
| T9 | Run through HTTP for both selectors and modes including denial, cancellation, invalid fixture, failure and timeout. Wait for all asynchronous work. Compare attempted calls and committed contents. | Extend `backend/tests/test_simulation_tripwires_postgres.py` and `backend/tests/test_service_app_simulations_postgres.py` | T7 | FR-1, FR-2, FR-3, AC-1, AC-2, AC-3, P2-IT-05, P2-IT-06, P2-CM-01 |
| T10 | Remove simulation access, return to preview and regress evaluation with only the shared migration applied. Record every case, scope and detector result. | [04 §6](04-test-plan.md#6-regression-scope), future `06-test-report.md` | T8, T9 | FR-4, AC-4, P2-IT-04, P2-CM-02, P2-CM-03 |
| T11 | Decide A1–A4 and C1–C2 against the tested SHA. Record outstanding issues and restrictions. | Future `07-acceptance-report.md` | T10 | AC-1, AC-2, AC-3, AC-4 |

## 2. Baseline discrepancies and decisions

### R1 · Existing preview creates real state

[Preview, lines 3082–3099](../../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/service.py#L3082) opens a session and uses the runtime. Extract only read-only resolution in 03. Verify through an independent HTTP path with probes active before any snapshot lookup. Include attempted writes even when rolled back.

### R2 · Mock tools alone leave a model dependency

[Evaluation, lines 393–404](../../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py#L393) binds a model alongside [MockTools, line 74](../../../../backend/src/agent_platform/business_capabilities/evaluation/service.py#L74). Use explicit scripted injection for the default mode. Only the permitted gateway mode can issue model calls. Keep existing evaluation behavior unchanged.

### R3 · Simulation steps have no live Run

The [existing preview history, line 758](../../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/routes.py#L758) belongs to live preview. Phase 1 owns the shared migration and reader. Phase 2 adds the simulation resource route in 03 and verifies it without `sandbox_jobs`, OpenSandbox or a second migration. Simulation data must never appear in preview history.

## Development order update · 2026-12-20

Follow the [owner’s revised sequence](../README.md#development-sequence-update--2026-12-20). Develop with controlled doubles first. Keep qualification and deployment gates for real execution. See [local evidence and limitations](../local-verification.md).
