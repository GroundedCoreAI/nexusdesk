# Resource navigation implementation plan

> Use subagent-driven-development for the server policy and inline integration in the current checkout.

**Goal** Deliver the approved Phase 6 console and enforce page decisions.

**Architecture** Use exact MENU/ACCESS grants, scoped current decisions and a combined connector listing. Reuse the console rule lifecycle.

**Tech Stack** FastAPI, PostgreSQL, Alembic, React, Ant Design and Playwright.

- [x] Server. Follow [03](../../requirement/authorization/phase-6-resource-navigation/03-technical-design.md) paths. Add tests for deny over allow, inherited defaults and recovery, then 0101 and server menu resolution. Exercise the new reads and writes with scoped PostgreSQL fixtures.
- [x] Connector. Add a combined filter in authorization_console_routes.py and workspaceAuthorization.ts, mapping parents from the registry before pagination. Confirm the list includes both target kinds and preserves independent tools.
- [x] Console. Reuse WorkspaceRulePanel for menu subjects and add page tree, verification and scoped shortcuts. Guard App and ConsoleSidebar from the same decisions. Run npm run typecheck, npm run check:i18n and npm run build in frontend.
- [x] Verify. Run the affected Playwright specs, Ruff, architecture and migration checks. Record evidence against 04 and 05. Compare environment, deploy only app and check service identities, health and navigation on 46437.
