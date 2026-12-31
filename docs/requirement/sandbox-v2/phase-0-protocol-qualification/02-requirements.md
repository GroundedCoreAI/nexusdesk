# Sandbox v2 · Phase 0 · Qualify the remote protocols — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

**远程执行可行性验证** · Identify which Codex protocols can safely run in a disposable instance.

## User stories

- **US-1** · As a runtime maintainer, I need proof that the exact deployment isolates tasks before I send any user file. (G-1)
- **US-2** · As a runtime maintainer, I need to know whether the CLI accepts private input and can be stopped safely. (G-2)
- **US-3** · As a runtime maintainer, I need an explicit interactive support verdict so an unsupported protocol stays disabled. (G-3)

## Functional requirements

### FR-1 · Isolation

验证固定镜像、网络隔离及实例归属，旧计算验收不能代替新验证。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Create a candidate and check the permitted model fixture and prohibited peer path |
| Behavior | Verify image, restricted egress, limits, expiry and authenticated management before transfer. |
| Result | Only the approved endpoint works and no management credential reaches the workload |
| Failure | Reject unknown ownership and deny an unqualified tuple. |

### FR-2 · CLI transport

验证 CLI 安全输入、实时事件、取消和销毁。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Run a fixed file task, observe an event before exit, then cancel a second run |
| Behavior | Feed synthetic input through stdin or an in-image fixed launcher and consume bounded JSON events. |
| Result | One correct file and exit, cancellation stops children and both instances are verified absent |
| Failure | Never put prompt or key in argv. Interrupt on deadline. |

### FR-3 · Duplex feasibility

验证 App Server 双向通信与断线行为，不能支持时明确关闭。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Round-trip an approval and interruption, then drop the channel |
| Behavior | Probe a private authenticated stdio relay for initialize, turn, approval and interrupt. |
| Result | Evidence identifies a usable duplex route or documents a blocked route with no local or CLI substitution |
| Failure | Record a reproducible blocker and disable the protocol on unsupported transport. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Trial | Test harness only, explicit disposable endpoint required |

Reconcile observed instance IDs with test intents. An unrelated sentinel must survive all fault cases. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Create a candidate and check the permitted model fixture and prohibited peer path | Only the approved endpoint works and no management credential reaches the workload | FR-1 |
| AC-2 | Run a fixed file task, observe an event before exit, then cancel a second run | One correct file and exit, cancellation stops children and both instances are verified absent | FR-2 |
| AC-3 | Round-trip an approval and interruption, then drop the channel | Evidence identifies a usable duplex route or documents a blocked route with no local or CLI substitution | FR-3 |
