# Phase 1 · Backend test report

> Executed by Codex on 2026-12-29 · Local changes on 790050c · Based on 04 and AC-1–6.

## Scope and environment

Linux, Python 3.12, Docker Compose PostgreSQL 17 with pgvector, disposable migrated database, HTTPX ASGI client. The lifecycle test overrides the authenticated principal, worker health diagnostics and engine enqueue. It exercises real scoped membership lookup, transactions, task submission, delivery decisions and runtime fixture rows. No model or external delivery was used.

## Results

| ID | Evidence in backend/tests/test_task_automation.py unless specified | Result |
|---|---|---|
| P1-UT-01 | test_civil_schedule and six test_invalid_schedule cases | Pass |
| P1-IT-01 | test_plan_lifecycle, preview and concurrent POST of the same UUID | Pass |
| P1-IT-02 | Same test, concurrent polling, expired one-off, capacity rollback and retry | Pass |
| P1-IT-03 | Same test, approve, accept, replay and accept automated output | Pass |
| P1-IT-04 | Same test, pause, stale PUT, enable, replace and archive | Pass |
| P1-IT-05 | Same test, foreign owner and workspace, overlap, daily cap, changed team and disabled user | Pass |
| P1-CM-01 | Alembic upgrade head, downgrade -1, upgrade head, current on empty test tables | Pass, 0122_task_plans |
| P1-CM-02 | Switches, empty allowlist, team and settings suites, manual review of error logs | Pass for tested paths |

## Regression and local output

```text
uv run pytest -q tests/test_task_automation.py tests/test_team_dispatch.py tests/test_platform_settings.py --tb=short
28 passed in 16.61s
uv run ruff check src tests migrations/versions/0122_task_plans.py
All checks passed!
10 files already formatted
architecture gate passed
Backend localization checks passed
```

## Defects and remaining coverage

A missing team description in the test fixture was corrected before rerun. Full source format check flags 26 untouched files. Changed Python files passed separately. Full CI, live engine execution, UI, automatic delivery and production approval are outside this run.
