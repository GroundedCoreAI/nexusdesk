# Phase 2 · Business simulation goals

> Status · Architecture approved, implementation pending<br>
> Created · 2026-12-19<br>
> Basis · [Roadmap](../README.md) and the service application preview and evaluation flows<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Identify the diagnostic dependency and its measurable outcome. See the [task breakdown](08-implementation-breakdown.md).

## Problems

### Live preview has legitimate side effects

The existing preview sends a message through a real debug session. Removing write skills does not remove model, read, queue or conversation activity. Operators need a separate mode that can explain a proposed ticket without creating it.

### Evaluation and application scope differ

Evaluation supplies mock responses to an agent. An application can expose fewer capabilities than its agent. A rehearsal must respect the selected release and current operator grants.

## Business goals

| ID | Outcome |
|---|---|
| G1 | Operators can rehearse an application draft or release using entirely synthetic fixtures. |
| G2 | Reads stay synthetic and proposed writes have zero business effects. |
| G3 | Operators can tell what was simulated, what was blocked and whether a model was actually called. |

## Success measures

| Measure | Baseline | Target |
|---|---|---|
| Rehearsal effects | Current preview persists debug history | Zero forbidden calls, attempted writes or committed changes from snapshot lookup through asynchronous completion. |
| Model calls | Evaluation binds a configured model | Zero remote model calls by default. Explicit gateway mode accounts for authorized usage. |
| Reopened simulation | Live preview history is separate | Authorized operators can inspect simulated rounds and effects from saved diagnostics with no new calls, usage or live history. |

## Scope

Include single-turn ReAct, synthetic scenarios, scoped draft/version selection, mock reads, proposed writes and durable scoped diagnostic steps. Exclude production data replay, customer uploads, dynamic code, actual approvals, persistent simulated sessions, Codex and automated promotion.

## Risks and constraints

Synthetic success proves neither connectivity nor live business success. Use a distinct endpoint and mode indicator. Never transfer simulation output into a customer session. Phase 2 reuses existing MockTools and the [Phase 1 shared step store](../phase-1-execution-isolation/08-implementation-breakdown.md#1a--shared-private-steps). Fixture development can begin independently. It requires no second isolation service and can run without OpenSandbox.
