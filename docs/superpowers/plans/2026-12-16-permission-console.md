# Permission console implementation plan

The approved [console design](../../requirement/authorization/phase-7-unified-roles/10-console-design.md) defines the routes and interaction states. Work in the current checkout. Use React, Ant Design, FastAPI and PostgreSQL.

- [x] Connect ConsoleSidebar.tsx, App.tsx and AuthorizationManagement.tsx through a shared section map. Verify bookmarks, history and narrow widths (A10).
- [x] Add 0108_local_departments and organization_routes.py with an isolated local tree. Confirm add, change, transfer and external read-only behavior in OrganizationPage.tsx (A6, A11).
- [x] Connect RolesConsole.tsx and MembersConsole.tsx to scoped APIs. Exercise preview and commit, inspect unchanged assignments after cancellation, retain resource and verification tools (A1–A4, A7–8).
- [x] Filter audit_records through an explicit event allowlist in authorization_audit_routes.py. Check tenant, business and workspace in the same query and expose only projected fields. Verify audit details in the browser and member filtering in the API test (part of A9).
- [x] Check the ordering and rollback protections of 0108 and 0109 (part of A5). Run backend lint and architecture checks, frontend typecheck, check:i18n and build. Build the Quickstart images before removing only the requested project volumes. Recreate all three services, verify health, migration head and browser behavior. Record gaps separately from passing checks.

## Local verification on 2026-12-16

The four-page console is ready for visual review. The broader Phase 7 migration remains open. The checkboxes above track this implementation pass only.

| Area | Evidence |
| --- | --- |
| Quickstart | The requested project was recreated with fresh volumes. Subsequent app-only replacements preserved the demo. The final image tag is `phase7-1797354252102`. App, mock business and PostgreSQL passed their health checks. The migration head is `0109_role_actions`. |
| Local fixtures | 10 departments, 13 accounts, 3 built-in roles, 6 custom roles. The 30-day audit view showed 58 changes at capture time. |
| Browser | The live Quickstart test in `frontend/tests/permission-console.spec.ts` covered organization-to-member navigation, preview cancellation, role links, browser history, audit detail, resources and 390 px navigation. Screenshots were also reviewed at 1672 px. All five mocked resource and verification scenarios in `authorization-check.spec.ts` passed. |
| Backend | Nine tests passed across `test_local_departments.py`, `test_authorization_changes.py`, `test_role_console.py` and `test_access_control.py`. An isolated PostgreSQL database completed head → 0107 → head. A retained receipt blocked downgrade and survived the rollback. |
| Local gates | TypeScript, translation parity across four locales, production build, architecture, Ruff lint, changed Python file formatting and diff whitespace passed. The repository-wide formatting check also reported 40 pre-existing files. |

## Remaining acceptance scope

- One base identity role remains in effect. Workspace roles can add conversation writes, handoff management and ticket management. Existing resource, menu and knowledge policies continue to apply. Full multi-base-role migration, SSO cutover and recovery rehearsal remain outside this delivery.
- Batch preview displays changes in role contributions and flags potential loss from added denies or removed allows. A synchronized group, inherited policy or resource default can affect the final decision. Use resource verification for a specific operation.
- Local departments never grant a role automatically. This Quickstart has no synchronized directory connected. The organization page shows role counts as bars because memberships can overlap.
- The optional full-stack knowledge, menu and published Skill workflows were updated for the new entry points where needed. They were collected but were not run. The complete upgrade matrix and formal Phase 7 acceptance are outstanding.
