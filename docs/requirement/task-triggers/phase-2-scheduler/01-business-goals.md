# Scheduler deployment goals

> Phase 2 · Approved scope T1–T8 · Created 2026-12-29 · Based on phase 1 and Knowledge Worker deployment.

## Problem and goals

The API starts plan polling even with external workers. Restarting the API interrupts dispatch and no heartbeat reports this.

| Goal | Baseline | Target |
|---|---|---|
| G1 Simple experience deployment | Embedded task | Demo and Quickstart need no extra container |
| G2 Independent production scheduling | Every API polls | Only dedicated worker processes poll |
| G3 Reliable operations | No scheduler health | Detect stalled scans and retain at-most-one admission per occurrence |

## Scope and risks

Keep PostgreSQL, existing task permissions, event capture and runtime execution. Defer cron, intervals, new event types, UI and long-running leases. Avoid a disabled restart loop, secret leakage, lock inversion and stale configuration fingerprints.
