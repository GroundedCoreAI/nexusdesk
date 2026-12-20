# Phase 1 · Execution isolation — test report

> Status · Local test scope completed; real OpenSandbox and Linux cases pending_env.<br>
> Created · 2026-12-20<br>
> Basis · [04-test-plan.md](04-test-plan.md) (P1-UT-01–07, P1-IT-01–11, P1-CM-01–04), [02-requirements.md](02-requirements.md) (FR-1–FR-6, AC-1–AC-6)<br>
> Executor · JackChow (WorkBuddy-assisted); Date · 2026-12-20<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree; QA evidence tool fix only)

## 1. Scope and environment

| Environment | Configuration | Purpose |
|---|---|---|
| macOS ARM64 host | Darwin 27.3.0, Python 3.12.13 in `backend/.venv`, uv 0.11.3 | Unit, mocked SDK, lint, frontend and browser tests |
| PostgreSQL 17 | Container `sandbox-acceptance-pg`, database `sandbox_acceptance` on `127.0.0.1:55433`, Alembic head `0114_sandbox_jobs` | Dedicated-tenant integration and migration cases |
| PostgreSQL 17 | Container `sandbox-acceptance-pg`, database `sandbox_phase2_20261220` at `0113_execution_steps` | Phase 2 no-job-table precondition |
| Controlled doubles | SDK double, fake gateway, scripted model, no `AGENT_OPENSANDBOX_ENDPOINT` or key | Interface and recovery logic |
| Dedicated Linux OpenSandbox | **Absent** | P1-IT-02, real parts of P1-IT-03/06/08, P1-CM-04 |

No real OpenSandbox instance, production route, live model or customer data was used. All PostgreSQL cases used generated tenant IDs and disposable databases.

## 2. Execution summary

| Item | Result | Evidence |
|---|---|---|
| Focused backend suite | **155 passed**, 91 warnings in 63.66 s | Appendix A-1 |
| Extended regression suite | **291 passed**, 1 environment-blocked, 5 warnings | Appendix A-2 |
| Fail-closed settings and availability | **32 passed** | Appendix A-3 |
| Phase 2 steps-only database suite | **14 passed** | Appendix A-4 |
| Phase 0 offline retest | **12 passed** | Phase 0 supplement |
| Post-fix consolidated backend rerun | **482 passed**, 1 environment-blocked, **0 warnings** in 81.74 s | Appendix A-8 |
| Backend ruff / format / architecture | **All checks passed**, 5 files already formatted, architecture gate passed | Appendix A-5 |
| Frontend typecheck / i18n / build | Passed; 5,341 translations in four locales; build has a bundle-size warning | Appendix A-6 |
| Playwright `run-steps` + `sandbox-workflows` | **2 passed** | Appendix A-7 |
| Open P0/P1 defects | None found in Phase 1 code |

The single environment-blocked regression is `test_agent_execution_phase4_runtime_host.py::test_disabled_host_still_recovers_existing_records`. In this host `capture_start_token()` returns `None` for a live `sleep` process because the WorkBuddy path shim hides the macOS `ps` identity source. The test therefore observes `manual_remediation=1` instead of `terminated=1`. This is an environment limitation, not a Phase 1 regression; it is recorded as E1 in §8.

The owner subsequently corrected `backend/alembic.ini` (`path_separator = os`), the SDK adapter cleanup bounds, the simulation fixture strictness, and test synchronisation/markers. The consolidated rerun in Appendix A-8 passed 482 tests with zero warnings; E1 remains unchanged because the process-identity source is still unavailable in this environment.

## 3. Unit cases (P1-UT) — per-case results

| ID | Case | Test location | Result |
|---|---|---|---|
| P1-UT-01 | Scope, permission, digest, metadata, path, revision changes denied before dispatch | `test_skill_library_api_postgres.py::test_sandbox_package_pinned`; `test_opensandbox_adapter.py::test_adapter_contract`; `test_sandbox_react.py::test_react_sandbox_authorization_and_feedback` | **Pass (controlled double)** |
| P1-UT-02 | Missing endpoint, auth, grant, pin or limit causes zero starts | `tests/test_execution_phase6_settings.py`, `tests/test_runtime_availability.py`, `test_opensandbox_adapter.py` | **Pass** |
| P1-UT-03 | Invalid schema, stream overflow, stale approval, duplicate key | `test_opensandbox_adapter.py::test_adapter_contract[oversize/invalid]`; `test_runtime_postgres.py::test_sandbox_reservation_and_recovery` | **Pass** |
| P1-UT-04 | Tool mapping change or revoked access before result | `test_sandbox_react.py::test_react_sandbox_authorization_and_feedback[granted=False]` | **Pass** |
| P1-UT-05 | Protocol double: cancel-before-create, timeout, missing control, unknown ID; no SDK types leaked | `test_opensandbox_adapter.py::test_adapter_contract`; `test_runtime_postgres.py::test_sandbox_reservation_and_recovery` | **Pass** |
| P1-UT-06 | Fake-clock verification retries, delayed creation, expiry and racing pollers | `test_runtime_postgres.py::test_sandbox_reservation_and_recovery`; `test_opensandbox_adapter.py::test_destroy_timeout` | **Pass** |
| P1-UT-07 | Unsupported import, digest change mid-run, exhausted tool budget | `test_skill_library_api_postgres.py::test_sandbox_package_pinned`; `test_sandbox_react.py::test_react_sandbox_authorization_and_feedback` | **Pass** |

## 4. Integration cases (P1-IT) — per-case results

| ID | Case | Test location | Result | Boundary |
|---|---|---|---|---|
| P1-IT-01 | 1250+1250 fixture; altered binding refused | `test_skill_library_api_postgres.py::test_sandbox_package_pinned` | **Pass (local)** | SDK double; real fixture execution belongs to Phase 0. |
| P1-IT-02 | Container file, network, identity, quota and stream controls | None available | **pending_env** | No Linux OpenSandbox deployment or control targets. |
| P1-IT-03 | Duplicate, cancel, deadline, overflow, disconnect, crash, TTL, failed destroy | `test_runtime_postgres.py::test_sandbox_reservation_and_recovery`; `test_opensandbox_adapter.py` | **Pass (local)** | Provider lifecycle and fault paths are driven by doubles. |
| P1-IT-04 | Allowed agent, foreign workspace, revoked grant, cancelled parent | `test_sandbox_react.py::test_react_sandbox_authorization_and_feedback` | **Pass (local)** | Authorization is exercised through PlatformTools and RuntimeEngine. |
| P1-IT-05 | Roll forward to jobs, grant/revoke, rollback with active job | `test_execution_governance_observability_postgres.py::test_it1b_fresh_database_upgrades_through_new_head`; `test_runtime_worker_probes.py::test_0098_*` | **Pass (local)** | Migration chain verified; no app rollback with live traffic. |
| P1-IT-06 | Dropped real create, paginated metadata, delayed/foreign matches, no-filter fallback | Phase 0 supplement mock cases; no integrated real fault run | **pending_env** | SDK-only decisions passed; real deployment behavior remains open. |
| P1-IT-07 | Interrupted destroy/inspection, racing status polls, expiring claim, stale result, narrow pause | `test_runtime_postgres.py::test_sandbox_reservation_and_recovery` | **Pass (local)** | No real provider acknowledgements were withheld. |
| P1-IT-08 | Async draft vs synchronous ReAct under deadlines | `test_sandbox_react.py`; `test_runtime_postgres.py` | **Pass (functional, local)** | Lifecycle timing remains `not_measured`. |
| P1-IT-09 | Two rounds, reverse completion, replay from PostgreSQL with clean reader | `test_runtime_postgres.py::test_worker_private_steps_reopen`; `frontend/tests/run-steps.spec.ts` | **Pass (local)** | No live stream, model or sandbox call during replay. |
| P1-IT-10 | Denial, cancel, duplicate delivery, stale lease, DB failure, late cleanup | `test_execution_governance_observability_postgres.py::test_private_step_pages_and_retention` | **Pass (local)** | Coverage and gaps asserted from durable rows. |
| P1-IT-11 | Pages beyond 200 steps, cross-origin IDs, revocation, SSE compatibility | `test_execution_governance_observability_postgres.py::test_private_step_pages_and_retention`; Playwright `run-steps` | **Pass (local)** | Authorization and legacy history preserved. |

## 5. Common checks (P1-CM) — per-case results

| ID | Check | Test location | Result |
|---|---|---|---|
| P1-CM-01 | Steps then jobs migration; downgrade with retained evidence | `test_execution_governance_observability_postgres.py::test_it1b_fresh_database_upgrades_through_new_head`; `test_runtime_worker_probes.py::test_0098_*` | **Pass (local)** |
| P1-CM-02 | Cross-scope read/cancel, audit, trace and UI redaction | `test_execution_governance_observability_postgres.py`, `test_sandbox_react.py`, Playwright | **Pass (local)** |
| P1-CM-03 | Defaults, invalid TLS, revoked image, native package policy | `tests/test_execution_phase6_settings.py`, `tests/test_runtime_availability.py` | **Pass (local)** |
| P1-CM-04 | Linux component pins, sidecar policy, reachable targets, denial and limits | None available | **pending_env** |

## 6. Regression scope

Executed: `test_run_inspector.py`, `test_execution_r19_replay_terminal.py`, `test_execution_sandbox.py`, `test_agent_execution_phase4_runtime_host.py`, `test_skill_package_importing.py`, `test_react_engine_adapter.py`, `test_runtime_worker_probes.py`, `test_runtime_baseline.py`, `test_authorization_phase4_simulation.py`, `test_execution_phase6_invariants.py`, `test_execution_phase6_settings.py`, `test_runtime_availability.py`. Result: 323 passed, plus one environment-blocked Host identity case (E1). No Phase 1 code change was needed.

## 7. Defects found and fixed

| # | Level | Defect | Fix | Regression |
|---|---|---|---|---|
| — | — | No Phase 1 code defect found | Not applicable | Not applicable |

D2 in the Phase 0 supplement concerns the QA evidence tool only. E1 in §8 is an environment limitation.

## 8. Residual risks

| # | Level | Description | Disposition |
|---|---|---|---|
| R1 | Gate | Phase 0 Linux qualification is absent, so C4 cannot close | Integration owner; required before any real dispatch |
| R2 | Gate | Real provider fault injection and authoritative inventory were not exercised | Integration owner with the qualified deployment |
| R3 | Informational | No lifecycle timing measured | Keep `not_measured`; no deadline claim |
| R4 | Informational | WorkBuddy shim hides macOS process start identity in one trusted Host regression | Re-run outside the shim or on Linux; not a sandbox gate |

## 9. Optional CI evidence

None. CI provenance is outside the phase exit criteria.

## Appendix A — local execution snapshots (2026-12-20)

### A-1 Focused suite

```text
tests/test_opensandbox_adapter.py tests/test_sandbox_react.py tests/test_runtime_engine.py tests/test_runtime_postgres.py tests/test_execution_governance_observability_postgres.py tests/test_skill_library_api_postgres.py tests/test_service_application_v2_preview_api.py tests/test_platform_postgres.py
155 passed, 91 warnings in 63.66s (0:01:03)
```

### A-2 Extended regression

```text
tests/test_run_inspector.py tests/test_execution_r19_replay_terminal.py tests/test_execution_sandbox.py tests/test_agent_execution_phase4_runtime_host.py tests/test_skill_package_importing.py tests/test_react_engine_adapter.py tests/test_runtime_worker_probes.py tests/test_runtime_baseline.py tests/test_authorization_phase4_simulation.py tests/test_execution_phase6_invariants.py
273 passed, 5 warnings, 19 errors   [first run: stale pytest temp root]
291 passed, 5 warnings, 1 failed    [fresh TMPDIR; failure = E1]
```

### A-3 Settings and availability

```text
tests/test_execution_phase6_settings.py tests/test_runtime_availability.py
32 passed, 1 warning in 6.92s
```

### A-4 Steps-only database precondition

```text
tests/test_service_application_v2_preview_api.py tests/test_platform_postgres.py::test_evaluation_never_executes_live_business_tools tests/test_authorization_phase4_simulation.py
14 passed, 10 warnings in 10.65s
```

### A-5 Lint and gates

```text
uv run ruff check src tests -> All checks passed!
uv run ruff format --check <new sandbox source files> -> 5 files already formatted (post-fix)
python3 scripts/check_architecture.py -> architecture gate passed
git diff --check -> no output
```

### A-6 Frontend

```text
npm run typecheck -> passed
npm run check:i18n -> Verified 5341 translations in zh-CN, zh-TW, en, hi
npm run build -> built in 3.18s (bundle-size warning only)
```

### A-7 Playwright

```text
Running 2 tests using 1 worker
✓ tests/run-steps.spec.ts:4:1 › Run Inspector reads pinned history without live events and retains unlinked rows
✓ tests/sandbox-workflows.spec.ts:4:1 › Synthetic simulation, scoped replay and package test recovery stay separate
2 passed (3.3s)
```

### A-8 Post-fix consolidated backend rerun (2026-12-20 19:47)

```text
TMPDIR=/tmp/sandbox-qa-rerun-20261220c
TEST_DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:55433/sandbox_acceptance
AGENT_DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:55433/sandbox_acceptance
uv run pytest -q <20 focused, settings, availability and regression files>

1 failed, 482 passed in 81.74s (0:01:21)
# failure = E1: disabled_host_still_recovers_existing_records (environment identity source)
# 0 deprecation warnings after path_separator = os
```
