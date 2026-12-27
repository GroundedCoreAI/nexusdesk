# NexusDesk AI Assistant — Overall Product and Architecture Summary

Recovery requires configuration rollback. The assistant has no separate deployment switches for the panel or individual profiles.

| Item | Value |
|---|---|
| Version | 2.0 |
| Re-review alignment | 2026-12-04 |
| Status | Revised target design; implementation gated by Phase 0 |
| Full design | [Chinese full design](./nexusdesk-ai-assistant-v2.md) |
| Permission design | [Permission and capability summary](./assistant-permission-and-capability-v2.en.md) |
| Observability design | [Platform observability summary](./platform-observability-v2.en.md) |
| Authorization baseline | [Unified Authorization Architecture](../authorization/authorization-architecture.en.md) |

## 1. Product position

NexusDesk AI Assistant is the platform-wide natural-language entry point. It is one logical assistant with role-appropriate Profiles, not a separate Agent implementation inside each business application.

The assistant reuses the existing Conversation, Run, Memory/Summary, Agent Execution, Model Gateway, Agent Config publication, and Tool snapshots. An Assistant Session may only be a thin reference to an existing Conversation; do not create a second message or Run persistence system.

## 2. First-phase scope

The first phase is a read-only vertical slice:

- Customer-service staff Profile.
- Platform-operations Profile.
- Platform-administrator Profile.
- Existing customer-service read-only queries.
- Existing PostgreSQL runtime/observability aggregates.
- Server-side capability discovery and evidence-card rendering.
- ReAct Engine only; Codex remains disabled for this phase.

Finance, operations, ITSM, customer-service manager/team views, write operations, approval gating, global Skill runtime, and an independent Metrics/Logs/Traces stack are out of scope.

Profiles are not IAM roles. Resolve them on the server using existing role permissions and business/workspace context:

| Profile | Server-side eligibility | Scope restriction |
|---|---|---|
| Customer-service staff | Existing `operator`, `viewer`, or `admin` role with both `ticket.read` and `conversation.read` | Current business/workspace only; each Tool is still checked individually |
| Platform operations | Existing role with `observability.read` | Platform runtime data only; no implied access to customer or ticket records |
| Platform administrator | Existing `admin` role; management APIs separately require permissions such as `agent.manage` or `tool.manage` | Assistant chat remains read-only in phase one |

A user may qualify for more than one Profile. The Capabilities API returns the actual Profile/Tool set for the current request context. The frontend must not infer it from role names. A Profile allowlist can only reduce the user's effective permissions.

## 3. Re-review decisions and constraints

1. **Skill runtime:** the global Skill Library is currently a management-plane capability, not a runtime loading path. Use Agent Config publication and Tool snapshots in the first phase. Skill resolution, instruction injection, and Profile binding are a separate project. Skill dependencies are recommendations/metadata, not authorization factors.
2. **Data scope:** the initial supported scope is the authenticated user, current business, and current workspace. Tenant means deployment. Do not assume organization/department hierarchy, cross-tenant switching, or row-level security.
3. **Approval:** the existing Approval state machine is not bound to Run/Tool-call suspend, approval, and resume. Keep the first phase read-only; approval gating and writes are a separate P2 project.
4. **Legacy Tool bypass:** direct execution paths that bypass policy and ledgers are an independent P0 security fix. Close them and add a contract test proving every Tool execution path records policy and ledger evidence before enabling assistant Tools.
5. **Observability:** first-phase queries reuse current PostgreSQL aggregates and execution ledgers. They share the business database fault domain. Prometheus, OpenTelemetry, independent log/trace storage, and a dedicated query service are a separate platform program, not a first-phase prerequisite.
6. **Answer integrity:** structured metric/table values are server-validated and passed through from Tool results. The LLM may explain values but must not rewrite them.
7. **Prompt-injection boundary:** Tool output, page context, Memory, and imported Skill text are untrusted data. Apply field allowlists, redaction, size limits, and safe rendering.

## 4. Authorization and execution

Follow the shared L0–L3 authorization model: existing Identity/RBAC, existing ExecutionPolicy, optional exact-resource grants from the platform Authorization module, Profile restrictions, and handler-enforced data scope.

Create no Authorization Context during login or Assistant UI initialization. The first submitted message creates a Session Authorization Baseline; every Run receives a persisted effective authorization snapshot. Workers restore the snapshot from trusted server-side state. Runtime Providers do not authorize users.

The assistant must not depend on a direct/legacy Tool Gateway path that bypasses policy, confirmation, or execution ledgers.

## 5. Conversation, concurrency, and output

Reuse `runtime_conversations`, `conversation_messages`, and `runtime_runs`. Define explicit behavior for concurrent requests, cancellation races, retries, and the existing one-active-Run-per-Conversation constraint. Use queue, reject, or fork semantics deliberately; do not allow UI entry points to create ambiguous concurrent execution.

The Answer Envelope separates structured evidence blocks from explanatory text. Metric/table payloads must match validated Tool results field by field. Tool errors and unavailable/stale/partial data must be represented explicitly rather than converted into fabricated healthy values.

## 6. Delivery gates

Before implementation, complete the repository's requirement lifecycle suite: business goal, requirements, technical design/contracts, test plan, and acceptance plan.

Phase 0 must verify current implementation, close legacy Tool bypasses, propagate the real Principal, test business/workspace isolation, validate Tool resource IDs, and verify failure/rollback behavior. Phase 1 delivers the read-only slice. Skill runtime, approval/write operations, and independent observability are separate projects with their own requirements and acceptance gates.
