# T9 · Recurrence verification

> Executed 2026-12-29 by Codex · Working tree on 790050c · Based on 04 and AC-1–4.

## Environment and scope

Linux, Python 3.12, PostgreSQL 17 with pgvector in Docker Compose, disposable migrated databases, FastAPI ASGI client, synthetic identities. Tests replace model enqueue and executor diagnostics. No live model invocation or production changes.

## Results

| ID | Evidence | Outcome |
|---|---|---|
| P3-UT-01 | test_recurrence.py interval phase and repeated local hour | Pass |
| P3-UT-02 | test_recurrence.py working days, named ranges, steps, Sunday aliases, date union, 2100 leap exception, DST | Pass |
| P3-UT-03 | test_recurrence.py invalid cron, interval and conflicting fields | Pass |
| P3-IT-01 | test_task_automation.py test_plan_lifecycle and _recurrence | Pass. Invalid create and preview returned 422, enabled schedules stored UTC cursors, two pollers produced one task, manual execution preserved cadence and resume reset interval |
| P3-CM-01 | test_scheduler_worker.py and focused regressions | Pass. Both topologies verified, prior rules retained, head 0122_task_plans |

## Regression and execution evidence

From backend with TEST_DATABASE_URL supplied by a private test environment file:

```sh
uv run pytest -q tests/test_{recurrence,scheduler_worker,task_automation,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py --tb=short -ra
```

137 passed in 36.88s. Ruff lint, 21 changed Python files' formatting, architecture, localization and whitespace checks passed.

An independent UTC minute enumeration compared the next three slots of `*/15 0-4 * * *` against 700 starting instants across New York (2026-03-08 and 2026-11-01), Lord Howe (2026-04-05 and 2026-10-04) and Shanghai (2026-03-08). Every comparison matched. This was an additional local check outside pytest.

## Corrections and remaining risks

Wildcard day steps now respect weekday filters and named weekend ranges end on Sunday. Legacy plans omit unused new keys for compatibility. Older processes cannot read new schedule kinds. Deploy both API and pollers together. Frequency is subject to the existing quota and overlap policy. Full CI, UI and live deployment are outside this run.
