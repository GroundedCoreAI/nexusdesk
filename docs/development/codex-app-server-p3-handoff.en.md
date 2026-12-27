# Codex App Server P3 handoff

Admin integration passed. Production remains locked.

The Host supports duplex stdio, live execution events and interruption. The Workspace adds turn-bound approvals, answers and steering. Only pwd and ls in the current working directory qualify for one-time approval. Writes, network grants and secret questions are denied. Persistent threads resume in fresh workspaces with authorized inputs. Idle bindings expire after 24 hours. The admin form supports protocol, approval, interaction, session and timeout settings.

## P3.7 acceptance

All 178 targeted backend tests passed. A separate run of three App Server delegation cases including revocation also passed. Console build, translations, architecture checks and Ruff passed.

Team discovery, diagnostics, submission and continuation now check the selected protocol. Tests cover mixed worker versions, single, serial and parallel delegation with simulated results, and revocation after discovery. A revoked tenant cannot use cached employee or team IDs to submit work.

Three authorized fixed requests were used. The first tested DeepSeek Responses connectivity. A local relay then supplied two real SSE responses to Codex 0.177.0 in an isolated Linux environment. The first output matched and a new process resumed the same thread with a fresh storage record. Time to the first upstream chunk was 569 ms and 257 ms. These samples do not establish end-user latency or reliability. The relay replaced the outgoing body with a fixed prompt. It did not forward history, tool definitions or business data. Do not repeat paid requests in CI.

## Remaining work

1. Obtain fresh authorization before testing native gateway payloads, credentials, model context and tool calls. Stop the trial on cross-tenant leakage, unauthorized actions, stale approvals or orphan processes. Production requires separate review and a change to the development gate.
2. Exercise API, Worker and Workspace together for child approvals, reconnects, expired leases and duplicate responses.
3. Validate the full gateway path in an isolated tenant. Measure latency, failures, recovery and cleanup. Review isolation and audit evidence before a separate production decision.
4. For rollback, drain or cancel runs, republish CLI configurations, clear AGENT_CODEX_VALIDATION_TENANTS and restart API and workers. Start fresh CLI conversations. Preserve existing audit records.

Apply migration 0118_avatar_controls_merge in development. Configure the same trusted and validation tenant intersection and Codex 0.177.0 on API and workers. Every online worker must pass the probe.

The backend suite passed 134 cases on each of three runs. After adding live steering before cancellation, all three real binary tests passed separately with a loopback Responses fixture. Approval and question tests use simulated RPC. Workspace passed 15 browser tests and built successfully. Admin type checking, build and translation checks passed. Repeat final checks and review untracked files before committing. See the [Chinese handoff](codex-app-server-p3-handoff.md) for test commands and source paths.

## P3.6 admin integration

Playwright exercised the console against FastAPI and isolated PostgreSQL with a real Codex 0.177.0 capability probe. It covered switching through React, resetting approvals, pinning the version, saving and reloading settings, publishing, switching to CLI and restoring both historical versions without overwriting the draft. A simulated older worker blocked App Server rollback with HTTP 409 until its heartbeat expired. CLI rollback remained available. No external model was invoked.

Run `python -m pytest tests/test_codex_admin.py -q` in backend against a dedicated migrated test database. For frontend set E2E_BASE_URL to the disposable console on 127.0.0.1, ND_CODEX_TEST_TOKEN to the fixture admin token and ND_CODEX_TEST_PROFILE to the only eligible published v1 chat profile with tool calling. Run `npm run test:e2e -- codex-app-server.spec.ts --trace=off`. This creates an employee and versions. Dispose of the test database afterward.
