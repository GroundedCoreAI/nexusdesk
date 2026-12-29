# Phase 4 · Scheduler wakeup verification

> Executed 2026-12-29 by Codex · Working tree on 790050c · Based on AC-1–4 and test plan 04.

## Scope and environment

Linux, Python 3.12, PostgreSQL 17 in Docker Compose. Isolated migrated databases, separate asyncpg listener and SQLAlchemy transactions, real API lifespans and standalone scheduler subprocess. Test identities and mocked model enqueue only.

| ID | Test evidence under backend/tests | Result |
|---|---|---|
| P4-UT-01 | test_scheduler_wakeup.py test_hint_during_scan_and_shutdown, test_listener_failure_keeps_polling | Pass. Coalesced hints during scans, interruptible stop and listener errors |
| P4-IT-01 | test_transactional_wakeups and test_task_automation.py test_plan_lifecycle | Pass. Committed writes and acceptance send empty hints. Rollback and replay silent |
| P4-IT-02 | test_transactional_wakeups and test_scheduler_worker.py test_topologies | Pass. Minimum delay, locked backlog cooldown, deadline and standalone retry. A one-second retry ran after its deadline within the test's eight-second window despite a 60-second fallback |
| P4-IT-03 | test_transactional_wakeups | Pass. Terminated real listener restored subscription. Direct insertion without a hint reached the fallback. Shutdown removed the handler and left the shared connection open |
| P4-CM-01 | Scheduler, recurrence, team, deployment, monitoring, dashboard and settings regressions | Pass for exercised modes and configuration |

## Local evidence

From backend with TEST_DATABASE_URL provided by a private environment file:

```sh
uv run pytest -q tests/test_{scheduler_wakeup,scheduler_worker,task_automation,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py --tb=short -ra
```

140 passed in 48.55s. Ruff lint, formatting of 23 changed Python files, architecture, localization and whitespace checks passed. Docker Compose config validated Demo, Quickstart and Production. Quickstart was dry-run only given limited disk space.

## Residual coverage

No blocking defect observed. Full CI, image builds and live model calls were not run. Production requires a PostgreSQL connection compatible with persistent LISTEN subscriptions for immediate hints. A transaction pool can delay handling until the next recovery scan.
