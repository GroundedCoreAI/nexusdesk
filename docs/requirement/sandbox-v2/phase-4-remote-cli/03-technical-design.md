# Sandbox v2 · Phase 4 · Run Codex CLI remotely and measure readiness — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2.1, 3, 5 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/applications/platform_runtime/runtime_composition.py`](../../../../backend/src/agent_platform/applications/platform_runtime/runtime_composition.py) | Inject the sandbox transport |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/adapter.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/adapter.py) | Replace local CLI startup for the selected route |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/cli_exec.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/cli_exec.py) | Preserve fixed argv and protected input |
| [`backend/src/agent_platform/business_capabilities/skill_library/codex_packages.py`](../../../../backend/src/agent_platform/business_capabilities/skill_library/codex_packages.py) | Validate pinned packages |
| [`backend/src/agent_platform/core_platform/agent_execution/capability/resolver.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/capability/resolver.py) | Narrow effective capabilities |
| [`frontend/src/features/conversations/components/RunInspector.tsx`](../../../../frontend/src/features/conversations/components/RunInspector.tsx) | Render localized progress from events |
| `backend/src/agent_platform/core_platform/agent_execution/adapters/codex/sandbox_transport.py` (proposed) | Carry input, events, deadlines and cancellation over the SDK |

## Data and migration

Reuse 0123 and existing event envelope, outbox and usage records. Derive durations from server timestamps. Expose sanitized phases through existing Run details and localized labels. No new schema. Keep public handles opaque.

## Control flow

Compose the Codex adapter with a dedicated transport over the official SDK. The approved calculation stays in its own client. Select an execution-scoped path and private home, stage authorized packages read-only and permit writes only to project, temp and output. Propagate cancellation and translate SDK lifecycle events to existing envelope semantics. Display localized waiting reasons using actual server observations. Keep other engine defaults outside the Codex selector.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Inject SDK dependencies in composition. Use a fixed in-image command, private CODEX_HOME and protected stdin. Bound event size, stderr and wall time. | Refuse absent pins, unavailable service and unsupported protocol with a safe code. |
| FR-2 | Intersect engine, probed tool manifest, policy, published agent and current grants. Verify package version and digest before read-only staging. | Fail before execution for missing required tools or modified packages. |
| FR-3 | Emit truthful queue, allocation, healthy, input-ready, engine-ready and first-response timestamps. Separate total user wait from engine startup. | Show unavailable or unknown for missing events. Do not invent timing values. |

## Configuration and evidence

AGENT_OPENSANDBOX_CODEX_ENABLED = false, AGENT_OPENSANDBOX_CODEX_IMAGE = empty until qualified. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Remote CLI, Skills and capabilities, Readiness |
| Integration | Pinned image, real SDK, synthetic model and scoped Skill, Worker and Run Inspector |
| Regression | First controlled remote CLI trace and end-to-end startup timeline and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 3](../phase-3-model-tool-authority/05-acceptance-plan.md). Use isolated fixtures first. Disable new Codex attempts, retain cleanup and historical event readers. Restore only a previously qualified remote image. Other engines keep their registrations.
