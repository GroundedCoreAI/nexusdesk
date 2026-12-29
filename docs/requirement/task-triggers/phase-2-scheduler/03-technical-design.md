# Dual scheduler topology

> Phase 2 · Created 2026-12-29 · Based on FR-1–4, local 0122_task_plans and integration 790050c.

## Implementation and data

Use applications/platform_runtime/scheduler.py for the shared lifecycle and applications/worker/scheduler.py for independent execution. application_factory.py owns embedded startup and shutdown. Reuse 0122_task_plans and 0060_monitoring worker_heartbeats.detail. No additional migration. Preserve the current scheduler API contract.

## Flow

Lock due plans with SKIP LOCKED. Materialize occurrences and advance cursors atomically. Choose ready work inside the admission transaction with advisory lock → team → plan → occurrence ordering. Skip locked teams. Rollback frees ownership. Preserve team_dispatch.submit and runtime ownership of long inference. Track successful scans separately from process liveness.

## Configuration, tests and rollback

Reuse AGENT_EMBEDDED_WORKER and AGENT_TASK_AUTOMATION_ENABLED, default poll 5 seconds and batch 50. Test mode matrix, fingerprint stability, concurrency and shutdown. Apply migrations before starting services. Keep the allowlist empty by default. Roll back API and worker together with automation disabled. Retain pending history and review overdue slots before resuming.
