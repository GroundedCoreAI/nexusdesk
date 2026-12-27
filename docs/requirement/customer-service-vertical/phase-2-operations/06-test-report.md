# P1 test report

Local developer verification on 2026-12-17 with disposable PostgreSQL and browser fixtures.

- Backend regression selection had 87 passing test bodies and one teardown error. The fixture now removes tickets before staff. The affected assignment, timeline and overdue test passed on rerun. The full selection was not repeated.
- Three operations tests passed on a fresh database after final migration changes. They cover night hours, handoff, pinned delegation, rollback to individual and team releases, duplicate outcomes, reopening and rating aggregation.
- Nine Playwright cases passed. Frontend build and 4,908 keys across four locales passed. Vite warned about chunk size.
- Ruff check and architecture gate passed. Local proxy returned 401 without authentication and OpenAPI included the analytics endpoint.
