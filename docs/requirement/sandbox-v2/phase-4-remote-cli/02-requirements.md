# Sandbox v2 · Phase 4 · Run Codex CLI remotely and measure readiness — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2.1, 3, 5 · [Roadmap](../README.md)

**Codex CLI 沙箱内执行与启动观测** · Run a bounded coding task in an exclusive sandbox and explain user-visible wait time.

## User stories

- **US-1** · As a digital employee, I want to edit and test code without executing generated commands in the NexusDesk app. (G-1)
- **US-2** · As a digital employee, I need to know when a required Skill or tool is missing before work starts. (G-2)
- **US-3** · As a digital employee, I want progress to distinguish a queued job from a slow model response. (G-3)

## Functional requirements

### FR-1 · Remote CLI

CLI 和子进程只在沙箱运行，远程异常不切回本机。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Run a Python edit and test, interrupt a second run, then disconnect Server |
| Behavior | Inject SDK dependencies in composition. Use a fixed in-image command, private CODEX_HOME and protected stdin. Bound event size, stderr and wall time. |
| Result | Correct exit and ordered events, cancellation verified and zero local spawns |
| Failure | Refuse absent pins, unavailable service and unsupported protocol with a safe code. |

### FR-2 · Skills and capabilities

技能按授权只读分发，工具清单只描述能力。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Stage a signed-off Skill then change its digest and remove one required binary |
| Behavior | Intersect engine, probed tool manifest, policy, published agent and current grants. Verify package version and digest before read-only staging. |
| Result | Only validated Skill files reach the attempt and blocked variants never execute |
| Failure | Fail before execution for missing required tools or modified packages. |

### FR-3 · Readiness

分别记录排队、分配、文件准备、Codex 就绪与模型首响。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Compare cached small-input and delayed-model executions in Run Inspector |
| Behavior | Emit truthful queue, allocation, healthy, input-ready, engine-ready and first-response timestamps. Separate total user wait from engine startup. |
| Result | First response delay changes the model metric without inflating readiness. No raw prompt in events |
| Failure | Show unavailable or unknown for missing events. Do not invent timing values. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_CODEX_ENABLED = false, AGENT_OPENSANDBOX_CODEX_IMAGE = empty until qualified |

Observe host and sandbox processes. Codex and every child run inside the bound instance. Disabled and failed remote routes never use the local runner. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Run a Python edit and test, interrupt a second run, then disconnect Server | Correct exit and ordered events, cancellation verified and zero local spawns | FR-1 |
| AC-2 | Stage a signed-off Skill then change its digest and remove one required binary | Only validated Skill files reach the attempt and blocked variants never execute | FR-2 |
| AC-3 | Compare cached small-input and delayed-model executions in Run Inspector | First response delay changes the model metric without inflating readiness. No raw prompt in events | FR-3 |
