# NexusDesk Authorization Architecture — Quick Reference

| Item | Value |
|---|---|
| Document type | Platform authorization architecture |
| Version | 2.0 |
| Re-review | 2026-12-04 |
| Status | Approved target architecture; implementation remains phase-gated |
| Authoritative design | [Full architecture baseline](./authorization-architecture.md) |
| Review record | [Authorization Architecture Review](./authorization-architecture-review.md) |

## 1. Purpose and decision

NexusDesk extends its existing authorization model incrementally. It does **not** introduce a general-purpose ABAC engine, policy DSL, or second IAM system.

The cumulative authorization model is:

1. **L0 — Identity/RBAC:** authenticated user, existing roles, and existing permission points.
2. **L1 — Capability/action:** existing `ExecutionPolicy` and `PolicyProvider`.
3. **L2 — Resource grant:** optional exact-resource USER/ROLE grants, owned by the platform Authorization module.
4. **Profile/Agent Config:** a capability allowlist that can only restrict access.
5. **L3 — Data scope:** server-enforced business/workspace predicates in Capability Handlers and repositories.

Every applicable layer must allow execution. Missing identity, invalid context, missing grant, unresolved resource, or failed scope validation means deny.

## 2. Minimal resource grant contract

Phase 1 must not invent its own schema. Use one focused `resource_grants` table:

| Field | Requirement |
|---|---|
| `id` | Immutable UUID |
| `tenant_id` | Deployment/tenant boundary |
| `subject_type`, `subject_id` | `ROLE` or `USER`; existing role key or immutable user ID |
| `resource_type`, `resource_id` | Resource namespace and stable, business-readable key; internal UUID remains a separate registry reference |
| `action` | Narrow action such as `INVOKE` |
| `effect` | `ALLOW` or `DENY`; DENY takes precedence |
| `status` | `ACTIVE`, `REVOKED`, `EXPIRED`, `DISABLED` |
| `policy_version` | Positive monotonic version for cache invalidation |
| `created_by`, `updated_by` | Administrative actor IDs |
| `created_at`, `updated_at` | UTC timestamps |
| Optional metadata | `reason`, `expires_at`, `revoked_by`, `revoked_at` |

A partial unique index prevents duplicate active records for the same tenant, subject, resource, action, and effect. Including effect allows an ALLOW and explicit DENY to coexist; the evaluator always applies DENY precedence. Check constraints reject unsupported subjects. The complete logical PostgreSQL DDL, indexes, migration sequence, and rollback rules are in §6.2 of the full baseline. The evaluator checks `expires_at` on every decision, and grant administration transitions expired ACTIVE rows to `EXPIRED` before inserting a replacement so the partial-unique-index invariant is preserved.

Grant administration writes to the existing `audit_records`. Execution decisions remain associated with the existing execution ledgers; do not create a duplicate general audit store.

## 3. Canonical Tool resource IDs

Use stable, business-readable Tool keys such as `tool:customer.ticket.lookup` and
`tool:knowledge.search`. The `resource_type` and `resource_id` are stored separately.
Resolve the complete key through an explicit exact mapping to the Tool Registry; do not
split or transform strings to infer the Registry UUID. Keep the UUID as a separate
internal reference for joins and integrity checks. Key changes require an audited
authorization migration.

Phase 1 grants cover reviewed query-only Tools for business data, knowledge search
invocation, platform runtime data, and implemented alert queries. They do not grant
write, execution, approval, or document-level content access. A knowledge search Tool
grant authorizes invoking that Tool only; it does not constitute document ACL.

## 4. Verification

Exercise one representative internal usage cycle (target: five business days). If volume
is low, use agreed scenarios and record the limitation. Any unexplained new allow,
principal/scope mix-up, or execution bypass is a defect to fix before the slice is
accepted. Explainable extra denies may be fixed or explicitly accepted by the
authorization owner.

## 5. Principal and execution boundary

The authenticated Principal must be durably propagated through:

`Request → Conversation → Run → Worker → ToolExecutionContext → PolicyContext → Handler`.

A synthetic `runtime:<run_id>` actor may identify the process for execution telemetry, but it must never replace the initiating user for authorization. Client input, LLM output, Runtime Providers, and Context IDs are not trusted identity credentials.

ReAct, Codex CLI, App-Server, and future Runtime Providers do not make authorization decisions. Workers inherit the persisted per-Run authorization snapshot and cannot widen it. Sandbox isolation is not business authorization.

All Tool execution paths must pass through policy, confirmation requirements, and the execution ledger. The legacy direct Tool Gateway path is an independent P0 security defect and must be closed before the assistant Tool slice is enabled.

## 6. Data scope and Knowledge ownership

The current tenant is a deployment boundary. The initial supported data scopes are the authenticated user, current business, and current workspace. Do not assume organization/department models, cross-tenant switching, or database RLS.

Handlers must derive scope from trusted server-side context. Model-generated filters may narrow but never broaden that scope.

Knowledge Center owns document ACL storage, inheritance, retrieval filtering, and revocation. The Authorization module provides the shared decision contract and delegates to Knowledge. Collection is not currently a first-class Knowledge entity: no Collection grants may be created until the Knowledge owner decides whether it maps to a folder, Knowledge Base, or a future entity. This open mapping does not block Tool-only authorization.

## 7. Authorization Context lifecycle

Do not create an Authorization Context at login or when opening the Assistant UI.

- First user message: create a Session Authorization Baseline bound to the authenticated user, assistant, conversation, and business context.
- Each Run: create or refresh a persisted Per-Run Effective Authorization Snapshot.
- Worker restart/retry: restore the same Run snapshot from durable server-side state.
- Every Tool call: revalidate principal, bindings, policy version, applicable grant, and handler scope.

A Context ID is a correlation reference, not a bearer token. Missing, expired, or mismatched context fails closed.

## 8. Rollout and implementation gates

1. Add the table and indexes with an Alembic migration; do not migrate existing permissions automatically.
2. Populate only reviewed read-only Tool grants. The reviewed baseline ships with the application and is applied by the process at startup, so a fresh deployment is authorized out of the box.
3. Close every Phase 0 bypass, propagate the Principal, complete the Tool key mapping, and cover the negative cases before the slice is accepted. For the initial internal rollout, exercise one representative usage cycle (target five business days); if volume is low, use agreed scenarios and record the limitation. Any unexplained new allow, principal/scope mix-up, or bypass is a defect to fix.

The resource-grant decision is always evaluated, recorded and applied: authorization is a baseline platform capability, so no configuration may stage, gate or disable it. Rollback happens through a release or migration that retains grant and audit data. Never restore an insecure legacy execution path.

## 9. Architecture decisions

- **ADR-021:** add thin exact-resource grants without replacing ExecutionPolicy. This supersedes only the broad reading of AI Assistant review D4 that would prohibit all resource-level grants; D4 still prohibits generic ABAC.
- **ADR-022:** defer ORGANIZATION and DEPARTMENT subjects until identity and membership models exist.
- **ADR-023:** Knowledge Center owns Document ACL.

## 10. Related documents

- [AI Assistant overall architecture](../ai-assistant/nexusdesk-ai-assistant-v2.en.md)
- [AI Assistant permission and capability](../ai-assistant/assistant-permission-and-capability-v2.en.md)
- [Platform observability](../ai-assistant/platform-observability-v2.en.md)
- [Agent Execution Platform v2](../agent-execution-platform-v2.en.md)
