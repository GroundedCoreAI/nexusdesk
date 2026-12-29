# Phase 1 · Acceptance plan

> Planned · Created 2026-12-29 · Based on G1–3, AC-1–6 and test plan 04.

## Scope and prerequisites

One acceptance owner reviews isolated test evidence after applicable tests pass. No external delivery. Production execution requires separate approval scoped to release, tenant, evidence and rollback.

| ID | Step | Pass condition | Evidence |
|---|---|---|---|
| A1 | Repeat a manual request | Same run and cursor | AC-1 / IT-01 |
| A2 | Race and restart pollers | One admission per slot | AC-2 / UT-01, IT-02 |
| A3 | Replay acceptance | No recursive task | AC-3 / IT-03 |
| A4 | Suspend then archive | No pending dispatch | AC-4 / IT-04 |
| A5 | Remove rights or change executor | No unauthorized run | AC-5 / IT-05 |
| A6 | Disable and roll back | Ordinary tasks unaffected | AC-6 / CM-01,02 |

Manual review covers schedule clarity and actionable skip reasons when the UI ships. C1 requires scope isolation and no secrets in evidence. C2 requires reversible migration and disabled behavior. C3 requires atomic dispatch and terminal decisions. Reuse IT and CM results. Require all applicable A/C and no P0/P1. Only nonblocking P2/P3 with owner and date may pass conditionally. Record owner, executor, date, SHA, conclusion, evidence and open items once. Missing evidence stays pending.
