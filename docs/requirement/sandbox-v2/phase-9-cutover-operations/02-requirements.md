# Sandbox v2 · Phase 9 · Rehearse remote-only cutover and rollback — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2, 5, 6 · [Roadmap](../README.md)

**生产切换、回滚与旧链路退出** · Remove local Codex launch from the supported deployment while preserving unrelated services and recoverability.

## User stories

- **US-1** · As a release owner, I want the deployment to refuse local execution even during an outage. (G-1)
- **US-2** · As a release owner, I need a reversible release that preserves in-flight ownership and earlier deliverables. (G-2)
- **US-3** · As a release owner, I need to distinguish functional acceptance from permission to enable a production tenant. (G-3)

## Functional requirements

### FR-1 · Cutover

撤下应用内 Codex 和本地启动入口，保留其他引擎需要的能力。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Inspect both deployment images and disconnect OpenSandbox during a Run |
| Behavior | Audit all consumers, replace local CLI readiness checks with remote qualification, remove app CLI packaging and Codex-only seccomp exceptions after validation. |
| Result | No app-side Codex binary or spawn, unrelated ReAct remains available |
| Failure | Refuse unavailable or disabled routes. Keep non-Codex services operational. |

### FR-2 · Recovery

演练在途任务排空、损失回执和回滚，保留原端点清理能力。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Roll forward and back with an active task and an unconfirmed destroy |
| Behavior | Drain before changing pins, confirm active outcomes, preserve cleanup access and verify historic artifact reads. |
| Result | No duplicate side effect, no lost record and a disabled route if no qualified release exists |
| Failure | Freeze uncertain reservations on the original endpoint. Never send old handles to the new endpoint. |

### FR-3 · Release controls

独立评审生产和不可信多租户放行，回放与业务模拟无真实调用。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Exercise a controlled batch, revoke it, run reviewed offline calculation, simulation and replay |
| Behavior | Verify default-off deployment, tenant scope, grant withdrawal, isolated execution and database-only replay. Review enhanced runtime and egress compatibility separately. |
| Result | Only scoped attempts dispatch. Calculation contract preserved, no new simulation or replay calls |
| Failure | Keep unapproved workloads disabled even after functional acceptance. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_CODEX_ENABLED = false and AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED = false until independently approved |

Prove host process inventory, applied resource and egress limits, independent rollback, historical reads and no wider grants after upgrade. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Inspect both deployment images and disconnect OpenSandbox during a Run | No app-side Codex binary or spawn, unrelated ReAct remains available | FR-1 |
| AC-2 | Roll forward and back with an active task and an unconfirmed destroy | No duplicate side effect, no lost record and a disabled route if no qualified release exists | FR-2 |
| AC-3 | Exercise a controlled batch, revoke it, run reviewed offline calculation, simulation and replay | Only scoped attempts dispatch. Calculation contract preserved, no new simulation or replay calls | FR-3 |
