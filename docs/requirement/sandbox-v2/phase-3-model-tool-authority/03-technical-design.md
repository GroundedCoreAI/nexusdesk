# Sandbox v2 · Phase 3 · Mediate inference and external actions — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/core_platform/platform_services/model_gateway/codex_route.py`](../../../../backend/src/agent_platform/core_platform/platform_services/model_gateway/codex_route.py) | Resolve only published upstreams |
| [`backend/src/agent_platform/core_platform/agent_execution/credentials/broker.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/credentials/broker.py) | Issue and revoke scoped authority |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/workspace_bridge.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/workspace_bridge.py) | Replace loopback assumptions for remote runs |
| [`backend/src/agent_platform/core_platform/tool_gateway/ledger.py`](../../../../backend/src/agent_platform/core_platform/tool_gateway/ledger.py) | Verify operation deduplication |
| `backend/src/agent_platform/applications/platform_runtime/api/sandbox_gateway.py` (proposed) | Expose protected platform ingress only |

## Data and migration

Reuse published model bindings, existing grant, usage and tool ledgers with the attempt identity from 0123. Keep endpoint mapping server-side. No new schema planned. Verify durable deduplication before enabling writes. Block writes when a stable receipt cannot be guaranteed.

## Control flow

Place the inference and MCP ingress behind a private authenticated boundary separate from OpenSandbox management. Reuse the published route and broker. Never forward arbitrary headers or URLs. Treat task identity as observable by generated code. Validate audience, expiry and revocation at each request. Bind a write decision to canonical target and parameters. Check the ledger before retrying and expose only redacted receipts.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Resolve published provider at the platform. Bind short-lived identity to Run, attempt, sandbox, audience, budget and expiry. Stream only supported inference requests and meter usage. | Refuse arbitrary hosts, exhausted budgets or identity mismatch. |
| FR-2 | Expose authorized schemas to the sandbox via authenticated MCP. Recheck target, grant and risk at invocation. Bind approval to canonical arguments and operation ID. | Deny changed arguments and resolve unknown outcomes from the ledger. |
| FR-3 | Apply default-deny egress with distinct model and MCP destinations. Recheck live binding on every call and signal cancellation on withdrawal. | Terminate affected execution and redact failures. |

## Configuration and evidence

AGENT_OPENSANDBOX_CODEX_GATEWAYS_ENABLED = false. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Inference, Tool decisions, Revocation |
| Integration | Two tenants, private TLS endpoints, scripted streaming provider, mock business service and synthetic secret markers |
| Regression | Scoped provider usage and independently authorized MCP receipts and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 2](../phase-2-ownership-recovery/05-acceptance-plan.md). Use isolated fixtures first. Revoke active grants, stop issuing scoped identities and drain in-flight requests. Reconcile outstanding business receipts. Never restore direct provider access for sandbox clients.

## Revision · 2026-12-27

[Implementation decisions](08-implementation-breakdown.md) supersede the no-schema assumption. Migration 0123a_codex_gateway adds one grant per correlation with audience-specific digests, request reservations and usage totals, plus tenant/operation receipts bound to a canonical invocation. Reserve before external I/O. Treat interrupted writes as unknown until independent reconciliation. Only trusted platform code can record approval. Keep the existing broker for server-side provider secrets. Deploy two private HTTPS listeners with distinct DNS names and a deny-by-default workload policy. Do not mount them on Quickstart's public API.

The launcher pins the SDK policy digest for two dedicated RFC1918 IPv4 addresses on TCP 443 (use IP SAN certificates in place of DNS names). Heartbeat and success publication in codex_runs.py also recheck granted attempts, since a workload may go silent after withdrawal. Existing attempts without grants retain their Phase 2 behavior.

Pin the runtime lease epoch separately from the instance epoch because runtime takeover can occur before sandbox recovery. Require both on dispatch and terminal publication. Use ExecutionPolicy and a reviewed resource adapter for tool resolution and target authorization. No unrestricted HTTP adapter is registered.
