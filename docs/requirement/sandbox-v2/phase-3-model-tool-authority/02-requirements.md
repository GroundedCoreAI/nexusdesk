# Sandbox v2 · Phase 3 · Mediate inference and external actions — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

**模型代理、MCP 与授权** · Keep durable secrets off the workload and retain control over every external effect.

## User stories

- **US-1** · As a tenant administrator, I want model access limited to my published selection and budget without distributing provider credentials. (G-1)
- **US-2** · As a tenant administrator, I want a write approval to apply only to the exact operation I reviewed. (G-2)
- **US-3** · As a tenant administrator, I need access withdrawal to apply to a running task before its next request. (G-3)

## Functional requirements

### FR-1 · Inference

模型请求走受限推理入口，长期凭证不进入沙箱。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Stream a synthetic answer then attempt a different model and tenant |
| Behavior | Resolve published provider at the platform. Bind short-lived identity to Run, attempt, sandbox, audience, budget and expiry. Stream only supported inference requests and meter usage. |
| Result | Only the allowed request reaches the provider and usage is attributed to the correct Run |
| Failure | Refuse arbitrary hosts, exhausted budgets or identity mismatch. |

### FR-2 · Tool decisions

按任务分发 MCP 工具，业务写操作按参数审批并防重。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Request an approved mock write twice, then edit its parameters |
| Behavior | Expose authorized schemas to the sandbox via authenticated MCP. Recheck target, grant and risk at invocation. Bind approval to canonical arguments and operation ID. |
| Result | One effect, one durable receipt and a fresh approval required for changed parameters |
| Failure | Deny changed arguments and resolve unknown outcomes from the ledger. |

### FR-3 · Revocation

执行中撤权立即阻断新请求，沙箱不能直连平台内部服务。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Revoke mid-turn and inspect observer and tool receipts |
| Behavior | Apply default-deny egress with distinct model and MCP destinations. Recheck live binding on every call and signal cancellation on withdrawal. |
| Result | No subsequent authorized call, direct management access or late publication |
| Failure | Terminate affected execution and redact failures. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_CODEX_GATEWAYS_ENABLED = false |

Inspect requests, logs, artifacts and child environments. No upstream or management key appears. Simulation and replay issue zero live operations. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Stream a synthetic answer then attempt a different model and tenant | Only the allowed request reaches the provider and usage is attributed to the correct Run | FR-1 |
| AC-2 | Request an approved mock write twice, then edit its parameters | One effect, one durable receipt and a fresh approval required for changed parameters | FR-2 |
| AC-3 | Revoke mid-turn and inspect observer and tool receipts | No subsequent authorized call, direct management access or late publication | FR-3 |
