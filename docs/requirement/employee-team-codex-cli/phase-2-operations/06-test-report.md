# P4 and P5 test report

> 2026-12-14 · Working tree based on 7fe752c · See 04-test-plan

| Case | Evidence | Result |
|---|---|---|
| UT1 | test_agent_workspace.py, test_runtime_worker_probes.py, test_codex_credential_publish_validation.py | Tenant, adapter, offline worker, version and invalid credential denials passed. The team test substitutes a healthy environment for dispatch. |
| IT1 | test_ai_team_persists_members_and_dispatches_to_current_executor | PostgreSQL transaction rollback, concurrent admission, cancellation, manual timeout advancement, linked retry, reuse and rerun passed. Final targeted rerun also covered a running cancellation and unconfirmed shutdown. Runtime completions are fixtures. |
| IT2 | Same test and test_menu_access.py | Actor isolation, redacted human-owner page with pagination, viewer denial, date and employee filters and event types passed. |
| Browser | frontend/tests/employee-teams.spec.ts | Four Chromium cases passed with API fixtures. Includes direct task center entry, filtering, detail, cancellation and result download. |
| Schema | Isolated PostgreSQL database on Docker | Upgrade to 0105, downgrade to 0104 and upgrade to 0105 passed. No production data used. |

## Regression and corrections

Linux container passed 97 tests across team, worker probe, agent catalog, CLI adapter, registration, credential and RuntimeHost suites. Windows passed 26 menu, worker probe and catalog tests, overlapping Linux coverage. The final unconfirmed cancellation change was verified by rerunning the affected PostgreSQL test. These are targeted suites, not a whole-repository CI run.

The initial browser fixtures lacked the integrated system preferences response. Returning the expected settings fixed shell startup. Ruff lint, formatting of nine changed Python files, architecture gate, TypeScript, 4792 translation keys in four languages and production build passed. Vite reported a large chunk. Docker tests used the fixture CLI and did not call a live provider.
