# M3 · test report

> Local verification · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Scope and results
Windows, Python 3.13, Docker PostgreSQL 17, Node 24 and Playwright Chromium. Backend tests used real database connections. Browser tests used mocked HTTP.

| Case | Location | Result |
|---|---|---|
| P3-IT-01 | test_workspace_attachments_postgres.py, test_attachment_upgrade_lifecycle_and_rollback | Passed. Scope, expiry, metadata allowlist, paging, literal search and status filters. |
| P3-IT-01 | test_pa_delegation.py, test_private_reference_delegation | Passed. Owner listing, foreign exclusion, no-store and post-delete absence. |
| P3-IT-02 | library.spec.ts, private library 390 and 1440 | Passed. Paging, search, filtering, retry, preview, download, cancellation and removal. |
| P3-IT-02 | library.spec.ts, library navigation and load recovery | Passed. Refresh after 503 and no unauthorized navigation or request. |
| P3-CM-01 | Targeted pytest, workspace Playwright, npm run build, architecture gate, changed Python lint and Git whitespace | Passed. 29 backend and 39 browser tests including the rows above. |

## Defects and limitations
D1. Decorative icons affected accessible names. Marked them hidden from assistive technologies and repeated both widths successfully.
One pytest warning and a Vite chunk size warning remain. No dedicated i18n script exists in frontend-workspace. The tests did not connect the browser to a live server with real credentials.
