# Phase 4 · Test plan

> Created 2026-12-29 · Based on FR-1–4.

Use real PostgreSQL in a disposable database and synthetic fixtures. Model enqueue stays mocked.

| ID | Case | Expected | Trace |
|---|---|---|---|
| P4-UT-01 | Stop, hint during scan and idle wait | No lost wakeup or dangling handler | FR-3,4 |
| P4-IT-01 | Plan edits, manual, acceptance and rollback | Empty hint after commit, none on rollback | AC-1 |
| P4-IT-02 | Minimum due and retry times, pending backlog | Accurate bounded waits, contention backoff | AC-2 |
| P4-IT-03 | Connection termination, missing hint | Resubscription and fallback scan | AC-3 |
| P4-CM-01 | Topologies, ownership, replay, settings and Compose | Existing safety checks pass | AC-4 |

Regress earlier task and deployment contracts. Require applicable checks and no P0 data loss or leakage or P1 incorrect work. Record P2/P3 with owner and deadline.
