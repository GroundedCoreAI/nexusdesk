# Phase 6 · Design

> Created 2026-12-29 · Based on FR-1–4.

Migration 0123 preserves team defaults, adds mode and pinned assignments, allows a direct executor with null team and records a direct run ID instead of a team task ID. Keep authenticated owner guards, workspace scope, advisory serialization, retry and quota. Direct work requires conversation.write and runtime.run as well as plan rights. Use the normal runtime timeout. Acceptance events and task deadlines belong to teams. Team collaboration keeps the task receipt while the final run is pending. Reuse ordinary team progression and validate the automation allowlist on continuation.

Upgrade all API and scheduler instances before enabling new targets. Older schedulers could execute a collaboration plan as single. Drain workers before rollback. Refuse schema downgrade with incompatible plans. No live rollout here.

## Contract and storage

The [API examples](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md) cover both targets. Plan input accepts exactly one UUID in `agent_id` or `team_id`. A stored generated column exposes `agent_id` only for direct plans. The existing executor ID remains the authoritative employee or lead. Assignments carry server-selected published versions. The team revision and employee IDs are checked against the current workspace.

`automation_targets.py` resolves personnel and validates pins. `automation_dispatcher.py` rechecks permissions, quota and overlap in the admission transaction. The direct adapter uses the normal conversation creation and submission path with workspace_employee lineage. The team adapter uses the existing coordinator. The stored automation marker forces an allowlist check before further steps. Team events truncate untrusted reference text to fit the collaborative prompt budget.

A database constraint requires exactly one task or direct run ID on admission and neither on other decisions. The history query matches tenant, business, workspace and owner before returning runtime metadata. A pending collaboration exposes its task ID until the lead run exists. No new queue or environment variables.
