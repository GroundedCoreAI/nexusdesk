# M4 · technical design

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Changes
M4.1. Pass explicit execution ownership through applications/application_factory.py and applications/worker/__main__.py to both runtime_composition.py modules. Other entrypoints default to no process supervision.
M4.2. Migration 0115_runtime_host_instances adds a host and boot primary key with start and heartbeat times. Active status derives from freshness. Register before admission and expire stale records. In host/process_registry.py lock the run and process through decision and termination. Recheck heartbeat and lease under lock. In host/runtime_host.py keep identity checks and record recovery reasons.
## Rollout and rollback
Drain old executors and auxiliary services before rollout. Old code does not honor the new guard. Apply 0115, start upgraded services together. Before downgrade stop all services, drain processes, downgrade to 0114 and avoid mixed supervisors. No public API change.

## Revision 2026-12-23
Expose a bounded termination reason in the authorized observability run detail and console RunOverview. Preserve the existing error_code. Record explicit user and upstream cancellation sources in cancellation events, accept only known categories and never expose OS identities. Leave ambiguous legacy events unattributed.
