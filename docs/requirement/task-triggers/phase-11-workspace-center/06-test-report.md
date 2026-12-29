# Phase 11 · Test report

> Local validation · 2026-12-29 · Codex · feat/task-automation at bbb2f52 plus local changes · Based on 04.

IT1 passed on an isolated PostgreSQL database. The FastAPI lifecycle test covered case-insensitive substring matching, a literal percent sign, valid and invalid states, pagination, scope and the scheduler path. Run from backend with TEST_DATABASE_URL configured.

```bash
uv run pytest -q tests/test_task_automation.py -k plan_lifecycle
```

Frontend checks run from frontend-workspace. The browser tests used system Chromium via a temporary Playwright configuration with intercepted API responses. Workspace provides one zh-CN resource per feature. TypeScript checks the imported resource keys. The package has no standalone localization check.

```bash
npm run build
npm test -- automations.spec.ts
```

All four Chromium cases passed in 36.7 seconds. UI1 covered sidebar navigation, scoped requests, summary expansion, metrics, cancel, manual delivery, pause, enable, pagination, search and state. UI2 covered mobile width 375, no write controls for readers and no plan requests for denied users. UI3 covered disabled service, recovery, conflict and empty results. Desktop and mobile screenshots were inspected.

TypeScript and Vite production build passed. Vite reported large bundles and ignored icon library module directives. Ruff, architecture, backend localization and git diff checks passed.
