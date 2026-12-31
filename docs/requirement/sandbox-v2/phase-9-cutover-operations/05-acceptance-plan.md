# Sandbox v2 · Phase 9 · Rehearse remote-only cutover and rollback — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2, 5, 6 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess remote-only deployment rehearsal, rollback record and scope-specific release recommendation. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 6](../phase-6-interactive-development/05-acceptance-plan.md).

Environment · Isolated production-like Linux pair, retained test data, previous qualified release and blocked remote endpoint. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Inspect both deployment images and disconnect OpenSandbox during a Run | No app-side Codex binary or spawn, unrelated ReAct remains available | AC-1 | P9-IT-01 |
| A2 | Roll forward and back with an active task and an unconfirmed destroy | No duplicate side effect, no lost record and a disabled route if no qualified release exists | AC-2 | P9-IT-02 |
| A3 | Exercise a controlled batch, revoke it, run reviewed offline calculation, simulation and replay | Only scoped attempts dispatch. Calculation contract preserved, no new simulation or replay calls | AC-3 | P9-IT-03 |

## 4. Manual check

A2 · Confirm the recovery view distinguishes frozen old attempts from new admissions and names the original deployment without revealing private handles.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Prove host process inventory, applied resource and egress limits, independent rollback, historical reads and no wider grants after upgrade | P9-CM-01 |
| C2 | Freeze new attempts, drain or quarantine residual work and revoke temporary authority. Restore only an approved remote combination. With no compatible release, keep Codex disabled and maintain the original cleanup path. Never reverse migrations automatically. | P9-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
