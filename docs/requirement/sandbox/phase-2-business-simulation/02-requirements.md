# Phase 2 · Business simulation requirements

> Status · Architecture approved, implementation pending<br>
> Created · 2026-12-19<br>
> Basis · [G1–G3](01-business-goals.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Scope simulation step reads by application and original actor. See the [task breakdown](08-implementation-breakdown.md).

## User stories

- US-1 (G1) An editor wants to rehearse a draft or published workflow with a synthetic order.
- US-2 (G2) An operator wants to inspect a proposed ticket or handoff with no customer contact.
- US-3 (G3) A reviewer wants to distinguish scripted replay, real model reasoning and live preview.

## Functional requirements

### FR-1 · Separate admission (US-1)

| Item | Contract |
|---|---|
| Trigger | Explicit simulation in the application experience workspace |
| Input | Scoped application, version or draft, fixture identifier and model mode |
| Output | Immutable snapshot identity and effective simulated tool list |
| Execution | Check run and editor access, current resource permissions and release intersection. |
| Failure | Reject unknown scope, unsupported engine, stale version and live-only fields. |

### FR-2 · Effect-free tools (US-2)

| Item | Contract |
|---|---|
| Trigger | A simulated tool call |
| Input | Allowed schema, bounded parameters, synthetic fixture |
| Output | Simulated read, proposed action, or blocked reason |
| Execution | Reuse evaluation MockTools with synthetic fixtures. Record proposed writes without obtaining a real confirmation handle. |
| Failure | Missing fixture, unsupported operation or invalid parameters produce a blocked trace. No live fallback. Tripwires must cover snapshot resolution, built-ins, checkpoints, event publishing and asynchronous completion. |

### FR-3 · Model and evidence (US-3)

| Item | Contract |
|---|---|
| Trigger | Simulation submission, completion and later inspection |
| Input | Default scripted sequence or explicitly approved model profile |
| Output | Clearly labeled model mode, response, proposed effects, simulation ID, scoped steps URL, safe trace and audit metadata |
| Execution | Single turn with isolated history. Persist safe per-round and mock tool steps in an isolated simulation stream. Reauthorize each page against the original actor, application and scope. Replay without execution, recovery or additional usage. Use Model Gateway only after explicit opt-in and policy checks. |
| Failure | No profile, budget or scope means no gateway invocation. Never switch modes automatically. |

### FR-4 · Configuration and rollback (US-1, US-3)

| Control | Level | Default | Effect |
|---|---|---|---|
| Application access | Resource | Deny without grant | Require scoped run and editor permissions for simulations. |
| Model profile | Scoped request | Scripted | Require explicit consent, profile authorization and budget for gateway use. |

## Nonfunctional requirements

Do not mix scenarios, tenants, workspaces or live conversation identifiers. Apply existing time, round and payload bounds. Use localized labels. Keep the existing preview and evaluation contracts intact.

## Acceptance criteria

| ID | Scenario | Expected |
|---|---|---|
| AC-1 | Select a draft or version and a narrower release than the agent | Only permitted capabilities appear. Wrong scope is denied. |
| AC-2 | Run synthetic lookup, proposed ticket, handoff and missing fixture | Accurate trace, zero forbidden calls, zero attempted writes and no committed changes to business state on all paths. |
| AC-3 | Run scripted and authorized gateway modes | Reopen a correctly labeled trace by application and simulation ID. Deny foreign or revoked access. Zero external calls by default and accounted explicit model use only. |
| AC-4 | Revoke access and return to existing preview | Independent modes, no history transfer and unchanged legacy behavior. |
