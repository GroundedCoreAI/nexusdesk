# M3 · technical design

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Implementation
Add GET /api/v1/attachments to platform_runtime/api/attachment_routes.py with Writer and no-store. In business_capabilities/attachments/service.py reuse OWNED, literal strpos, created_at and id ordering and a bounded offset page plus one lookahead row.
## Data and configuration
Reuse migration 0114 and existing retention. No new settings, model calls or schema.
## UI and tests
Wire #/attachments in frontend-workspace/src/main.tsx. Use dispatch/AttachmentLibrary.tsx, the authenticated client and Attachment cards. Confirm before DELETE. Test with PostgreSQL and Playwright.
## Rollout
Deploy API first. Roll back navigation and page before the additive endpoint. Existing files remain accessible through history.
