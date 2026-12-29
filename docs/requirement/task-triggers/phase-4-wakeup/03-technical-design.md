# Phase 4 · Design

> Created 2026-12-29 · Based on FR-1–4 and integration 790050c plus local T9.

## Change map and storage

Under backend/src/agent_platform extend core_platform/agent_runtime/notify.py with transactional wakeup support. Use business_capabilities/task_automation/service.py for hints and deadline queries. applications/platform_runtime/scheduler.py uses the runtime listener passed from applications/application_factory.py and applications/worker/scheduler.py. No migration after 0122_task_plans. Its partial indexes cover both minimum timestamps.

## Algorithm

Register before scanning, clear the event before reading, drain a bounded batch and calculate a relative delay using the database clock. Preserve any hint received during the scan. Reconnect through the existing Listener. Missed hints and unavailable listeners fall back to bounded polling. Unsubscribe on cancellation without closing shared connections. Keep heartbeat independent. No change to model selection.

## Settings, verification and rollback

AGENT_SCHEDULER_POLL_SECONDS becomes a maximum wait (default 30, range 1–60). Update deployment defaults. Check both modes, transaction rollback, retry deadlines, contention and reconnect. Older workers still poll persisted rows. Roll back by restoring API and worker versions together with the former five-second setting.
