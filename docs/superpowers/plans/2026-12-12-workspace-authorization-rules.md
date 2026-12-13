# Workspace authorization rules implementation plan

**Goal:** Present all four resource policy tabs through one rule workbench.

**Architecture:** Existing scoped administration endpoints list rule records and add read-only presentation fields. A shared browser panel renders the toolbar, rows, details drawer and pagination. Resource catalogs still determine eligibility for new grants.

**Tech stack:** FastAPI, PostgreSQL, React, Ant Design, Playwright, Docker Compose.

- [x] Add server-side subject, resource and derived-status filters to the scoped rule routes. Read the stored release identity and enrich Skill history within the trusted scope. Cover both time boundaries and the existing workspace role filter in PostgreSQL tests.
- [x] Replace the resource-specific console layouts with a common panel. Keep Knowledge enrollment and document choices, exact grant versions, and the existing authorization check. Cover catalog gaps, disabled actions, rule details and overview revocation in browser tests.
- [x] Run targeted PostgreSQL and Playwright tests, lint, architecture validation, TypeScript, locale parity and the production build. Recreate the retained Quickstart app and smoke-test the four tabs against real data without mutating the acceptance dataset.

## Verification

The scoped PostgreSQL regression run passed 26 cases. Four focused Playwright cases and two independent Quickstart flows passed. Read-only browser smoke checks on the retained 46437 instance covered the four shared tables, the status filter, readable Tool names and the details drawer at 390 px. The app service was recreated. PostgreSQL remained at revision `0100_connector_grants` on its existing volume.
