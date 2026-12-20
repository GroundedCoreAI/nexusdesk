# Local verification of Phase 0 and Phase 1A

> Status · Interim engineering evidence. No phase acceptance or high-risk approval.
>
> Created · 2026-12-20
>
> Basis · [Phase 0 tasks](phase-0-opensandbox-compatibility/08-implementation-breakdown.md) and [Phase 1 tasks](phase-1-execution-isolation/08-implementation-breakdown.md) at base revision `618862e` with local changes.
>
> Revised · 2026-12-20 · [Test report](phase-0-opensandbox-compatibility/06-test-report.md) · [Acceptance decision](phase-0-opensandbox-compatibility/07-acceptance-report.md) · [Linux retest matrix](phase-0-opensandbox-compatibility/retest.md). Phase 0 remains pending_env and Phase 1B remains blocked.

> Revised · 2026-12-20 · Docker server proxy regression

## Docker compatibility regression

The fixed Docker profile requires fresh evidence and approval. Execution remains disabled.

| Check | Observed result |
|---|---|
| Adapter, ReAct and pinned package tests | 9 passed, including a temporary PostgreSQL database migrated to 0114 and an SDK mock transport blocking uploads to a different host or port |
| Phase 0 offline suite | 12 passed. The blank manifest remains pending_env. The evidence index requires direct access denial and management key redaction. |
| Retained Quickstart | App-only rebuild, official health probe passed, homepage HTTP 200, database at 0114. A synthetic create inside the app verified proxy mode, denied egress by default and rejection of a different port. |
| Checks | Backend lint, changed-file formatting, QA checks and architecture gate passed. The full backend format check reports 39 unrelated files. |

The pinned SDK warns that the server proxy is in maintenance mode. No fresh live sandbox
was launched. Follow the [isolation checks](../../../qa/opensandbox/README.md#docker-isolation-checks)
before granting execution. The shared host has only been used for read-only connectivity.

## Phase 0

[Offline fixtures and commands](../../../qa/opensandbox/README.md) use the official Python SDK in an isolated environment. No application dependency was added. On macOS ARM64, the fixture produced 2500 cents and all three offline tests passed.

| Probe | Result and limits |
|---|---|
| P0-UT-01 | Missing digest, endpoint, credential or policy fails the synthetic manifest check. The candidate contains no deployment pins or credentials. |
| P0-UT-02 | Synthetic inventory decisions hold ambiguous, early empty and foreign results. |
| P0-IT-04 preparation | With SDK 1.3.1 and an in-memory HTTP transport, a simulated read timeout produced one POST. The request included a 90-second TTL and explicit deny policy. A separate metadata query carried the correlation ID and page number. No server accepted a create. |

P0-IT-01 through P0-IT-05 and P0-CM-01/02 remain open. A dedicated Linux deployment, pinned server and images, independent observer and reachable test targets are required to verify actual enforcement, termination, lookup and withdrawal. No lifecycle timings were measured. Phase 1B stays blocked.

Formal results are recorded in [06-test-report.md](phase-0-opensandbox-compatibility/06-test-report.md) and [07-acceptance-report.md](phase-0-opensandbox-compatibility/07-acceptance-report.md). The acceptance conclusion is `pending_env` (not passed); no high-risk execution is authorized by these local probes.

## Phase 1A

| Area | Local evidence |
|---|---|
| T1 | A dedicated PostgreSQL 17 test database upgraded to `0113_execution_steps`. Empty downgrade to 0112 and re-upgrade succeeded. With one retained simulation step, downgrade was refused and both the revision and row remained intact. |
| T2 | `test_private_origins_dedup_and_rollback` covers the simulation and Skill origin namespaces, resource and actor separation, duplicate delivery and rollback. The two resource endpoints remain in their respective later phases. |
| T3 | `test_worker_private_steps_reopen` runs direct and orchestrated Workers. A fresh reader saw two rounds, reverse tool completion, ordered insertion and consumption, and a terminal step. Private steps stayed outside public events. No real sandbox participated. |
| T4 | `test_private_step_pages_and_retention` covers legacy history, foreign tenant denial, redaction, a pinned 204-step snapshot across a concurrent append and expiry. |
| T5 | [Playwright test](../../../frontend/tests/run-steps.spec.ts) passed in Chromium with mocked HTTP pages and no live stream. It checks feedback visibility, event deduplication and preservation of an unlinked legacy row. |

The following focused backend suite passed 306 tests with 23 warnings against a dedicated migrated database. Ruff lint and the architecture gate passed. Changed backend source files passed format checking. The repository-wide source format check still reports 40 unrelated files. Frontend type checking, four-locale consistency and production build passed with a bundle-size warning.

```sh
cd backend
uv run pytest -q tests/test_execution_governance_observability_postgres.py tests/test_runtime_engine.py tests/test_runtime_postgres.py tests/test_run_inspector.py tests/test_runtime_worker_probes.py tests/test_react_engine_adapter.py tests/test_runtime_baseline.py
```

## Retained local Quickstart

Only the application container was recreated with image `nexusdesk-quickstart:steps-zkw8t3b4qw`. The previous and replacement services used the same Compose environment and ports. The three historical demo and execution flags were exported for Compose but this checkout does not interpolate them. No configuration file was changed. The build used the locally available `node:22-bookworm-slim` Codex build stage after the default tag failed metadata resolution. A transient Debian mirror failure cleared on retry.

The application became healthy and the retained database migrated from 0112 to 0113. A new synthetic local demo run returned 202, completed, and exposed six ordered steps with complete coverage. Detail and steps returned 200. A limit of 201 returned 422 and unauthenticated access returned 401. The retained database and mock-business containers kept their identities.

The remaining Phase 1 gates include real sandbox linkage in P1-IT-09, fault injection across provider calls, and full retention, revocation and rollback scenarios. Keep formal reports for the end of testing and acceptance.

## Phase 0 follow-up after the owner reports

The original local run and the signed decision above remain unchanged. On 2026-12-20 the [updated offline checks](../../../qa/opensandbox/README.md) passed 12 tests with the official SDK 1.3.1, including simulated loss of acknowledgement, a foreign second page, cleanup failures and an altered receipt. Ruff passed and the host fixture returned 2500 cents. No upstream service was contacted.

The checked-in manifest returned exit 2 for missing private endpoint, credential, four immutable digests and dedicated Linux. A disposable synthetic evidence packet went from 21 outstanding entries to 20 after attaching one local test artifact. Neither run granted access or established any Linux control. All five IT cases and full common checks still await the [retest matrix](phase-0-opensandbox-compatibility/retest.md). Lifecycle timing remains unmeasured.

For the retained checkout only the Quickstart app was rebuilt with tag `qa-retest-20261220-1797747196` using the same local Codex build base override. Health checks passed. Database revision 0113 and both dependency container IDs were unchanged. Phase 0 tools remain outside the application image.

## Cross-phase development checkpoint · 2026-12-20

The owner deferred joint testing until staged development is complete. This checkpoint records local engineering checks. The [signed Phase 0 decision](phase-0-opensandbox-compatibility/07-acceptance-report.md) remains pending_env. The offline suite passed 12 checks again. Real control-plane calls, Linux policy verification, performance measurements, full fault injection and release acceptance remain pending.

### Scope implemented locally

- Phase 1B uses migration `0114_sandbox_jobs`, a single reservation per deployment, a scoped request UUID and a Python calculation with integer cents. See [job ownership and recovery](../../../backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/jobs.py) and [adapter](../../../backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/opensandbox_client.py). No second provider is installed. Uncertain creation keeps the reservation until a unique owned instance can be located and its absence confirmed. Empty inventory and elapsed TTL alone cannot release it. Cases without independent proof remain quarantined for operator review.
- Phase 1C exposes the calculation only to a direct ReAct run with a pinned deployment approval and the existing authorization checks. Use a scoped `tool:skill.calculate` v1 grant plus `skill.test`. The request identity derives from the run, round and branch. The agent path is disabled in Quickstart. Phase 1D still requires full cross-process replay and rollback verification.
- Phase 2 uses [read-only snapshot resolution](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/simulation.py), a closed synthetic schema and a fresh request-local engine. Drafts require management access. Supported scenarios cover lookup, ticket proposal and handoff proposal. Query and action keys must also match the pinned agent configuration. Handoff is an application routing decision. Only one matching skill per scenario is selected. No live retrieval, external tool, business write or real handoff occurs in the scripted path. Replay by simulation UUID reads the original snapshot metadata and scoped steps.
- The UI separates package testing from definition testing and simulation from preview. It restores a request ID in the same browser session. The backend checks the initiating actor and scope on reads.

### Deployment controls

Leave both approval lists empty until the applicable gates pass. The operator supplies the private endpoint, key, digest-pinned image and approved qualification record hash through the settings in [the environment example](../../../backend/.env.example). The hash is an operator attestation. The application does not verify the evidence packet or approve the deployment automatically.

An execution approval matches `tenant`, `business`, `workspace`, `actor`, `origin`, `endpoint`, `image`, `qualification`, `skill`, `revision` and `digest`. Use `skill_test` for a draft revision. A `live_run` approval also pins `agent_id` and `agent_version`, and its revision is the published Skill version. Revoke approvals and drain jobs before changing deployments. Standard-library import screening uses the local Python inventory and must be reconciled with the pinned guest manifest during Linux qualification.

Gateway approvals match `tenant`, `business`, `workspace`, `actor`, `application` UUID, snapshot `digest`, `version` (null for draft), `profile`, `profile_version` and `max_calls` of 2. Each call path requires explicit consent and model invocation permission. The two-round ceiling does not establish billing or external transport behavior. Those checks require the controlled gateway exercise.

### Local evidence

The focused runtime, Skill, preview, SDK double and migration checks passed 123 cases on a disposable PostgreSQL database. After final deadline and step changes the focused subset passed 10 cases. The subset overlaps the earlier run. The simulation checks observed request-local SQL writes and trapped agent snapshot resolution, live runner and model binding for draft and release. They do not cover the full detector matrix. The SDK double checks success, foreign ownership, oversized output and malformed output. Frontend type checks, build, 5,330 translations across four locales, architecture checks and whitespace checks passed. The build reported a bundle-size warning. The acceptance reports remain separate.

The retained Quickstart app was recreated alone with image tag `sandbox-dev-1797748899997` and the local Node base override `node:22-bookworm-slim`. Health passed at migration `0114_sandbox_jobs`. PostgreSQL and mock-business container IDs were unchanged. Compose reported no environment drift. The requested seed and two execution switches were exported to Compose but are absent from its rendered app environment, as in the previous container.

The local smoke check observed an approval denial (403), zero sandbox jobs, a completed demo run with six replayable steps, a pagination denial (422) and an anonymous denial (401). None of the six seeded draft applications exposed a matching scenario. Quickstart therefore verified the blocked simulation and replay path only. Successful scripted handoff was exercised in the isolated draft and release tests.

## Synthetic scenario follow-up · 2026-12-20

The six Quickstart drafts enabled knowledge skills. [The revised fixture set](phase-2-business-simulation/03-technical-design.md#local-implementation-details--2026-12-20) covers this declaration without changing any application configuration. On image `sandbox-fixtures-1797760813639`, the retained Quickstart app was healthy at revision 0114. Only the app was recreated. Environment comparison and dependency container IDs remained unchanged.

A scripted knowledge simulation completed with 15 durable steps over two rounds. The result gave the synthetic seven-day return window. The mock read preceded feedback insertion, feedback consumption and the final response. Two pages under the same watermark matched the full trace. A different application received 404. The raw fixture reference was absent from step data. Run and sandbox job counts remained 13 and 0. The unapproved package request returned 403.

The focused checks passed three simulation API cases and two ReAct tool authorization cases. The gateway transport was replaced with a controlled double. Its approved path made two calls, replay added none and an insufficient budget blocked dispatch. Two Playwright tests passed using bundled Chromium and mock HTTP responses after the system Chrome attempt timed out. The test Vite server may select a free port when 5173 is occupied. Type checking, production build, Ruff, architecture, whitespace and 5,341 translation keys passed. Real OpenSandbox dispatch, real model billing and combined acceptance remain pending.

## Cross-phase test and acceptance · 2026-12-20 evening

Formal reports are now recorded for all three phases. Phase 0 has a [dated offline supplement](phase-0-opensandbox-compatibility/06-test-report-supplement-2026-12-20.md) and a [gate re-verification](phase-0-opensandbox-compatibility/07-acceptance-report.md#7-revision-re-verification); its decision remains `pending_env`. Phase 1 has a [test report](phase-1-execution-isolation/06-test-report.md) and [acceptance report](phase-1-execution-isolation/07-acceptance-report.md): local functional cases and C1–C3/C5 pass, but C4 is blocked by Phase 0. Phase 2 has a [test report](phase-2-business-simulation/06-test-report.md) and [acceptance report](phase-2-business-simulation/07-acceptance-report.md): the local scope passes A1–A4 and C1–C2 on a steps-only database with no job table and no sandbox service.

Local execution totals in this round: 12 Phase 0 offline tests, 155 focused backend tests, 291 extended-regression tests, 32 settings/availability tests, 14 steps-only simulation tests, and two Playwright tests passed. Ruff, format, architecture, whitespace, typecheck, i18n and build checks passed. One non-blocking QA defect in `qa/opensandbox/evidence.py` was fixed and the offline suite was rerun. One trusted Host regression is environment-blocked because the WorkBuddy shim hides the macOS process start identity; it is documented as E1 in the Phase 1 report and is not a Phase 1 defect.

After the owner's subsequent fixes, an independent consolidated rerun passed 482 backend tests with zero warnings; the Phase 2 steps-only suite passed 17 tests, the Phase 0 offline suite passed 12, and both Playwright tests passed again. E1 remained unchanged.

At the time of that checkpoint the final unified deployment was deferred. The owner subsequently performed the retained Quickstart smoke test recorded in the following section. No high-risk execution approval is implied by these local results.


## Report follow-up · 2026-12-20

The original test and acceptance reports remain unchanged. The following checks extend their evidence on the working tree.

| Finding | Engineering response | Evidence |
|---|---|---|
| [Phase 0 supplement D2](phase-0-opensandbox-compatibility/06-test-report-supplement-2026-12-20.md) | The existing directory guard was already present. Kept the evidence writer and exclusive receipt creation intact. | All 12 offline checks passed, including repeated attachments in `test_packet`. |
| [Phase 1 P1-UT-06 and P1-IT-03](phase-1-execution-isolation/06-test-report.md) | The cited `test_destroy_timeout` was absent from the reviewed checkout. Cancellation during the command could leave the SDK cleanup waiting without an independent deadline. Bound the stage write and cleanup separately, preserve cancellation and keep uncertain capacity reserved. | [The regression](../../../backend/tests/test_opensandbox_adapter.py) failed before the fix and passed afterwards. It blocks both the command and destruction. [The reservation test](../../../backend/tests/test_runtime_postgres.py) also races two recovery workers and rejects stale finalization. |
| [Phase 2 P2-UT-02 and P2-IT-05](phase-2-business-simulation/06-test-report.md) | A matching call name alone allowed a scripted success after a missing, failed or malformed response. Validate the complete fixture envelope before the response reaches the model or generates an effect. | Three new cases in [the simulation API tests](../../../backend/tests/test_service_application_v2_preview_api.py) reproduced the false completion. Each now returns a blocked trace, no proposed effect, no fixture result and no success answer. |
| Test output | Set the Alembic path separator explicitly and apply the asyncio marker only to asynchronous governance tests. | The earlier focused run had 93 Alembic deprecations and one synchronous-test marker warning. |

An isolated database on the local acceptance PostgreSQL container was migrated first to `0113_execution_steps`. With `sandbox_jobs` absent, 22 tests passed across the preview API, evaluation, authorization and offline adapter checks. The database was then upgraded to `0114_sandbox_jobs` for the eight-file Phase 1 focused suite. Counts from overlapping runs must not be added.

The final Phase 1 focused run passed 159 tests in 65.71 seconds without warnings. Ruff passed separately for the backend and Phase 0 tools. The architecture gate and whitespace checks passed. The retained Quickstart app was healthy on `sandbox-review-1797762252281` at revision 0114. The environment comparison found no changed keys. The PostgreSQL and mock-business containers and volumes were retained.

### Phase 2 deployment follow-up

- [L1](phase-2-business-simulation/07-acceptance-report.md#5-leftover-items) ran the deployed simulation service and gateway adapter in a separate process inside the retained app container. An isolated settings instance, a synthetic principal, a controlled gateway and a rolled-back database transaction kept live settings unchanged. Missing approval caused zero model calls. A scoped approval produced two fixture calls and 15 steps. Replay added no calls. Removing a fixture response produced a blocked result without an effect or answer. This checks the deployed service boundary and excludes real billing and the production model transport.
- [L2](phase-2-business-simulation/07-acceptance-report.md#5-leftover-items) used bundled Chromium against the retained HTTPS application with its real HTTP endpoints. An unsent preview message survived opening simulation, running the synthetic knowledge scenario, switching mode, closing and reopening. Gateway consent reset. Replay showed all 15 steps. Only one simulation submission occurred and no preview message was sent. The API smoke check also confirmed pinned pagination, foreign application denial, a 403 for an unapproved package and zero sandbox jobs.
- The Phase 0 and Phase 1 Linux gates and process-identity environment case remain open. No live provider, production system or billed model was used. This evidence does not change the signed decisions.
