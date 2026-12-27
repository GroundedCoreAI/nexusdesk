# Desktop dispatch tests, 2026-12-14

On feat/acehu-team-operations, the workspace production build and TypeScript checks passed. Vite ignored Ant Design icon client directives. The Playwright suite in frontend-workspace/tests/dispatch.spec.ts passed 12 of 12 Chromium cases with intercepted HTTP responses.

| Case | Evidence | Outcome |
| --- | --- | --- |
| IT1 | Scoped requests, viewer navigation, disabled engine, failed load, empty category and unavailable worker | Passed |
| IT2 | Home to employee chat, single, serial and parallel creation, order and request ID reuse | Passed |
| IT3 | Reload, member output, polling, cancel, retry, rerun and result download | Passed |

D1 Decorative icons affected accessible tab names. Hiding those icons from assistive technology fixed the three dispatch cases. The final run passed in 13.6 seconds.

Separately, backend/tests/test_agent_workspace.py passed 5 of 5 with PostgreSQL in 55.28 seconds. Alembic issued five configuration deprecation warnings. R1 The backend suite simulates worker readiness and completions. No live provider was called.
