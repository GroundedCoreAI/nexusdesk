> Verified | 2026-12-17 | Phase 3 plan 04

# Test results

Windows, Chromium, Python 3.13 and local PostgreSQL. Eleven selected Playwright tests passed in 10 seconds with mocked endpoints.

| ID | Outcome | Evidence |
|---|---|---|
| P3-IT-01 | Pass | frontend-workspace/tests/assistant.spec.ts mobile recommendation covers tool metadata, preview, confirmation and exports. Stop and SSE regression tests passed. |
| P3-IT-02 | Pass | tests/dispatch.spec.ts workspace links covers both saves, error display, reload and original chat. Viewer denial, filtering and team downloads passed. |
| P3-UT-01 | Pass | backend/tests/test_workspace_links.py passed in 1.88s using rollback-only temporary tables. Duplicate saves, wrong role, other actor, other workspace and excluded inputs checked. |
| P3-CM-01 | Pass for changes | TypeScript and Vite build, architecture check, Alembic current 0108_chat_links, Ruff 0.16.8 lint on src/tests and formatting on all four modified Python files passed. |

## Defects and limits

D1 Class name shadowing on import fixed with postponed annotations. D2 Hidden duplicate preview broke two locators. Lazy rendering fixed both. Regressions passed. Repository-wide format check reports 48 unrelated files. Existing large ExcelJS bundle warning remains. Local service routes verified via OpenAPI and unauthenticated refusal through Vite. No live model or real ticket writes.
