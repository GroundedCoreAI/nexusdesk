# M4 · test report

> Local verification · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Verification scope
Working tree based on 99365695. Docker PostgreSQL 17 in isolated databases, Linux Python 3.12 and Windows Python 3.13. Local tests only.

| Case | Evidence | Result |
|---|---|---|
| P4-UT-01 | test_runtime_recovery_roles.py, test_execution_composition.py | Pass. Explicit entrypoint roles and only one registered owner when services share configuration. |
| P4-IT-01 | test_agent_execution_phase4_runtime_host.py, test_peer_recovery_requires_stale_heartbeat_expired_lease_and_exclusive_claim | Pass. Real Linux sleeper survived fresh heartbeat, expired heartbeat with live lease and renewed heartbeat. |
| P4-IT-02 | Same test, phase4_registry and phase4_orchestration | Pass. Overlapping claims excluded, one termination and stable reason, stale scan rejected. Crash recovery and PID mismatch cases passed. |
| P4-CM-01 | Alembic empty database to 0115, downgrade to 0114, upgrade again | Pass. Pinned Ruff, 19 changed Python format checks, architecture, whitespace, console build and 5,294 translation keys passed. |
| Termination detail | test_run_inspector.py and test_pa_delegation.py, test_parent_cancel | Pass. Bounded reasons and authorized parent cancellation projection. |

## Regression summary
Linux host, registry, observability, orchestration and supervisor modules passed 88 tests. Windows roles, runtime availability, composition, inspector, delegation and cancellation selection passed 53 tests with 25 unrelated cases deselected. No whole-suite claim.

## Defects and limitations
Corrected a test double without heartbeat, short PID collisions in serialized UUIDs and a container import path for the crash subprocess. Fixed the cancellation lookup to verify tenant through runtime_runs. Final reruns passed. Pytest and Alembic deprecation warnings and the Vite bundle size warning remain. The console was built without an interactive browser check. No live CLI model or server rollout was exercised.
