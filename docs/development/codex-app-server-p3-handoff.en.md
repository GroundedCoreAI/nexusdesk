# Codex App Server P3 handoff

The working tree at `D:\deepseek-code\nexusdesk-codex-app-server` contains uncommitted P3.1–P3.7 changes on `feat/codex-app-server`, HEAD `8679f360`. Preserve untracked files as well as tracked changes. The remote branch lacks this work. Estimated progress is 80% of implementation and validation. Production remains locked.

The Host supports duplex stdio, live execution events and interruption. The Workspace adds turn-bound approvals, answers and steering. Only pwd and ls in the current working directory qualify for one-time approval. Writes, network grants and secret questions are denied. Persistent threads resume in fresh workspaces with authorized inputs. Idle bindings expire after 24 hours. The admin form supports protocol, approval, interaction, session and timeout settings.

## Remaining work

1. Align CLI-only team discovery in `global_resources.py` and registration checks in `team_health.py` with dispatch and tenant eligibility. Verify revocation.
2. Test admin selection, save, publication and rollback with mixed workers. Exercise API, Worker and Workspace together for child approvals, reconnects, expired leases and duplicate responses.
3. Validate with an authorized model provider in an isolated tenant. Measure latency, failures, recovery and cleanup. Review isolation and audit evidence before a separate production decision.
4. For rollback, drain or cancel runs, republish CLI configurations, clear AGENT_CODEX_VALIDATION_TENANTS and restart API and workers. Start fresh CLI conversations. Preserve existing audit records.

Apply migration 0117_runtime_controls in development. Configure the same trusted and validation tenant intersection and Codex 0.177.0 on API and workers. Every online worker must pass the probe.

The backend suite passed 134 cases on each of three runs. After adding live steering before cancellation, all three real binary tests passed separately with a loopback Responses fixture. Approval and question tests use simulated RPC. Workspace passed 15 browser tests and built successfully. Admin type checking, build and translation checks passed. Repeat final checks and review untracked files before committing. See the [Chinese handoff](codex-app-server-p3-handoff.md) for test commands and source paths.
