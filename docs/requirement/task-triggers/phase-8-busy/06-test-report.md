# Phase 8 · Test report

> Local backend verification · 2026-12-29 · Codex · integration 790050c plus working tree · Based on 04.

Python 3.12, PostgreSQL 17, synthetic owners and agent snapshots. Worker tests use separate database connections. Direct delivery reaches the real runtime queue. The tests simulate completion without calling a model.

From backend with the migrated test database configured, run

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py tests/test_pa_delegation.py::test_employee_and_resume --tb=short -ra
```

Ruff lint passed for source, tests and migration 0125. Formatting passed for 30 changed Python files. Architecture, localization and git diff checks passed. Alembic upgrade, downgrade and upgrade reached 0125_automation_busy.

The first expanded run caught a one-shot lifecycle edge case. The fixture advanced the persisted deadline ahead of its civil date. Once the clock occurrence merged into a later manual request, recalculating the date kept the plan enabled. The scheduler now clears the one-shot cursor when recording its only slot. Completion still waits for the last pending delivery.

| Case | Evidence | Result |
|---|---|---|
| P8-UT-01 | test_busy_contract | Passed. Omitted policy, four values and rejection of unsafe reuse |
| P8-IT-01 | test_busy_delivery | Passed. Concurrent scans respected queue order, occupied session skipped immediately and parallel work used distinct conversations |
| P8-IT-02 | test_busy_delivery | Passed. Replayed request retained successor link. One-shot clock merged into a manual occurrence and finished |
| P8-IT-03 | test_busy_delivery | Passed. A simulated hour of waiting retained order without spending capacity attempts. No immediate wake for blocked followers. Pause cancelled two pending entries |
| P8-CM-01 | test_plan_lifecycle, test_target_delivery, test_session_delivery, test_busy_delivery | Passed. Legacy behavior, retained policy history and migration downgrade guards |

Final regression run after the fix passed all 148 cases in 129.36 seconds. Three warnings concern the existing Alembic path_separator deprecation.
