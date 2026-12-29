# Scheduler implementation

> Phase 2 · Created 2026-12-29 · Based on 01–05.

| Item | Location under agent_platform unless noted | Depends on | Trace |
|---|---|---|---|
| T1 Shared lifecycle | applications/platform_runtime/scheduler.py | Phase 1 | FR-1 |
| T2 Embedded | applications/application_factory.py | T1 | FR-1 |
| T3 Process | applications/worker/scheduler.py | T1 | FR-2 |
| T4 Health | platform_settings/settings.py, monitoring/collectors.py | T2, T3 | FR-3 |
| T5 Claim | applications/platform_runtime/task_automation.py | Phase 1 | FR-4 |
| T6 Deployment | deploy, scripts/deploy-production.sh, nexusdesk.ps1 | T3 | FR-2 |
| T7 Tuning | settings.py, runtime_composition.py | T1 | FR-3 |
| T8 Verification | backend/tests | T1–7 | AC-1–4 |

R1. The baseline embeds polling unconditionally in application_factory.py. Use embedded_worker even when the experience image declares production. R2. Only the runtime owns execution. Preserve the shared admission lock and short transactions. R3. Exclude automation controls from the runtime fingerprint to protect queued tasks.
