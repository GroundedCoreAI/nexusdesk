# Sandbox v2 · Phase 6 · Support App Server and project continuity — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 5, 6 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_adapter.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_adapter.py) | Bind controls to the active turn |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_transport.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_transport.py) | Carry correlated bidirectional frames |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/interactions.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/interactions.py) | Reject mismatched approvals |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/session_storage.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/session_storage.py) | Restore filtered authorized session state |

## Data and migration

Reuse engine session binding and 0124 immutable versions. Store a validated project manifest and filtered rollout as separate private objects with schema version, owner and parent version. Do not persist caches, raw config, credentials or instance IDs as restore targets.

## Control flow

Bind the relay to one execution. Map child stdio frames to authenticated requests without exposing a public control port. Keep separate thread and project version references. On a new attempt restore only an allowed source tree and filtered session records. Invalidate stale pending approvals after restart. Record build result, changed files and test outcome in a private artifact manifest.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Authenticate the private relay to sandbox-local stdio. Correlate thread, turn, request and approval IDs before sending controls. | Reject stale or reordered approvals and close a lost channel with an explicit outcome. |
| FR-2 | Restore authorized sources to the writable project directory and run builds, tests and Git diff locally inside the instance. | Report failed tests accurately and exclude build caches and dependencies from exports. |
| FR-3 | Verify session owner, snapshot version and digest before restoring filtered state to a fresh private home and project tree. | Fail closed on version mismatch or lost authorization and preserve prior versions. |

## Configuration and evidence

AGENT_OPENSANDBOX_APP_SERVER_ENABLED = false, requires positive duplex evidence from phase 0. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Duplex turns, Project execution, Resume |
| Integration | Authenticated relay, two isolated project fixtures, pinned Git, Python and Node toolchain, two owners |
| Regression | A resumed coding session with reproducible changes and no inherited credentials and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md) and confirmed Phase 0 duplex support. Use isolated fixtures first. Drain interactive turns and disable the protocol. Retain readable project versions. Explicitly chosen CLI tasks may run independently, never as a hidden protocol switch.

## Line E revision · 2026-12-27

Use 0124 and attachments/projects.py for a schema-versioned source manifest referencing exact private attachment versions. Reauthorize all references and verify all bytes before handing a project to the restore client. Interactive rollout state is outside the file manifest.

### 2026-12-30 · Scoped App Server QA

Only explicitly listed tenant, business and workspace triples may enable the
interactive policy. The API registers descriptors from public pins. Management
and upload secrets remain worker-only. App Server dynamic tools can request a
bounded workbook transformation or export a flat source snapshot. The worker
validates the turn and live grant, stages data and invokes fixed guest commands.
No arbitrary host command, credentials or persistent native session is restored.
A failed or interrupted turn must never publish a successful artifact receipt.
