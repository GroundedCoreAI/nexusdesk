# Sandbox v2 · Phase 9 · Rehearse remote-only cutover and rollback — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2, 5, 6 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`Dockerfile`](../../../../Dockerfile) | Remove local Codex dependency after consumer review |
| [`deploy/quickstart/compose.yaml`](../../../../deploy/quickstart/compose.yaml) | Retire Codex-only exceptions |
| [`deploy/production/compose.yaml`](../../../../deploy/production/compose.yaml) | Restrict routing and credentials |
| [`scripts/deploy-production.sh`](../../../../scripts/deploy-production.sh) | Preserve cleanup through migrations |
| [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) | Reject unsafe legacy selector values |
| [`backend/src/agent_platform/applications/platform_runtime/runtime_composition.py`](../../../../backend/src/agent_platform/applications/platform_runtime/runtime_composition.py) | Wire qualified remote routes only |

## Data and migration

Keep 0123 and 0124 records intact. Run additive migrations through the production migrate service. Record release SHA, endpoint, image set, policy, protocol support, tenant batch and revocation criteria. Verify live head and prior-reader compatibility.

## Control flow

Inventory local launch paths and ensure Quickstart and production refuse local execution even during rollback. Rehearse first with defaults off, then with isolated grants. Check the existing Docker-specific untrusted tenant validator before any change. Preserve offline calculation approval pins, revocation and receipts. Validate enabled optional features with their own qualified evidence. Keep unverified variants disabled.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Audit all consumers, replace local CLI readiness checks with remote qualification, remove app CLI packaging and Codex-only seccomp exceptions after validation. | Refuse unavailable or disabled routes. Keep non-Codex services operational. |
| FR-2 | Drain before changing pins, confirm active outcomes, preserve cleanup access and verify historic artifact reads. | Freeze uncertain reservations on the original endpoint. Never send old handles to the new endpoint. |
| FR-3 | Verify default-off deployment, tenant scope, grant withdrawal, isolated execution and database-only replay. Review enhanced runtime and egress compatibility separately. | Keep unapproved workloads disabled even after functional acceptance. |

## Configuration and evidence

AGENT_OPENSANDBOX_CODEX_ENABLED = false and AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED = false until independently approved. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Cutover, Recovery, Release controls |
| Integration | Isolated production-like Linux pair, retained test data, previous qualified release and blocked remote endpoint |
| Regression | Remote-only deployment rehearsal, rollback record and scope-specific release recommendation and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 6](../phase-6-interactive-development/05-acceptance-plan.md). Use isolated fixtures first. Freeze new attempts, drain or quarantine residual work and revoke temporary authority. Restore only an approved remote combination. With no compatible release, keep Codex disabled and maintain the original cleanup path. Never reverse migrations automatically.

### 2026-12-29 · P9-CM-02 isolated rehearsal

Exercise loss of the owner after command intent and operator drain in a separate
empty PostgreSQL database reachable only by a dedicated Unix socket. Four
independent recovery workers compete for cleanup. Run fixed TLS probes only,
with business admission off. Require one terminal receipt per attempt, rejection
of stale publication, verified destruction and no outstanding reservations.
This diagnostic cannot qualify storage limits or select a rollback release.
