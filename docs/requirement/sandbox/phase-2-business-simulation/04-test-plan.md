# Phase 2 · Business simulation tests

> Status · Planned, unexecuted<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-4 and AC-1–AC-4](02-requirements.md), [design](03-technical-design.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Test the shared schema in isolation and reauthorize paginated simulation reads. See the [task breakdown](08-implementation-breakdown.md).

## 1. Scope and principles

Assert both visible results and absence of business activity. Instrument forbidden dependencies to fail on first call. Compare committed rows before and after each scenario. Cover missing and active grants, unavailable dependencies and rolled-back releases. Use a fake clock for deadlines. Assert the fixture-only path never calls OpenSandbox.

## 2. Environments and fixtures

| Environment | Purpose |
|---|---|
| Unit | Scripted model, mock tool schemas, fake gateway and restricted application |
| Disposable PostgreSQL | Database upgraded through the shared steps revision with no job tables. Two tenants and sibling workspaces, agent with extra tools, draft and published application |
| Browser | Localized operator workspace and separate live preview with synthetic fixtures |

## 3. Unit cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P2-UT-01 | Extra agent capability, foreign release, unsupported engine or live-only request field | Denied or filtered before execution. | FR-1, AC-1 |
| P2-UT-02 | Wrong synthetic ID, invalid tool arguments, missing response or false model success | Blocked outcome with no handler lookup. | FR-2, AC-2 |
| P2-UT-03 | Missing model permission, profile, budget or opt-in | No outbound call or silent fallback. | FR-3, AC-3 |
| P2-UT-04 | Change mode or scope during a request | Discard stale reply and clear session state. | FR-4, AC-4 |

## 4. Integration cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P2-IT-01 | Compare draft and release, then revoke access | Correct snapshot and narrower schema. Revoked access denied. | FR-1, AC-1 |
| P2-IT-02 | Run order lookup, ticket proposal, handoff, blocked tool and timeout | Correct synthetic 2500-cent lookup, proposal labels and blocked results. Zero live calls, jobs or customer writes. | FR-2, AC-2 |
| P2-IT-03 | Run offline then approved gateway fixture | Zero model egress offline. Only permitted gateway requests and matching usage in gateway mode. | FR-3, AC-3 |
| P2-IT-04 | Vary simulation permissions and preview writes independently, including a mixed-mode browser session | Simulation never writes business state. Legacy preview and evaluation retain prior behavior. | FR-4, AC-4 |
| P2-IT-05 | Install probes before snapshot resolution. Run draft and release with both modes, success, denial, missing fixtures, invalid calls, errors, cancellation and timeout. Drain all async work. | Zero forbidden attempts through built-ins, HTTP, sessions, memory, retrieval, jobs, notifications, OpenSandbox, EventBus or checkpoints. Only approved gateway usage, scoped audit and this simulation’s redacted steps are allowed. A seeded fake violation must trip the detector. | FR-1, FR-2, FR-3, AC-1, AC-2, AC-3 |
| P2-IT-06 | Reopen both modes via `GET /service-apps/{key}/simulations/{simulation_id}/steps` with only the shared migration. Test cross-origin UUID collisions, foreign actors and revocation between pages. | Only the authorized simulation within the watermark. Mark gaps. No model, tool or provider call, extra usage, diagnostic write, live Run, job, secret or business effect on replay. | FR-2, FR-3, AC-2, AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
|---|---|---|---|
| P2-CM-01 | Compare attempted DML and committed row contents for business tables, session history, operation ledger, queues, outbox, checkpoints and audit | Only this simulation’s scoped audit, typed steps and permitted model accounting differ. | FR-2, FR-3, AC-2, AC-3 |
| P2-CM-02 | Inspect traces, generated schemas and browser history across scopes | No raw arguments, credentials, customer data or transferred sessions. | FR-1, FR-3, AC-1, AC-3 |
| P2-CM-03 | Grant and revocation matrix with the Phase 1 step tables, no job tables and no OpenSandbox service | UI and server agree, no silent live route or sandbox job schema dependency. | FR-4, AC-4 |

## 6. Regression scope

Include `backend/tests/test_service_application_v2_preview_api.py` and `backend/tests/test_platform_postgres.py::test_evaluation_never_executes_live_business_tools`. Exercise scoped access, localized interaction workspace, release selector and preview history.

## 7. Severity and exit

P0 covers live business effects, unauthorized egress or data exposure. P1 covers wrong permissions, simulated success, configuration or mode confusion. Resolve and retest both. Record P2 usability and P3 copy issues with owner and date. Require all applicable cases and regression checks green, unchanged behavior when off and no open P0/P1. Capacity, latency, CI provenance and historical samples are outside acceptance.
