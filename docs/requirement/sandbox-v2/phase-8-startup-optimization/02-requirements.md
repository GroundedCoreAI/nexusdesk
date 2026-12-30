# Sandbox v2 · Phase 8 · Optimize allocation with optional clean standby — Requirements

> Proposed · 2026-12-27 · P1 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2.1, 4.1, 5 · [Roadmap](../README.md)

**启动优化与可选空白预热池** · Reduce idle wait without reusing user instances or hiding capacity costs.

## User stories

- **US-1** · As a deployment operator, I need to identify the slow part of startup before paying for standby capacity. (G-1)
- **US-2** · As a deployment operator, I want a ready instance that has never received another user’s data. (G-2)
- **US-3** · As a deployment operator, I need bursts and cancellations to respect the same quota as ordinary work. (G-3)

## Functional requirements

### FR-1 · Measurement

先按缓存、文件大小和模型延迟定位瓶颈，无收益时保持零预热。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Compare cached small input, larger file transfer and delayed model fixtures |
| Behavior | Compare queue, allocation, input, engine and model times. Prepare the authorized list during allocation, but transfer only after ownership verification. |
| Result | P50 and P95 dimensions are interpretable, user wait is separate and Quickstart keeps zero idle |
| Failure | Missing telemetry stays unknown. Do not enable pooling from an aggregate wait time. |

### FR-2 · Single-use standby

仅预热没有用户数据的空白实例，独占领取后用完销毁。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Race workers for one standby and inspect before staging and after completion |
| Behavior | Partition by deployment, digest, resources and policy. Verify health, remaining lifetime and atomic claim before injecting any user data. |
| Result | One owner, no preloaded user material, used instance destroyed and never reissued |
| Failure | Reject stale instances and drain old versions. Disable when exclusivity cannot be proven. |

### FR-3 · Pool exhaustion

仅明确空池时允许按配额新建，领取不明时冻结并核对。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Exercise a miss, queue cancellation, state store loss and a lost claim response |
| Behavior | Disable uncontrolled SDK fall-through. Only a confirmed empty pool allows on-demand creation within shared quota. Queue excess with cancellation. |
| Result | No duplicate instance, no bypass of quota and no user data in a disputed instance |
| Failure | On store loss or uncertain claim block duplicate allocation, reconcile and report degraded status. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_MAX_IDLE = 0, trial 1 for one busy production configuration only |

Reconcile every idle, claimed, draining and unknown instance against the shared budget. No completed instance returns to idle. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback. Timing values are optimization observations only.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Compare cached small input, larger file transfer and delayed model fixtures | P50 and P95 dimensions are interpretable, user wait is separate and Quickstart keeps zero idle | FR-1 |
| AC-2 | Race workers for one standby and inspect before staging and after completion | One owner, no preloaded user material, used instance destroyed and never reissued | FR-2 |
| AC-3 | Exercise a miss, queue cancellation, state store loss and a lost claim response | No duplicate instance, no bypass of quota and no user data in a disputed instance | FR-3 |
