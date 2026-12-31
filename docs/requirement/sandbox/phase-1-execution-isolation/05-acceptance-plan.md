# Phase 1 · Execution isolation acceptance

> Status · Phase 1A implemented locally. Phase 1B onward and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [G1–G4](01-business-goals.md), [AC-1–AC-6](02-requirements.md), [test plan](04-test-plan.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Make database-only ReAct replay a mandatory acceptance condition.<br>
> Revised · 2026-12-19 · Bind the approved configuration and concurrent polling evidence to acceptance. See the [task breakdown](08-implementation-breakdown.md).
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## 1. Scope and responsibility

One acceptance owner may execute the checks. Record scope, target SHA, environment, setup, actual outcome and linked evidence. Acceptance covers controlled fixtures only. Untrusted multi-tenant execution requires separate security and operations authorization with SHA, tenant list, batch, evidence and revocation criteria. Keep it off in its absence.

## 2. Environment and prerequisites

Check the [Phase 0 decision](../phase-0-opensandbox-compatibility/05-acceptance-plan.md) against the exact component pins before product integration. Use the disposable database, fixture object store and isolated OpenSandbox server on dedicated Linux in the test plan. Require green applicable tests and no open P0/P1. Reuse test evidence.

## 3. Functional checks

| ID | Step | Pass condition | Evidence |
|---|---|---|---|
| A1 / AC-1 | Run the scoped fixture and replace its bytes | 2500 cents for the pinned fixture only. | P1-IT-01, P1-UT-01, P1-IT-08 |
| A2 / AC-2 | Verify enforced limits then remove capability | Real isolation verified and unavailable profile refused. | P1-IT-02, P1-UT-02, P1-UT-07, P1-CM-04 |
| A3 / AC-3 | Lose a create response, cancel, repeat and race status polls after restart | One recovery claim per due round, no replay, correct capacity hold and narrow pause. Recovery requires evidence of absence. | P1-IT-03, P1-UT-03, P1-UT-06, P1-IT-06, P1-IT-07, P1-IT-08 |
| A4 / AC-4 | Invoke and revoke | Only valid pinned calls within deadline return data. | P1-IT-04, P1-UT-04, P1-UT-07, P1-IT-08 |
| A5 / AC-5 | Revoke execution grants and roll back | Unsupported backends fail closed. Existing routes and public contracts remain independent of the SDK. | P1-IT-05, P1-CM-03, P1-UT-05 |
| A6 / AC-6 | Reopen the two-round fixture from PostgreSQL with no live stream. Check standalone Skill steps separately. Repeat with failures and retention gaps. | Trace agrees with actual calls and metrics. Gaps visible without side effects or leakage. | P1-IT-09, P1-IT-10, P1-IT-11 |

## 4. Manual checks

- A1 · Confirm the author can distinguish a definition test from package execution.
- A3 · Confirm an operator can identify the affected job and quarantine without reading raw output.

## 5. Hard gates

| ID | Check | Pass condition and evidence |
|---|---|---|
| C1 | Scope and secrets | No foreign read, execution, cancellation or canary exposure. P1-CM-02 and P1-IT-02. |
| C2 | Fail closed and recovery | No local fallback or unaccounted running container. P1-UT-02, P1-IT-03 and P1-CM-03. |
| C3 | Data and rollback | Migration and retained evidence intact, no false release pass. P1-CM-01, P1-IT-01 and P1-IT-05. |
| C4 | Pilot before product integration | Reuse Phase 0 A1–A3 and C1–C3. The SDK-only portion of P1-IT-06 must record actual lookup support, dropped-response recovery and the no-filter fallback. Require at least one proven authoritative resolution path. P1-CM-04 requires Linux egress evidence. Repeat P1-IT-06 with the application and verify bounded recovery in P1-IT-07 during product acceptance. |
| C5 | Replay integrity | Mandatory. P1-IT-09 must reconstruct the full retained fixture from PostgreSQL alone after browser closure. Attach a redacted step comparison, database assertions and zero replay call and billing deltas. Missing steps or links fail C5. P1-IT-11 must also show the authorized standalone Skill steps without triggering recovery. P1-IT-10 and P1-IT-11 separately prove gap handling, privacy, scoped access and SSE compatibility. |

Capture the P1-IT-08 lifecycle timing breakdown for calibration. No numerical latency gate. A future Kata deployment needs its own network evidence. Desktop checks cannot substitute for Linux.

## 6. Decision and single record

Pass requires evidence for every applicable A/C and zero open P0/P1. Conditional acceptance covers only non-gate P2/P3 with owner and date. Failed gates require correction and retest. Missing required environments are pending_env. Never count skips as passes. No performance or production activation gate.

| Owner | Executor | Date | SHA | Decision | Evidence and remaining work |
|---|---|---|---|---|---|
| TBD | May be owner | TBD | TBD | Pending | TBD |
