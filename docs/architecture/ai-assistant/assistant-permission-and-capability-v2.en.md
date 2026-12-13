# NexusDesk AI Assistant — Permission and Capability Summary

Tools requiring resource-level control use the shared platform evaluator after permission mapping, security review and verification.

| Item | Value |
|---|---|
| Version | 2.0 |
| Re-review alignment | 2026-12-04 |
| Status | Revised target design; implementation gated by Phase 0 |
| Full design | [Chinese full design](./assistant-permission-and-capability-v2.md) |
| Shared authorization baseline | [Authorization Architecture](../authorization/authorization-architecture.en.md) |

## 1. Responsibility boundary

This document defines Assistant identity binding, Profile constraints, capability discovery, Tool execution integration, handler data scope, and audit mapping. It does not define a second authorization engine or grant store.

The effective authorization chain is cumulative:

- L0: authenticated Principal and existing IAM/RBAC.
- L1: existing ExecutionPolicy/PolicyProvider capability/action decision.
- L2: optional exact-resource grant from the platform Authorization module.
- Profile/Agent Config: allowlist that can only narrow access.
- L3: trusted data scope enforced by the Capability Handler/repository.
- Runtime constraints: read-only mode, risk level, budget, and execution state.

No layer may be skipped. The LLM, Memory, Skill text, client payload, or Runtime Provider cannot grant authority.

## 2. First-phase Profiles and scope

Only three Profiles are in scope: customer-service staff, platform operations, and platform administrator. They are not equivalent to the existing fixed IAM roles. Resolve Profiles on the server using the authenticated user's permissions and current business/workspace context:

| Profile | Server-side eligibility | Scope |
|---|---|---|
| Customer-service staff | `operator`, `viewer`, or `admin` with both `ticket.read` and `conversation.read` | Current business/workspace; each Tool is checked separately |
| Platform operations | Existing role with `observability.read` | Platform runtime data only; no implied business-data access |
| Platform administrator | `admin`; management APIs separately require permissions such as `agent.manage` and `tool.manage` | Chat remains read-only in phase one |

A user may qualify for multiple Profiles. The Capabilities API returns the actual set for the current context; the frontend must not infer Profiles from role names.

The current tenant is the deployment boundary. Initial data scope is limited to the authenticated user, current business, and current workspace. Organization/department, team hierarchy, cross-business access, and cross-workspace defaults are not assumed.

## 3. Tool resource identity and grants

The Tool Registry's registered name is the canonical stable ID. Prefix it with `tool:` when constructing an authorization resource ID:

- Registry name: `customer.ticket.query`
- Grant resource ID: `tool:customer.ticket.query`

The mapping must be reversible and centrally implemented. A contract test must verify that every active Tool grant resolves to an active Tool Registry entry. Tool renames require a grant migration.

The single `resource_grants` schema, constraints, partial unique index, migration, and rollback are owned by the [Unified Authorization Architecture §6.2](../authorization/authorization-architecture.en.md). The Assistant must not create a duplicate grant table.

## 4. Capability discovery and context lifecycle

Expose a server-side capability endpoint such as `GET /api/v1/assistant/capabilities`. The frontend does not infer permissions. Resolve capabilities lazily and use a short-TTL cache with invalidation on permission or policy-version changes. Do not put Assistant capability resolution on the login critical path.

Do not create Authorization Context at login or when opening the Assistant. On the first submitted message, create a Session Authorization Baseline bound to the authenticated Principal, assistant, conversation, and business context. Each Run receives a persisted Per-Run Effective Authorization Snapshot. Workers restore it from durable server-side state. Context IDs are correlation references, not bearer tokens.

## 5. Tool execution and legacy-path closure

Every Tool invocation must pass through the platform-controlled execution boundary:

`Principal → Policy/Grant checks → confirmation/risk checks → ToolExecutionHarness → execution ledger → Handler`.

The existing direct/legacy Tool Gateway path identified by the review is an independent P0 security issue. Disable or remove it before Assistant Tools are enabled. A contract test must cover every entry point and assert both a policy decision and ledger record.

A synthetic `runtime:<run_id>` value may identify an execution process, but it must not replace the initiating user as the authorization Principal.

## 6. Handler data scope

Handlers derive business/workspace scope from trusted server-side context. Client and model-supplied IDs or filters are untrusted and may only narrow the server-derived scope. Do not fall back to tenant-only queries when a worker has lost request context; fail closed.

Add contract tests proving every query handler applies its required scope predicate and cross-business/workspace tests proving no unauthorized row is returned.

## 7. Skills, approvals, and audit

- Skill Library currently has no global runtime loading path. The first phase uses Agent Config publication and Tool snapshots. Skill dependencies are metadata/recommendations, not final authorization factors.
- The Approval state machine is not integrated with Tool/Run suspend-resume. Keep writes and approval gating out of the first phase; treat them as a separate P2 project.
- `audit_records` records administrative changes; `tool_calls` records Tool execution; `gateway_calls` records model-gateway calls. Correlate these through conversation, Run, Tool-call, and trace IDs rather than merging them into a duplicate ledger.

Apply field allowlists, redaction, result-size limits, and safe output rendering. Memory is not an authorization source.
