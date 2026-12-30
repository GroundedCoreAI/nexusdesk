# Sandbox v2 · Phase 2 · Own and recover sandbox attempts — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/migrations/versions/0114_sandbox_jobs.py`](../../../../backend/migrations/versions/0114_sandbox_jobs.py) | Preserve the calculation reservation index |
| [`backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/jobs.py`](../../../../backend/src/agent_platform/core_platform/platform_services/integrations/sandbox/jobs.py) | Reuse intent and reconciliation patterns without widening the calculation contract |
| [`backend/src/agent_platform/core_platform/agent_execution/reliability/ownership.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/reliability/ownership.py) | Fence late worker writes |
| `backend/migrations/versions/0123_codex_sandbox_runs.py` (proposed) | Persist scoped attempts and cleanup |

## Data and migration

Proposed 0123_codex_sandbox_runs after 0122_sandbox_wiki_merge. Store scope, Run, execution_id, attempt, unique correlation, epoch, lease, immutable deployment, private handle, pins, deadlines and independent execution and cleanup states. Unique execution_id plus attempt and unique bound deployment plus handle. Reserve capacity in a short transaction. Perform SDK I/O outside locks.

## Control flow

Persist intent and a unique correlation before creation. Bind a private handle after checking image, metadata, lifetime and policy. Capture command intent before execution. A missing response triggers inspection rather than resubmission. Reconcile by original endpoint. A lease takeover increments the fencing epoch. Publish a terminal outcome once. Track cleanup independently through pending, unknown and verified. Apply CPU, memory, process, disk, output, time and concurrency limits before startup.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Bind actor, tenant, business, workspace and Run. Atomically reserve capacity and intent before SDK create. Recheck returned identity and limits before use. | Queue within deadline or cancel. Refuse conflicting fingerprints. |
| FR-2 | Reconcile all result pages by original deployment and correlation. Adopt only a unique verified match. Fence lost leases by epoch. | Quarantine ambiguous attempts. Never repeat an uncertain command. |
| FR-3 | Revoke identity, interrupt, stop result publication and verify absence after destroy. Reconcile on restart. | Preserve the terminal result and alert on unknown cleanup. |

## Configuration and evidence

AGENT_OPENSANDBOX_CODEX_MAX_ACTIVE = 1 initially per deployment, production dispatch still off. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Reservation, Uncertain effects, Termination |
| Integration | PostgreSQL, two Workers, disposable instances, unrelated sentinel and dropped-response fixture |
| Regression | Attempt and cleanup ledger with admission and recovery evidence and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 1](../phase-1-deployment-images/05-acceptance-plan.md). Use isolated fixtures first. Stop admissions and retain the reconciliation worker, records and capacity holds until absence is proven. Do not downgrade away unresolved rows.

## Implementation revision · 2026-12-27

The SDK 1.3.1 high-level launch flow can kill on attachment failure before ownership is checked. Use its lifecycle service directly with retries disabled. Require independent deployment and instance checks for controls missing from SandboxInfo. An empty list after uncertain creation keeps the hold. A single terminal outbox row revokes local authority atomically. A recovery sweep can finish cleanup with admissions disabled. See [implementation decisions](08-implementation-breakdown.md).

### Line B integration boundary

As confirmed on 2026-12-27, the actual SDK fault exercise waits for Line A. The SDK lifecycle approach above describes the future binding. This phase implements the internal LifecycleClient in codex_lifecycle.py and tests against synthetic observations. No endpoint, credentials or command text enter the ledger. The client deployment digest must identify one immutable service origin. The operator must supply identical quotas to workers on that deployment. The image pin uses AGENT_OPENSANDBOX_CODEX_IMAGE. The initial synthetic profile uses 2 CPU, 2048 MiB memory, 128 processes, 2048 MiB disk, 65536 output bytes and 180 seconds lifetime. These are proposed limits pending host validation.

The trusted dispatcher submits an Attempt, then calls allocate and execute with a trusted command callback. Only a successful fenced terminal transaction authorizes accepting the outcome. The callback must enforce the supplied deadline and output cap and must not publish results. Subsequent identity consumers must check the live owner, epoch, lease, deadline and revocation inside their authorization transaction. No external identity is issued here.

Run recovery_loop independently with admissions off during drain. A lost create receipt may be recovered synchronously using one verified match. After owner loss, an expired attempt becomes timed_out or uncertain. A unique orphan can then be adopted for cleanup only. Never resend commands. Inspect status and cleanup separately through CodexRuns.progress. Uncertain creation with no handle and no match requires operator investigation and continues to consume quota.
