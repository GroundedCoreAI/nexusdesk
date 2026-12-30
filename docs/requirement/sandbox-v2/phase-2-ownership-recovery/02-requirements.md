# Sandbox v2 · Phase 2 · Own and recover sandbox attempts — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

**实例归属、配额与故障恢复** · Assign each execution one owner and preserve safe cleanup through faults.

## User stories

- **US-1** · As a runtime operator, I need competing workers to agree on a single instance for each attempt. (G-1)
- **US-2** · As a runtime operator, I need to recover after losing a response without duplicating work or deleting another tenant’s instance. (G-2)
- **US-3** · As a runtime operator, I need cancellation to stop late output and retain capacity holds until cleanup is verified. (G-3)

## Functional requirements

### FR-1 · Reservation

每次执行独占实例，先持久化意图再创建，多个 Worker 不能重复领取。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Race two workers for one attempt and queue a second at capacity |
| Behavior | Bind actor, tenant, business, workspace and Run. Atomically reserve capacity and intent before SDK create. Recheck returned identity and limits before use. |
| Result | One create receipt for the winning attempt, no instance for a cancelled queue entry |
| Failure | Queue within deadline or cancel. Refuse conflicting fingerprints. |

### FR-2 · Uncertain effects

创建或执行回执丢失时先核对归属，禁止盲目重试。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Drop create and command acknowledgements separately and restart the owner |
| Behavior | Reconcile all result pages by original deployment and correlation. Adopt only a unique verified match. Fence lost leases by epoch. |
| Result | No second create or repeated effect, no sentinel deletion, stale epoch rejected |
| Failure | Quarantine ambiguous attempts. Never repeat an uncertain command. |

### FR-3 · Termination

撤销、超时和清理状态分别追踪，未知占用继续计入配额。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Cancel a long job, drop destroy acknowledgement and query original endpoint |
| Behavior | Revoke identity, interrupt, stop result publication and verify absence after destroy. Reconcile on restart. |
| Result | One terminal event. Capacity returns only on confirmed absence, with no late result |
| Failure | Preserve the terminal result and alert on unknown cleanup. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_CODEX_MAX_ACTIVE = 1 initially per deployment, production dispatch still off |

Migrate clean and populated databases. Preserve the 0114 index and verify a stale worker cannot finalize another attempt. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Race two workers for one attempt and queue a second at capacity | One create receipt for the winning attempt, no instance for a cancelled queue entry | FR-1 |
| AC-2 | Drop create and command acknowledgements separately and restart the owner | No second create or repeated effect, no sentinel deletion, stale epoch rejected | FR-2 |
| AC-3 | Cancel a long job, drop destroy acknowledgement and query original endpoint | One terminal event. Capacity returns only on confirmed absence, with no late result | FR-3 |
