# Phase 12 · Test report

> 2026-12-30 · Codex · feat/task-automation at 9c118bb plus local changes · Based on 04.

## Environment and reproduction

Python 3.12, isolated PostgreSQL 17 databases, Node 24, Vite and system Chromium. From backend with TEST_DATABASE_URL pointing to an isolated role with CREATEDB, run the following suite.

```bash
uv run pytest -q tests/test_{task_automation,scheduler_wakeup,scheduler_worker,recurrence,team_dispatch}.py --tb=short
```

Run `npm run build` in both web packages. From frontend-workspace run `npm test -- automations.spec.ts`. From frontend run `npm run check:i18n` and, with the console served, `npm run test:e2e -- execution-governance.spec.ts -g 'automation monitor'`. The local runs used temporary Playwright configurations for system Chromium and loopback ports.

## Browser to API integration

The personal-plan Playwright flow also ran against FastAPI with real task-plan routes and an isolated PostgreSQL database. A temporary harness reused the backend lifecycle seed, overrode the authenticated principal, mocked employee diagnostics, mounted the API under /api/v1 and pointed the Workspace Vite proxy at it. AUTOMATION_FIXTURE_AGENT selected the seeded employee in the test. The identity and catalog responses were simulated. No real account, external model or business tool was invoked.

The flow passed creation, Cron preview, draft replacement, activation, manual trigger, inbox approval and archive. This verifies the review write, without claiming the approved entry completed execution. Separate scheduler tests exercise actual delivery mechanics. The temporary harness emitted pytest configuration and marker warnings.

## Web regression

Seven Workspace cases passed in Chromium with simulated APIs. UI1 covered the sidebar, search, paging, plan actions, Cron preview and draft replacement with a deny-all tool policy. UI2 verified team step counts, authorized output, the work link, pending review and approval. Additional cases covered disabled, denied, stale, empty and read-only states. Mobile widths of 375 and 390 pixels covered list and editor layout, team assignment, event scheduling, existing chat selection and the parallel restriction.

UI3 passed in the built console with a mocked monitor. The tab remained absent without audit.read and mounted the scoped response on demand after permission was granted. The console fixture supplies the current preference schema.

Both TypeScript production builds passed. Vite reported large chunks and Workspace ignored icon library module directives. The four-locale console check verified 5,422 translations. Workspace uses feature-scoped Chinese resources. Ruff lint, formatting of changed Python files, architecture, backend localization and diff whitespace checks passed.

## Backend regression

79 tests passed in 156.79 seconds. One warning concerns Alembic path_separator deprecation. IT1 covered inbox visibility, denied foreign review, expired and duplicate decisions. IT2 covered lack of audit access, an alternate workspace with no visible plans, agents or events, and the exact audit event field set. The scheduler suite exercised an embedded application lifespan and an independent scheduler process on disposable PostgreSQL databases.
