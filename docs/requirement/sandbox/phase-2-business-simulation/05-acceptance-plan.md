# Phase 2 · Business simulation acceptance

> Status · Planned, no acceptance decision<br>
> Created · 2026-12-19<br>
> Basis · [G1–G3](01-business-goals.md), [AC-1–AC-4](02-requirements.md), [test plan](04-test-plan.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Make evidence for simulation-only reads and migration reuse explicit. See the [task breakdown](08-implementation-breakdown.md).

## 1. Scope and responsibility

One acceptance owner can run the checks. Record setup, environment, date, target SHA, actual outcomes and evidence. This covers synthetic ReAct simulation only. No approval for production actions, untrusted execution or production engine routing follows. Those require separate security and operations approval with SHA, tenant scope, batch, evidence and revocation criteria.

## 2. Environment and prerequisites

Use isolated test scopes, synthetic fixtures and the controlled gateway from the test plan. Use a disposable database upgraded through the Phase 1 steps revision. Leave the jobs revision unapplied and OpenSandbox unavailable. Never downgrade a shared environment for this check. Verify fixture-only operation. Require passing applicable tests and no open P0/P1. Reuse captured calls and database deltas.

## 3. Functional checks

| ID | Step | Pass condition | Evidence |
|---|---|---|---|
| A1 / AC-1 | Select a narrower release and change scope | Expected schemas only and no foreign access. | P2-IT-01, P2-UT-01, P2-IT-05 |
| A2 / AC-2 | Rehearse a ticket, handoff and unavailable action | Proposed or blocked with no real operation. | P2-IT-02, P2-UT-02, P2-IT-05 |
| A3 / AC-3 | Switch between scripted and gateway modes | Labels and measured calls match explicit choice. Reopen by simulation ID with no new calls or usage. Deny access after revocation between pages. | P2-IT-03, P2-UT-03, P2-IT-05, P2-IT-06 |
| A4 / AC-4 | Revoke simulation grants and return to preview | Original contracts intact with separate histories. | P2-IT-04, P2-UT-04 |

## 4. Manual checks

- A2 · Check that a proposed ticket cannot be mistaken for an issued ticket or approved in the simulation.
- A3 · Verify that the model disclosure precedes any gateway request and explains external data and cost.

## 5. Hard gates

| ID | Check | Pass condition and evidence |
|---|---|---|
| C1 | Effects and secrets | No customer writes, unexpected egress, hidden jobs or sensitive traces. Require zero forbidden calls, zero attempted writes and zero business record changes including errors and cancellation. Verify that only authorized simulation diagnostics are written and replay is read-only (P2-IT-06). Attach spy counts, detector control and committed row diffs from P2-IT-05, P2-CM-01 and P2-CM-02. |
| C2 | Scope and rollback | Authorization enforced, simulation stays separate, no fallback after revocation. P2-IT-01, P2-IT-04, P2-IT-06 and P2-CM-03 must pass with no job schema or provider dependency. |

## 6. Decision and single record

Pass requires evidence for all applicable A/C checks and zero open P0/P1. Conditional acceptance covers only non-gate P2/P3 with owner and due date. Failed gates require correction and retest. Record unavailable environments as pending_env. Skips cannot pass. No performance or production activation gate.

| Owner | Executor | Date | SHA | Decision | Evidence and remaining work |
|---|---|---|---|---|---|
| TBD | May be owner | TBD | TBD | Pending | TBD |
