# Phase 1 · Technical design

> Proposal · Created 2026-12-29 · Based on [FR-1–6](02-requirements.md) and integration 790050c. All new names and limits below are proposed.

## Backend contract

> Revised 2026-12-29 after product review. The first backend slice runs generic instructions with a pinned team executor. The earlier prior-day brief is a possible use case. Its data connector and the user interfaces remain separate.

See the [module contract and configuration](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md) for example requests, defaults and recovery behavior.

## Change map and data model

| Location | Responsibility |
|---|---|
| `backend/migrations/versions/0122_task_plans.py` after `0121_wiki_governance` | task_plans stores scoped owner, team and executor revisions, instruction, schedule and UTC cursor. task_plan_runs stores decisions keyed by plan, source and deduplication key |
| `backend/src/agent_platform/business_capabilities/task_automation/` | Civil time validation, plan lifecycle, source lookup, history and occurrence insertion |
| `applications/platform_runtime/api/task_automation.py` and `api/routes.py` under agent_platform | Personal plan endpoints and acceptance transaction |
| `applications/platform_runtime/task_automation.py` and `applications/application_factory.py` | Polling lifecycle, live authorization, admission and retries |
| `core_platform/platform_services/platform_settings/settings.py` | Default-off deployment configuration |

## Core flows

1. Store a draft. Enabling validates the pinned executor and computes the next date. Editing requires the current revision, cancels pending work and returns to draft.
2. Manual UUID, scheduled UTC instant or source task ID identifies an occurrence. Lock due plan rows with FOR UPDATE SKIP LOCKED and advance cursors in the insert transaction. Capture an approved-to-accepted transition inside the existing control transaction only for an eligible ordinary root. Reject previous-task chains, delegations and tasks linked to automation.
3. Follow advisory admission lock 71432019 → scoped team → plan → pending row. Rebuild RunIdentity from live membership, verify access and executor version, check overlap and daily limits. Save a single TeamTaskInput using the occurrence ID through team_dispatch.submit in the same transaction as the admission decision. Roll back partial writes before scheduling a capacity retry. Existing runtime services own execution, accounting and review.
4. Store decision codes, use scoped history to link to the team task and surface execution state. No model call runs in the trigger handlers.

## Tests and rollout

See 04 for clock, concurrency, replay and authorization coverage. Apply the additive migration first. Keep both switches off until approved restricted executors are configured consistently across replicas. Disable event capture and polling before application rollback. Retain the tables when they contain history. Schema downgrade drops both tables and is intended for disposable or backed-up environments.
