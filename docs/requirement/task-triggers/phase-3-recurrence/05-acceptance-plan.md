# Phase 3 · Acceptance

> Created 2026-12-29 · Based on 02 and 04.

One owner reviews isolated verification after focused tests. No unaudited production actions.

| ID | Step and pass criterion | Trace |
|---|---|---|
| A1 | Advance a delayed interval without drift | AC-1 / UT-01, IT-01 |
| A2 | Compare local calendars to UTC expectations | AC-2 / UT-02 |
| A3 | Submit malformed plans and verify rejection | AC-3 / UT-03, IT-01 |
| A4 | Race polls and run manually without changing cadence | AC-4 / IT-01, CM-01 |

C1 preserve tenant, owner and executor gates. C2 preserve transactional occurrence uniqueness. C3 both worker modes accept the same JSON without schema changes. Review API examples manually. Require all applicable A/C evidence, no P0/P1 and a single record of owner, executor, date, SHA, conclusion and open items. Production activation stays separate.
