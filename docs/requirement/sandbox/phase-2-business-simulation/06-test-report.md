# Phase 2 · Business simulation — test report

> Status · Local test scope completed; no server-dependent case in this phase.<br>
> Created · 2026-12-20<br>
> Basis · [04-test-plan.md](04-test-plan.md) (P2-UT-01–04, P2-IT-01–06, P2-CM-01–03), [02-requirements.md](02-requirements.md) (FR-1–FR-4, AC-1–AC-4)<br>
> Executor · JackChow (WorkBuddy-assisted); Date · 2026-12-20<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree; QA evidence tool fix only)

## 1. Scope and environment

| Environment | Configuration | Purpose |
|---|---|---|
| macOS ARM64 host | Python 3.12.13 in `backend/.venv`, uv 0.11.3 | Unit, controlled gateway double, browser tests |
| PostgreSQL 17 | Container `sandbox-acceptance-pg`, database `sandbox_phase2_20261220` at `0113_execution_steps` only | Mandatory Phase 2 precondition: no `sandbox_jobs`, no OpenSandbox service |
| Controlled doubles | Scripted model, fake gateway, fail-on-call live-dependency spies | Effect-free simulation and gateway accounting |
| Browser | Playwright bundled Chromium with mocked HTTP and a temporary Vite server | Localized operator workflow and replay |

Verified precondition: `to_regclass('sandbox_jobs')` returned `NULL` while `execution_steps` exists; no `AGENT_OPENSANDBOX_*` or `AGENT_SKILL_SANDBOX_*` variable was set. No customer data, live session, real model call, business write or OpenSandbox dispatch occurred.

## 2. Execution summary

| Item | Result | Evidence |
|---|---|---|
| Steps-only database suite | **17 passed**, 0 warnings in 11.94 s after fixture fixes | Appendix A-1 |
| Focused backend suite including preview API | **155 passed** on the 0114 database | Phase 1 06 A-1 |
| Retained Quickstart L1/L2 smoke | Passed on image `sandbox-review-1797762252281`; DB `0114_sandbox_jobs`, zero sandbox jobs | `../local-verification.md` §Phase 2 deployment follow-up |
| Frontend typecheck / i18n / build | Passed; 5,341 translations; bundle-size warning only | Phase 1 06 A-6 |
| Playwright `sandbox-workflows` and `run-steps` | **2 passed** | Phase 1 06 A-7 |
| Backend ruff / format / architecture | All checks passed | Phase 1 06 A-5 |
| Open P0/P1 defects | None found in Phase 2 code |

## 3. Unit cases (P2-UT) — per-case results

| ID | Case | Test location | Result |
|---|---|---|---|
| P2-UT-01 | Extra agent capability, foreign release, unsupported engine, live-only field | `test_service_application_v2_preview_api.py::test_simulation_no_live_dispatch`; `test_knowledge_simulation_gateway_boundaries`; `test_authorization_phase4_simulation.py` | **Pass** |
| P2-UT-02 | Wrong synthetic ID, invalid tool arguments, missing response, false model success | `test_simulation_no_live_dispatch`; `test_knowledge_simulation_gateway_boundaries` | **Pass** |
| P2-UT-03 | Missing model permission, profile, budget or consent | `test_knowledge_simulation_gateway_boundaries` | **Pass** |
| P2-UT-04 | Change mode or scope during a request | `frontend/tests/sandbox-workflows.spec.ts`; scoped replay checks in preview API tests | **Pass** |

## 4. Integration cases (P2-IT) — per-case results

| ID | Case | Test location | Result |
|---|---|---|---|
| P2-IT-01 | Draft versus release, narrower schema, revocation | `test_service_application_v2_preview_api.py` simulation cases | **Pass** |
| P2-IT-02 | Lookup, ticket proposal, handoff, blocked tool and timeout | `test_simulation_no_live_dispatch` | **Pass** |
| P2-IT-03 | Scripted and approved gateway modes with measured calls | `test_knowledge_simulation_gateway_boundaries` | **Pass (controlled gateway fixture)** |
| P2-IT-04 | Independent simulation/preview grants and mixed-mode browser session | `test_sandbox_workflows.spec.ts`; preview API regression | **Pass** |
| P2-IT-05 | Tripwires before snapshot resolution; draft/release, both modes, success, denial, missing fixture, invalid call, error and cancellation | `test_simulation_no_live_dispatch`; `test_knowledge_simulation_gateway_boundaries`; `test_platform_postgres.py::test_evaluation_never_executes_live_business_tools` | **Pass** |
| P2-IT-06 | Reopen by simulation ID, cross-origin UUID collision, foreign actor, revocation between pages | Preview API simulation tests; `test_sandbox_workflows.spec.ts` | **Pass** |

The live-dependency spies cover snapshot, live factory, bound model, retrieval, skill sandbox submit and gateway invocation. The SQL `before_cursor_execute` probe allowed only scoped step and audit writes; no business DML was observed.

## 5. Common checks (P2-CM) — per-case results

| ID | Check | Test location | Result |
|---|---|---|---|
| P2-CM-01 | Attempted DML and committed row contents compared | `test_simulation_no_live_dispatch`; `test_knowledge_simulation_gateway_boundaries` | **Pass** |
| P2-CM-02 | Traces, schemas and browser history contain no raw arguments, credentials or customer data | Preview API trace assertions; Playwright replay | **Pass** |
| P2-CM-03 | Grant/revocation matrix with only the shared steps revision and no sandbox dependency | Steps-only database suite; `to_regclass('sandbox_jobs')` = `NULL` | **Pass** |

## 6. Regression scope

Executed with the steps-only database: `test_service_application_v2_preview_api.py`, `test_platform_postgres.py::test_evaluation_never_executes_live_business_tools` and `test_authorization_phase4_simulation.py`. Result: 17 passed after the owner tightened the synthetic fixtures. The broader focused run on the 0114 database also passed the preview API cases. Existing preview, evaluation and scoped access behavior remained unchanged.

## 7. Defects found and fixed

| # | Level | Defect | Fix | Regression |
|---|---|---|---|---|
| — | — | No Phase 2 code defect found | Not applicable | Not applicable |

## 8. Residual risks

| # | Level | Description | Disposition |
|---|---|---|---|
| R1 | Informational | Gateway mode used a controlled fixture, not a real billed model transport | Real gateway accounting remains a separate operations check; not a Phase 2 functional gate under the approved test plan |
| R2 | Informational | Mixed-mode browser behavior was checked with mocked HTTP, not against the retained Quickstart | Will be covered by the final unified deployment smoke test |
| R3 | Informational | No production data or customer upload was used by design | Scope restriction, not a defect |

## 9. Optional CI evidence

None. CI provenance and capacity metrics are outside the phase exit criteria.

## Appendix A — steps-only execution snapshot

```text
to_regclass('sandbox_jobs') = NULL
to_regclass('execution_steps') = execution_steps
no AGENT_OPENSANDBOX_* / AGENT_SKILL_SANDBOX_* variables set

tests/test_service_application_v2_preview_api.py
tests/test_platform_postgres.py::test_evaluation_never_executes_live_business_tools
tests/test_authorization_phase4_simulation.py
14 passed, 10 warnings in 10.65s   [pre-fix]
17 passed in 11.94s                [post-fix, 0 warnings]
```
