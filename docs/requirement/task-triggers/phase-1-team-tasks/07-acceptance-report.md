# Phase 1 · Backend self-check

> Backend slice only · 2026-12-29 · Based on 05 and [test evidence](06-test-report.md) · Base 790050c with uncommitted changes.

## Functional decisions

| ID | Result | Evidence |
|---|---|---|
| A1 | Pass | IT-01 manual deduplication and unchanged cursor |
| A2 | Pass for simulated time and competing pollers | UT-01, IT-02 |
| A3 | Pass | IT-03 root-only acceptance |
| A4 | Pass | IT-04 pending cancellation and revision control |
| A5 | Pass for exercised denials | IT-05 |
| A6 | Pass for switches and disposable database rollback | CM-01, CM-02 |

## Manual checks and hard gates

C1 owner and workspace isolation passed IT-05. Worker logs use occurrence IDs and error types. C2 empty-database migration and default-off behavior passed CM-01 and CM-02. C3 partial admission rollback and terminal decisions passed IT-02 and IT-05. No UI judgment was made.

## Record

| Owner / executor | Date | Target | Conclusion | Remaining work |
|---|---|---|---|---|
| Codex developer self-check | 2026-12-29 | Working tree on 790050c | Tested backend slice passed. Product acceptance pending | UI review and real restricted executor validation before rollout |

No P0 or P1 was observed in tested paths. This is not approval for unattended production execution. Keep both switches off pending independent review of the target version, scope, evidence and rollback conditions.
