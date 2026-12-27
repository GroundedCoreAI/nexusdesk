# Authorization management implementation plan

**Goal**

Ship the approved unified authorization console with the current Quickstart data intact.

**Architecture**

A route-controlled console shares workspace context across three views. Existing administrative and verification components remain the entry points for writes and runtime checks. Scoped reads continue to go through the workspace administrator dependency.

**Tech stack**

React, Ant Design, FastAPI, PostgreSQL, Playwright, Docker Compose.

- [x] Add the canonical section and workspace route state in `frontend/src/app/hashRouter.ts` and `AuthorizationManagement.tsx`. Keep legacy URL query parameters when mapping members, roles and verification links.
- [x] Add bounded batched member-role reads and exact business-role rule filters in `authorization_console_routes.py`. Reuse the existing scoped membership write operations.
- [x] Use the member detail drawer and business role drawer for assignment and cross-links. Put grant creation and runtime verification in drawers within each resource tab.
- [x] Exercise bookmark compatibility, member-to-role-to-resource navigation, workspace switches, permission separation and resource filtering with focused Playwright and PostgreSQL tests.
- [x] Run lint, architecture validation, TypeScript, locale parity and build. Deploy the tested image to the retained Quickstart app service and perform a read-only browser smoke check.

## Verification

The focused PostgreSQL suite passed 26 tests. Three Playwright UI tests and two isolated Quickstart scenarios passed. The retained 46437 instance passed the member drawer, role-scoped resource link and 390 px verification drawer smoke checks. The app service was recreated and PostgreSQL remained at revision `0100_connector_grants` on the existing volume.
