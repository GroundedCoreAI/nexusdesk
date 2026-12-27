# Employee teams · test plan

> Status — Proposed · Created 2026-12-13 · Basis — 03-technical-design

## Scope and fixtures
Use isolated PostgreSQL, two workspaces, two actors, published versions and a controlled adapter. Extend backend/tests/test_agent_workspace.py and frontend/tests/employee-teams.spec.ts.
| Case | Trace | Exercise and assertion |
|---|---|---|
| UT-1 | FR-1 | Table-test CLI, ReAct, App Server, malformed or inconsistent selectors, archived, disabled, unpublished and draft-only changes. Only valid published CLI passes both supported session modes. |
| IT-1 | AC-1 | POST directly. Assert one CLI run with expected version on success. Compare all four record counts before and after denial. Simulate runtime rejection and verify rollback. |
| IT-2 | AC-2 | Load a legacy team, edit metadata, reject a new non-CLI default, select CLI and verify unchanged history and member roles. |
| IT-3 | AC-4 | Republish between page load and POST. Race duplicate IDs, replay after republish, change content and verify 409 and no duplicate. |
| IT-4 | AC-3 | Playwright checks empty and filtered views, disabled reasons, explicit selection, role actions, 409 refresh and preserved input. |
| CM-1 | AC-1/2 | Cross-scope and unauthorized requests fail. Inspect responses for secrets. Personal ReAct chat remains functional. |
## Regression and exit
Check type safety, locales, build, backend lint and architecture. Block on policy bypass or data leakage (P0), broken dispatch or lost history (P1), or failed required cases. Record lesser defects with owners.

## Revision 2026-12-13 · P2 and P3
IT-5 / AC-5 Check ordered handoff, parallel fan-out, single synthesis, failed children, publication drift, duplicate submits and restart with two schedulers. Check migration up/down in an isolated database. Validate links respect ownership.
