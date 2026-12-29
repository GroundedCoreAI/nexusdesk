# Dual scheduler test report

> Executed by Codex on 2026-12-29 · Working tree based on 790050c · Based on 04 and AC-1–4.

## Scope and environment

Linux, Python 3.12, Docker Compose v2 and PostgreSQL 17 with pgvector. Migration fixtures create isolated databases. Tests exercise actual API lifespans and scheduler subprocesses. Team dispatch fixtures use synthetic owners and replace model enqueue and executor diagnostics. No external delivery or real model calls.

## Results

| ID | Evidence in backend/tests | Outcome |
|---|---|---|
| P2-UT-01 | test_scheduler_worker.py test_ownership and test_stop_interrupts_idle | Pass. Four ownership combinations and immediate idle shutdown |
| P2-UT-02 | test_bounds and test_stable_fingerprint | Pass. Bounds and scheduler-only config changes |
| P2-IT-01 | test_topologies | Pass. Disabled standby, health command, no production API loop, SIGTERM, independent claim while API is down, unauthorized owner blocked and plan paused, embedded lifespan resumed scanning |
| P2-IT-02 | test_task_automation.py test_plan_lifecycle | Pass. Locked team skipped, concurrent pollers admitted once, capacity failure rolled back and retried, personal metrics isolated |
| P2-IT-03 | test_topologies | Pass. Stale scan detected with a current process heartbeat, followed by fresh embedded progress |
| P2-CM-01 | test_deployment.py, test_agent_execution_phase4_deployment.py, Compose and static checks | Pass for configuration and topology. No execution volume or public service port on scheduler |

## Regression and local evidence

From backend with TEST_DATABASE_URL set in an isolated environment file, ran the following focused suite.

```sh
uv run pytest -q tests/test_{scheduler_worker,task_automation,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py --tb=short -ra
```

Result was 95 passed, 1 warning in 47.65s. Alembic warned about legacy path separator fallback. Ruff lint, all 19 changed Python files' formatting, architecture, backend localization and whitespace checks passed. Shell syntax checks passed for nexusdesk and scripts/deploy-production.sh. Docker Compose config validated Demo, Quickstart and Production. Quickstart overrides were checked in rendered JSON.

## Defects and remaining coverage

No unresolved P0 or P1 observed in the scope exercised. Full source formatting still flags 25 untouched files. Quickstart Compose was dry-run only because about 2 GiB remained for multiple uncached image build stages. Native PowerShell and ShellCheck were unavailable. The PowerShell service list was checked statically. Full CI, real image rollout and production model invocation were not run.
