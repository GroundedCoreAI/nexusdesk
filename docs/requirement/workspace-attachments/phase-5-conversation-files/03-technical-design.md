# M5 · technical design

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Data and flow
Migration 0116_conversation_files stores one ordered UUID array and revision per scoped conversation owner. Empty arrays are removal markers. No duplicate bytes. customer_service/service.py merges under the existing conversation lock. conversation/service.py adds metadata on latest history. PUT /conversations/{cid}/attachments replaces the selection with optimistic revision checks.
## Delegation and UI
platform_runtime/delegation.py resolves references before computing task IDs. Codex receives controlled names under a private run directory plus its existing scoped tools. EmployeeDirectory.tsx separates saved context from pending uploads. Export.tsx renders slide outlines as PowerPoint locally.
## Rollout
Migrate before deploying the backend and UI. Revert clients and API before removing 0116. Downgrade loses saved selections and clear markers. No new secrets or model settings.
