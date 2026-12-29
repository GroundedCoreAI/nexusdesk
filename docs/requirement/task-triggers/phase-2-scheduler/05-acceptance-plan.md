# Scheduler acceptance

> Phase 2 · Created 2026-12-29 · Based on AC-1–4 and 04.

One acceptance owner reviews the isolated test evidence. No production activation or external delivery.

| ID | Step and criterion | Trace |
|---|---|---|
| A1 | Select embedded mode and check loop ownership | AC-1 / UT-01 |
| A2 | Start dedicated worker with both switch states and stop cleanly | AC-2 / IT-01 |
| A3 | Check roles, stale scans, bounds and fingerprints | AC-3 / UT-02, IT-03 |
| A4 | Race claims and force rollback without duplicate work | AC-4 / IT-02 |

C1 preserve scoped ownership and no secrets. C2 verify switches, deployment and rollback. C3 verify atomic admission. Reuse CM and IT evidence. Inspect rendered deployment manually. Require applicable A/C evidence and zero P0/P1. Missing evidence stays pending. Record owner, executor, date, SHA, conclusion and outstanding items once. Production routing requires independent approval for target build and scope.
