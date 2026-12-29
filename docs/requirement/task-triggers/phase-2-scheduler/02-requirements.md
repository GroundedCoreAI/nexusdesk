# Scheduler requirements

> Phase 2 · Created 2026-12-29 · Based on G1–G3.

| User story | Requirement | Acceptance |
|---|---|---|
| US-1 Installer (G1) | FR-1 Share one worker selected by embedded_worker | AC-1 Embedded enabled starts one loop per API process. Disabled starts none |
| US-2 Operator (G2) | FR-2 Production service uses existing backend image after migration | AC-2 External API starts no loop. Dedicated service runs or stays idle when disabled |
| US-3 Operator (G3) | FR-3 Track heartbeat and successful polls, allow bounded tuning | AC-3 Disabled role is optional, stale scans are visible and settings do not change runtime fingerprints |
| US-4 Owner (G3) | FR-4 Serialize admission, recover from rollback | AC-4 Concurrent consumers cannot duplicate a task. Busy admission retries and interrupted work remains eligible |

Keep deployment controls separate from plan permissions. Use database time for due decisions, cap each batch, expose only scoped counts and never transmit credentials in telemetry.
