# Phase 7 · Test report

> Local backend verification · 2026-12-29 · Codex · integration 790050c with working tree changes · Based on 04.

Python 3.12, local PostgreSQL 17, synthetic Workspace data. Direct employee tests use the runtime queue and a fixture agent snapshot. The test simulates completion and seeds prior history without invoking a model.

From backend with the test database configured, run

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic}.py tests/test_pa_delegation.py::test_employee_and_resume --tb=short -ra
```

Ruff lint passed for source, tests and migration 0124. Formatting passed for 29 changed Python files. Architecture, backend localization and git diff checks passed. Alembic upgrade, downgrade and upgrade reached 0124_automation_sessions.

146 passed in 99.75 seconds. Two warnings concern the existing Alembic path_separator deprecation.

| Case | Evidence | Result |
|---|---|---|
| P7-UT-01 | test_session_contract | Passed. Default and six invalid shapes checked |
| P7-IT-01 | test_session_delivery | Passed. Same conversation, distinct runs and unchanged previous history at admission. Unknown, mismatched employee and foreign owner rejected |
| P7-IT-02 | test_session_delivery | Passed. Failed first bind left counts unchanged. Concurrent retries admitted once. Edit and subsequent run retained the ID. Another plan could not select it |
| P7-IT-03 | test_session_delivery | Passed. Busy retry, closed-session pause, preserved policy after switching away |
| P7-CM-01 | test_plan_lifecycle, test_target_delivery, test_session_delivery and worker tests | Passed. Legacy defaults and downgrade guards verified |
