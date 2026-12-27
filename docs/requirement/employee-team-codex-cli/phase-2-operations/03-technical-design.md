# Technical Design

> Approved scope · 2026-12-14 · P4 and P5 following phase 1

Migration 0105 adds deadlines, stop reason and attempt ancestry. Serialize cancellation with admission and use the runtime cancellation lifecycle in one transaction. Poll deadlines in the existing coordinator. Reuse published credential validation. Return filtered, paginated summaries and fetch scoped run event metadata on demand. Roll out database first. Drain new tasks and export attempt history before schema rollback.

## API and operational behavior

- GET /team-tasks accepts team, employee, status, start, end, page, size and managed. Dates use a half-open interval. Only the initiating actor sees a content preview. Managed includes redacted summaries for the current human team owner. It grants no conversation or control rights.
- GET /ai-teams/{team_id}/tasks/{task_id} returns results, step records, deadline, previous attempt and the latest 100 runtime event types and timestamps. Event payloads stay private. Downloaded text is generated from the final output in the browser.
- POST /ai-teams/{team_id}/tasks accepts timeout_minutes from 1 to 1440, default 60. The API scheduler scans deadlines every three seconds while running. Existing tasks without a deadline retain their original behavior.
- POST /ai-teams/{team_id}/tasks/{task_id}/control accepts action (cancel, retry, rerun) and a client UUID. Replay with the same UUID to avoid duplicate attempts. Retry reuses completed contributors only for matching plans and versions. Rerun applies the current default and revalidates all participants. Legacy tasks without an executor snapshot allow rerun only.
- Queue cancellation and continuation suppression share the admission transaction. Running steps require runtime confirmation. An unconfirmed shutdown is a failure and prevents both retry and rerun. Cancellation cannot undo earlier external effects.
- A deployment needs a migrated database, trusted tenant, registered adapter, verified worker heartbeat, allowed CLI version, valid model and credential grants. Keep the worker and API allowlists aligned. Saving the team remains possible during downtime.
