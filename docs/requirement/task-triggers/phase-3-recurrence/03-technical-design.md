# Phase 3 · Design

> Created 2026-12-29 · Based on FR-1–4 and 0122_task_plans.

## Change map and storage

Under backend/src/agent_platform/business_capabilities/task_automation use schemas.py for the schedule contract, cron.py for bounded calendar matching and service.py for activation and tick. Both scheduler modes use this path. Persist in existing schedule JSONB with next_due_at UTC. No DDL or new global setting.

## Flow

For activation use database time. For interval scans compute the first strict future multiple from the stored slot in constant time. Cron enumerates allowed local dates and times with bounded ranges, validates the round trip to UTC and uses fold zero. Preview shares calculation. Emit only the stored due occurrence and advance atomically. Expiry remains 30 minutes. No new model calls or runtime privileges.

## Test and rollout

Check validation, sparse dates, DST and concurrent worker replay. Deploy API and pollers together. Drain old pollers before creating new kinds. Pause new plans and settle pending work before reverting to code without these kinds. Preserve the JSON and history.
