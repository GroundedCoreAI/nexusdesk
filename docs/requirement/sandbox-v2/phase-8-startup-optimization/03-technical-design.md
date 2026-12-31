# Sandbox v2 · Phase 8 · Optimize allocation with optional clean standby — Design

> Proposed · 2026-12-27 · P1 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2.1, 4.1, 5 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) | Bound standby and queue budgets |
| [`backend/src/agent_platform/core_platform/agent_execution/events/diagnostics.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/events/diagnostics.py) | Report segmented startup timing |
| [`backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/jobs.py`](../../../../backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/jobs.py) | Keep offline reservations isolated |
| `backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/codex_pool.py` (proposed) | Use SDK pooling and reconcile uncertain claims |

## Data and migration

Keep 0123 attempt ownership authoritative, with a distinct pre-claim intent. Qualify SandboxPoolAsync and shared state for atomic claims, TTL and crash reconciliation before enabling it. No new schema assumed. If correlation is insufficient, keep max_idle zero and record the gap.

## Control flow

Measure before activating a standby. For cached images, no queue and inputs up to 1 MiB, track an exploratory P95 of 10 seconds from allocation start until both staged inputs and engine readiness. Count first model response and user wait separately. Assess idle cost and hit rate. Test the SDK acquire policy explicitly because automatic direct creation on store failure can violate ownership. Prewarm only blank instances. If no benefit is shown, leave production at zero idle.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Compare queue, allocation, input, engine and model times. Prepare the authorized list during allocation, but transfer only after ownership verification. | Missing telemetry stays unknown. Do not enable pooling from an aggregate wait time. |
| FR-2 | Partition by deployment, digest, resources and policy. Verify health, remaining lifetime and atomic claim before injecting any user data. | Reject stale instances and drain old versions. Disable when exclusivity cannot be proven. |
| FR-3 | Disable uncontrolled SDK fall-through. Only a confirmed empty pool allows on-demand creation within shared quota. Queue excess with cancellation. | On store loss or uncertain claim block duplicate allocation, reconcile and report degraded status. |

## Configuration and evidence

AGENT_OPENSANDBOX_MAX_IDLE = 0, trial 1 for one busy production configuration only. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Measurement, Single-use standby, Pool exhaustion |
| Integration | Two Workers, shared atomic claim state, one pinned policy group, cancellation and store outage fixtures |
| Regression | Segmented timing report and a decision to retain zero idle or enable a bounded trial and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md). Use isolated fixtures first. Set maximum idle to zero, drain obsolete blank instances by verified ownership, allow active runs to finish and reconcile unknowns. Retain on-demand OpenSandbox execution when safe.
