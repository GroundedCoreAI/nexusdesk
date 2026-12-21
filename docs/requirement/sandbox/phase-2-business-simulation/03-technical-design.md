# Phase 2 · Business simulation design

> Status · Local development in progress, joint qualification pending<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-4](02-requirements.md), checkout `618862e`<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Use one Phase 1 migration and a separate resource for simulation steps. See the [task breakdown](08-implementation-breakdown.md).

> Revised · 2026-12-21 · Server integration review

Keep the preview composer separate for each draft and published target. Closing simulation or changing the scenario clears external-call consent. Test revocation with the original actor on a published simulation. Custom roles do not gain live execution rights.

## Change map

Backend paths are relative to `backend/src/agent_platform/`.

| Layer | File | Proposed change |
|---|---|---|
| Admission | `business_capabilities/customer_service/service_apps/{routes,service}.py` | Add simulation endpoint. Extract read-only snapshot resolution from preview. |
| Simulation | New `business_capabilities/customer_service/service_apps/{simulation,simulation_fixtures}.py` | Validate fixtures, filter schemas, render proposed effects, redact trace. |
| Runtime | `applications/platform_runtime/runtime_factory.py`, `core_platform/agent_runtime/engine.py` | Add a separate factory method that supplies simulated dependencies to the existing ReAct loop. |
| Mock tools | `business_capabilities/evaluation/service.py` | Extract reusable MockTools validation without changing evaluation semantics. |
| Audit and settings | `core_platform/platform_services/persistence/store.py`, `core_platform/platform_services/platform_settings/settings.py` | Reuse scoped audit, existing grants and profile limits. |
| UI | `frontend/src/features/service-apps/experience/CustomerInteractionWorkspace.tsx`, `components/RunDiagnostics.tsx`, `api.ts`, `contracts.ts`, `frontend/src/i18n/` | Separate simulation from preview, show mode, scope, response source and effects. |

## Data model

[Phase 1 T1–T4](../phase-1-execution-isolation/08-implementation-breakdown.md#1a--shared-private-steps) own the shared `0113_execution_steps` revision proposed after `0112_roles_service_merge` and the store contract. Follow any renumbering there. Phase 2 creates no migration. No job migration or OpenSandbox service required. See [shared schema](../phase-1-execution-isolation/03-technical-design.md#durable-observation-path-fr-6). Use reviewed synthetic scenarios packaged with the application code and versioned by fixture ID. The request owns all ephemeral state. Discard it on completion. Persist allowlisted round and tool facts under a server-generated simulation ID in the private step store. No live Run, job or tool ledger references. Use the section 9 reader under the simulation resource with fresh actor, application, scope and editor checks on every page. Label the shared renderer as simulation. Keep the existing scoped `audit_records` event with actor, application, snapshot digest, fixture ID, mode, status and counts. Check that request and persisted scope match before audit. Authorized gateway mode may also produce normal usage records. Never insert simulated turns in preview history, business or runtime conversations, operation ledgers or customer analytics.

## Simulation step API

`POST /service-apps/{key}/simulations` returns `simulation_id` and `steps_url` with the simulation result. Bind the ID to the initiating actor, scope, application and immutable snapshot. Keep the same identifier for a recorded blocked outcome.

`GET /service-apps/{key}/simulations/{simulation_id}/steps?after=0&limit=100` returns the [shared page envelope](../phase-1-execution-isolation/03-technical-design.md#api-contracts) with the same watermark, coverage and gap rules. Resolve the application and current run, editor and applicable draft permissions on every page. Match the initiating actor, tenant, business, workspace, application and `simulation` origin. Deny foreign IDs without revealing metadata. A Run ID or Skill request ID cannot select a different origin.

Read only persisted safe facts. Never resolve live tools, invoke models, contact OpenSandbox, append a step, create a session or change usage during replay. Render the recorded fixture and mode, even if the current draft changed. Explicitly label expired or incomplete coverage.

## Core flows

### 1. Entry and authorization

Add `POST /service-apps/{key}/simulations` alongside `/preview`. Require the existing ApplicationRun and experience editor checks plus scoped draft access where applicable. Accept only a scenario ID, draft or release selector, expected snapshot identity and `scripted` or `gateway` model mode. Use synthetic prompts bundled with the fixture. Reject free-form connections, session keys, customer identities, credentials, `allow_write`, custom mock URLs and unknown fields.

Use the same read-only draft builder or selected release lookup and agent version as preview. Resolve current actor access. Derive schemas from the intersection of enabled application skills, the effective agent binding for that capability and current permissions. Honor application-declared built-ins. Never widen access from the agent's raw tool list. A schema needs no resolved connector secret. Unsupported dependencies return an explicit blocked result.

### 2. Isolated simulation composition

    Application snapshot + fixture
      → RuntimeEngine(scripted model or approved gateway model, simulated tools)
      → synthetic lookup / proposed effect / denial
      → safe summary and scoped audit

Construct a fresh engine with empty history, synthetic context, a simulation-only step sink with transient response text and `trace_tool_arguments=False`. Keep prepared instructions consistent with the snapshot. Reuse the existing evaluation MockTools for the simulated tool set. Do not call the live factory's `for_run`, session open/send, queue, channel, memory retrieval, external knowledge service, live tool handlers or a second sandbox runtime. Never issue a real operation or proposal ID. Rolling back a SQL transaction could not recall an HTTP call.

Reuse MockTools schema validation. Add strict per-scenario matching on tool, call order where relevant and typed arguments. Require permitted synthetic resource IDs. Validate responses. For example, a synthetic order has two items at 1250 cents. A lookup returns 2500 cents. A ticket action emits a proposed ticket with a masked subject and no ticket ID. A handoff emits a proposed queue without joining it. Every calculation in this phase uses a fixture response. Real computation during a simulation is outside the approved scope. An unsupported or invalid call marks the whole simulation blocked even if the model later claims success.

### 3. Result and UI

Return simulation ID, snapshot identity, model mode, outcome, reply, and a list of tool names with `simulated_read`, `would_write`, `would_handoff` or `blocked` plus safe reason codes. Render proposals outside the model response. Suppress claims of completed operations on blocked or proposed actions with a deterministic status banner. No confirmation or replay-to-live action. Keep simulation state separate from live runs, clear it on scope change and discard late responses from earlier modes.

### 4. Zero-effect integration probes (P1-3)

Install fail-on-call spies **before** draft or release resolution. Run through the HTTP boundary and wait for all spawned tasks, including error handling and cancellation. Record attempted calls independently so caught exceptions cannot hide violations.

| Boundary | Assertion |
|---|---|
| Session open/send, live factory, built-ins, HTTP handlers, connectors, credential resolution, retrieval, memory, channels, handoff, queue, EventBus and sandbox client | Zero calls. No live handler can be registered or resolved by the simulation. |
| LangGraph and persistence | No persistent checkpointer. Trap checkpoint writes, ledger operations, outbox, job enqueue and all business DML, including updates, deletes and rolled-back writes. Compare scoped records before and after in separate committed reads. |
| Allowed activity | Only scope, permission, schema and snapshot reads plus scoped redacted audit and the current simulation’s exact stream and step records. Check ownership and allowed fields on every diagnostic write. Block writes to all other streams. Explicit gateway mode additionally permits the authorized model transport and its usage records. Scripted mode permits zero model calls. |

Run both selectors and modes across normal, blocked, missing fixture, invalid arguments, exception, timeout and cancellation paths. Test the probes with a controlled mock violation. A nonzero forbidden counter fails acceptance even if no row survives. Compare changed records as well as totals so equal-size updates cannot pass.

## Configuration

FR-4 permissions are enforced on the server. Existing `preview_write_enabled` and `allow_write` have no authority in this endpoint. Revoking access must prevent further dispatch. Existing live preview remains available under its current rules.

## Model path

`RuntimeFactory.evaluation` currently calls `bound_model`. Reuse the injection pattern with an explicit scripted model by default. A fixture drives predetermined tool calls and responses. Label it as a workflow rehearsal that cannot assess model quality.

Optional gateway mode requires operator opt-in, a policy-approved scoped profile and version, budget and a clear notice that sanitized instructions and synthetic data leave the application and may incur cost. Refuse mismatched tenant or unreviewed prompt content. Use the existing Model Gateway and its usage accounting. Do not silently reuse a default tenant or real customer history. Send only permitted schemas. Never inject production connector credentials. An unavailable profile returns a stable error.

## Test summary

| Layer | Coverage |
|---|---|
| Unit | Permissions, mode selection, fixtures, effect summaries |
| Integration | Gateway spy, live-handler tripwires, business table deltas and scoped audit |
| Regression | Existing debug preview, evaluation, access denial, history separation |

## Rollout and rollback

Verify scripted mode first for a test workspace and separately verify gateway mode with a controlled gateway fixture. Revoke simulation grants, cancel in-flight work, clear client state and roll back the release. Preserve preview, audit and shared step tables on rollback.

## Development sequence revision · 2026-12-20

Implement against controlled doubles before joint testing under the [updated sequence](../README.md#development-sequence-update--2026-12-20). The Phase 0 gate applies before live SDK execution. No fixture or local test authorizes real workloads.

## Local implementation details · 2026-12-20

The initial Quickstart applications only enabled declarative knowledge skills. Include a synthetic knowledge lookup to exercise their existing built-in declaration. It does not query a knowledge base. The selected application and agent version must still resolve. Application-declared knowledge follows the same binding rule as preview. Enabled HTTP actions and queries additionally require the pinned agent tool name. Handoff is an application route.

| Fixture | Existing permission | Synthetic result |
|---|---|---|
| `knowledge-v1` | `knowledge.read` | Return window of seven days for DEMO-FAQ-001 |
| `lookup-v1` | `ticket.read` | Two line items worth 1,250 cents each and a fixed total of 2,500 cents |
| `ticket-v1` | `ticket.manage` | Proposed masked subject without a ticket ID |
| `handoff-v1` | `handoff.manage` | Proposed DEMO-QUEUE without membership |

[Reviewed fixtures](../../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/simulation_fixtures.py) each supply exactly one tool and a closed argument schema. Results are returned to the operator. Diagnostic steps omit the payload. The scripted UI renders the localized answer by scenario. Gateway mode rechecks the configured approval before each non-streaming invocation and awaits it in the requesting task. The replay endpoint checks the original actor, application, scope, draft permission when applicable and the current scenario permission.
