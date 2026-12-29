# Phase 9 · Test report

> Local backend validation · 2026-12-29 · Codex · feat/task-automation at bbb2f52 with working tree changes · Based on 04.

Python 3.12 and PostgreSQL 17. Synthetic owners, workspace fixtures, direct runtime queue and simulated worker state changes. Team fixtures use synthetic runs and the ordinary team coordinator. No live model or external actions.

From backend with the test database configured, run

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py tests/test_pa_delegation.py::test_employee_and_resume --tb=short -ra
```

Ruff lint, formatting of the four changed Python files, architecture, backend localization and git diff checks passed.

149 passed in 102.40 seconds. Three warnings concern Alembic path_separator deprecation.

| Case | Evidence | Result |
|---|---|---|
| P9-UT-01 | test_invocation_precedence | Passed. Retry, cancellation, queue and runtime timeouts, failed team step and missing evidence |
| P9-IT-01 | test_plan_lifecycle, test_session_delivery and test_target_delivery | Passed. Owner and plan mismatch, output omission, permission checks and missing runtime ownership |
| P9-IT-02 | test_target_delivery | Passed. Serial and parallel progress, lead output and coordinator failure |
| P9-IT-03 | test_target_delivery via _invocation_controls | Passed. Approval, expired approval, input, stale epoch and completed output |
| P9-CM-01 | test_busy_delivery and scheduler suites | Passed. FIFO waiting and prior behavior retained |
