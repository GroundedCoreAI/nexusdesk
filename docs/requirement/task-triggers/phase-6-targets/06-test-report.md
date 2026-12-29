# Phase 6 · Test report

> Local backend validation · 2026-12-29 · Codex · integration 790050c with working tree changes · Based on 04.

PostgreSQL 17, Python 3.12, synthetic owners and assigned employees. The direct test uses real ConversationService, RunSubmission and RunRepository with a fixture snapshot and stops at queued. Team tests simulate completed contributor runs and use the real team coordinator. No live model calls.

| Case | Evidence in backend/tests/test_task_automation.py | Result |
|---|---|---|
| P6-UT-01 | test_target_contract | Passed. Eight invalid shapes rejected |
| P6-IT-01 | test_target_delivery | Passed. Workspace channel and employee lineage, manual replay, concurrent interval scans with a distinct fresh conversation, no team task, overlap skipped, target change rejected |
| P6-IT-02 | test_target_delivery and test_plan_lifecycle | Passed. Two assigned contributors started one at a time or together and the lead run appeared in history |
| P6-IT-03 | test_target_delivery | Passed. Missing rights, nonmember, missing approval, approved version drift and mid-task revocation prevented unauthorized work |
| P6-CM-01 | test_plan_lifecycle, test_target_delivery and test_scheduler_worker.py | Passed. Legacy rows survived downgrade and upgrade. New plans prevented destructive downgrade. Embedded and standalone modes exercised |

From backend with a migrated test database configured, run

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch,platform_settings,deployment,agent_execution_phase4_deployment,enterprise_dashboard,monitoring_collector_alembic,pa_delegation}.py --tb=short -ra
```

Ruff lint passed for source, tests and 0123. All 28 changed Python files passed format checks. Architecture, backend localization and git diff checks passed.

169 passed in 242.90 seconds. All 24 warnings concern the Alembic path_separator deprecation. After adding the explicit interval assertion, the two target tests passed again with `uv run pytest -q tests/test_task_automation.py -k target --tb=short`. They are included in the 169 count.
