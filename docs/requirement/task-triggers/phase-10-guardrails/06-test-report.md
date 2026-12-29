# Phase 10 · Test report

> Local backend validation · 2026-12-29 · Codex · feat/task-automation at bbb2f52 plus local changes · Based on 04.

Python 3.12, PostgreSQL 17, synthetic owners, real runtime admission and simulated runtime completion and billing. Run from backend with TEST_DATABASE_URL configured for an isolated PostgreSQL role with CREATEDB.

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic,execution_t12_worker_usage,worker_revocation}.py tests/test_pa_delegation.py::test_employee_and_resume --tb=short -ra
uv run pytest -q tests/test_task_automation.py -k 'guardrail or plan_lifecycle' --tb=short
```

164 passed in 150.91 seconds. All 15 warnings concern Alembic path_separator deprecation. The focused rerun after the billing index and revision validation changes passed all three selected tests in 47.51 seconds. Ruff lint and formatting, architecture, backend localization and git diff checks passed.

| Case | Evidence | Result |
|---|---|---|
| P10-IT-01 | test_guardrail_delivery | Passed. Missing permission, pending, rejection, expiry, concurrent approvals yielding 200 and 409, one approval audit record, omitted policy protection |
| P10-UT-01 | test_guardrail_contract | Passed. Invalid fields, parallel budgets, resource restrictions, timeout minimum |
| P10-IT-02 | test_guardrail_delivery | Passed. Timeout snapshot, end time, maximum admissions, failure pause, 12 tokens against 10, CNY 1.50 against 1.25 and missing usage |
| P10-CM-01 | test_guardrail_delivery, test_plan_lifecycle and regression suites | Passed. Upgrade, downgrade, re-upgrade, unsafe downgrade rejection and legacy scheduling |
