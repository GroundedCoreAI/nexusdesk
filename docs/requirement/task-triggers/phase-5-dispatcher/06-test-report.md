# Phase 5 · Test report

> Passed locally · 2026-12-29 · Codex · integration 790050c plus working tree · Based on 04.

Python 3.12, isolated PostgreSQL, synthetic runtime enqueue in the plan lifecycle test. From backend with test database configured, run

```bash
uv run pytest -q tests/test_{scheduler_wakeup,scheduler_worker,task_automation,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py --tb=short -ra
```

140 passed in 50.48s. One Alembic path_separator deprecation warning in test_topologies. Ruff lint, formatting of 24 changed Python files, architecture, backend localization and git diff checks passed.

| Case | Evidence | Result |
|---|---|---|
| P5-IT-01 | test_plan_lifecycle captured manual, schedule and accepted requests and matched IDs to history | Pass, three distinct conversation IDs |
| P5-IT-02 | test_plan_lifecycle changed team revision and disabled owner, exercised overlap and daily quota | Pass, blocked with pause or skipped as expected |
| P5-IT-03 | test_plan_lifecycle removed conversation ID from receipt after insert, then simulated capacity failure | Pass, no partial task or extra run, original ID admitted on third attempt |
| P5-CM-01 | test_topologies, scheduler wakeup suite and competing polls in test_plan_lifecycle | Pass, both modes and disabled gate preserved |

No production traffic, live model or UI testing.
