# NexusDesk Authorization Architecture

| Item | Value |
|---|---|
| Document type | Platform authorization architecture baseline |
| Version | 2.0 |
| Status | Approved target architecture; implementation is gated by Phase 0 |
| Review baseline | [Authorization Architecture Review](./authorization-architecture-review.md) |
| Review date | 2026-12-04 |
| Scope | Existing IAM/RBAC, query-only Tool resource authorization, Knowledge document ACL (later phase), handler data scope, AI execution context |
| Related documents | [AI Assistant permission and capability](../ai-assistant/assistant-permission-and-capability-v2.md), [AI Assistant architecture](../ai-assistant/nexusdesk-ai-assistant-v2.md), [AI Assistant architecture review](../ai-assistant/ai-assistant-architecture-review.md), [Agent Execution Platform v2](../agent-execution-platform-v2.md) |

> This document defines the target architecture and migration path. It does not claim that the described capabilities are already implemented. The current repository baseline must be re-verified before each implementation phase.

---

## 1. Executive summary

NexusDesk should evolve authorization incrementally. The platform already has identity, three fixed RBAC roles, 36 permission points, `require_permission()`, `ExecutionPolicy`, `PolicyProvider`, Tool Gateway, ToolExecutionHarness, execution ledgers, and handler-level business scope predicates.

The target design therefore **does not introduce a general-purpose ABAC Policy Engine or replace the existing ExecutionPolicy**. It adds a thin resource-grant decision layer for resources that need explicit grants, while retaining the existing enforcement boundaries:

1. **Identity and RBAC** resolve the authenticated user and existing permission points.
2. **ExecutionPolicy / PolicyProvider** decide whether the current runtime capability/action may execute.
3. **Resource Authorization** decides whether the principal may access the specific Tool, Knowledge Base, Document, or other registered resource.
4. **Capability handlers** enforce row-level data scope using trusted server-side predicates such as business/workspace scope.

The layers are cumulative. A grant at one layer never bypasses another layer.

The first implementation slice is deliberately narrow: propagate the real user principal to the run and Tool execution path, close legacy bypasses, map existing permission points to reviewed query-only Tool resource grants, and run the new resource decision in shadow mode before enforcement. It excludes all write, execution, approval, and document-level content permissions.

Document ACL, organization/department grants, Metric authorization, Skill authorization, and Application/Tab authorization are later capabilities. They must not be represented as available until their owning runtime and enforcement points exist.

## 2. Goals and non-goals

### 2.1 Goals

- Preserve the existing IAM and RBAC source of truth.
- Close the gap between a signed-in user and the identity used by Tool execution.
- Add resource-level grants without replacing ExecutionPolicy or handler scope predicates.
- Make all Tool execution paths pass through policy enforcement and the execution ledger.
- Define a safe, phased path for Knowledge Center-owned document ACL and RAG filtering.
- Bind authorization state to user, tenant, assistant, conversation, and run.
- Create authorization context only when the user sends the first AI message.
- Keep authorization independent of the Agent Runtime Provider and Multi-Agent Engine.
- Keep the initial implementation read-only and avoid unnecessary infrastructure.

### 2.2 Non-goals

The first implementation does not include:

- A generic ABAC policy language, policy DSL, or standalone policy engine.
- A new IAM, role-management, or organization-management system.
- Organization/department grants before those identity models exist.
- A standalone Resource Registry or Authorization Context microservice.
- A new Assistant/Profile configuration database parallel to Agent Config.
- A Skill authorization runtime before the global Skill library is loaded by execution.
- A Metric Center permission model before a Metric Catalog and controlled query service exist.
- Write, delete, approval, shell, or high-risk operational actions.
- A Redis, Kafka, Celery, or other new infrastructure dependency.

## 3. Current implementation baseline and constraints

The following is the review-time repository baseline and must be rechecked against the target commit before implementation.

| Area | Current baseline | Architectural consequence |
|---|---|---|
| Identity/RBAC | Three fixed roles: `admin`, `operator`, `viewer`; 36 permission points; role is stored on `enterprise_users`; no dynamic role/permission tables | Reuse existing roles and permission points. Do not design a dynamic role editor as a prerequisite. |
| Route authorization | `require_permission()` exists; legacy role aliases remain in some routes | New paths should use canonical permission points; migration must inventory legacy checks. |
| ExecutionPolicy | Hard-coded role/action matrix; `Decision` has effect/reason/version; `PolicyProvider` has no resource ID or tool arguments | Keep this as capability/action authorization. Do not silently redefine its contract as a general resource policy engine. |
| Tool execution identity | Tool context currently uses synthetic `runtime:<run_id>`; policy path forces a synthetic `runtime` role | The authenticated principal must be persisted and propagated into Run, Worker, ToolExecutionContext, and PolicyContext. |
| Tool execution paths | Normal application/agent path uses PlatformTools, ExecutionPolicy, ToolExecutionHarness and ledger; HTTP tools and legacy/base runtime paths may bypass parts of this chain | Close all bypasses before enforcing new authorization. |
| Conversation ownership | Runtime conversation does not currently persist user/assistant ownership; RunRequest is minimal | Add durable ownership/binding before creating reusable authorization context. |
| Tenant/data scope | Single deployment tenant; business/workspace scope is enforced by application predicates, not database RLS; workers can lose request-bound scope | Keep current semantics: tenant is deployment boundary; business/workspace are the practical data scopes. Make worker scope explicit and fail closed. |
| Knowledge | KB, folder tree, document, version, chunk, and many-to-many KB/document links; no business Collection entity | Do not assume a Collection permission boundary exists. Map to the current folder model only after validating semantics, or defer it. |
| Document ACL | No document ACL or owner/visibility/subject/effect fields | Knowledge ACL is a later Knowledge Center capability, not a prerequisite for Tool-only authorization. |
| Vector stores | Current Milvus/pgvector filters do not represent document ACL | Do not claim document-level RAG isolation until vector filtering and PostgreSQL revalidation are implemented. |
| Metric Center | No Metric Catalog or dedicated Metric Query Service | Defer Metric-specific authorization. Existing observability aggregates remain separately guarded. |
| Application/Tab | Application entity exists; Tab is frontend-only | Do not grant Tab resources until a server-side resource contract exists. |
| Skill | Global Skill library is not loaded by the runtime | Use Agent Config/tool snapshots for the initial assistant slice; do not expose Skill grants as executable capabilities yet. |
| Cache/events | No Redis/Celery/Kafka/RabbitMQ baseline; in-process events and PostgreSQL mechanisms exist | Reuse PostgreSQL and existing event facilities. Do not require Redis for correctness. |
| Audit | `audit_records`, `tool_calls`, and `gateway_calls` have separate responsibilities | Extend existing ledgers or add one focused decision record; do not create a fourth overlapping audit store. |

Two existing configuration fields illustrate a general rule: a permission-like field that is not evaluated at the enforcement point is not a security control. Fields such as `knowledge_applications.access` or `SkillSafety.allowed_roles` must not be treated as effective authorization unless their runtime checks are implemented and tested.

## 4. Authorization model

### 4.1 Four cumulative layers

| Layer | Responsibility | Existing/new owner | Example |
|---|---|---|---|
| L0 — Identity and RBAC | Resolve authenticated principal and existing permission points | Existing Identity / Access Control | User has `customer.ticket.read` |
| L1 — Capability/action | Decide whether this execution may invoke a capability/action | Existing `ExecutionPolicy` / `PolicyProvider` | Current role may execute a read operation |
| L2 — Resource grant | Decide whether this principal may access this particular resource | New thin Resource Authorization component inside the modular monolith | User/role has INVOKE grant on `tool:customer.ticket.lookup` |
| L3 — Data scope | Restrict which rows/fields the handler may return | Existing capability handler and repository | Only current business/workspace tickets |

L2 is not a replacement for L1 or L3. The handler remains the final authority for business data scope. The resource evaluator must not become a generic policy language or duplicate handler-specific predicates.

### 4.2 Effective authorization

A request is executable only when every applicable layer allows it:

```text
Authenticated Principal
  AND Existing RBAC Permission
  AND ExecutionPolicy Allows Capability/Action
  AND Resource Grant Allows Resource/Action (when resource grants apply)
  AND Assistant/Agent Config Allows Capability
  AND Handler Data Scope Is Valid
  AND Runtime Constraints Allow Execution
```

The following are restrictions, not sources of additional authority:

- Agent Config / Assistant Profile capability allowlist.
- Session and run constraints.
- Runtime read-only mode, budget, and tool risk policy.

No assistant, session, worker, runtime provider, memory item, model output, or tool output can expand the user's permissions.

### 4.3 Decision algorithm

The resource-grant decision is intentionally simple and deterministic:

1. Resolve the principal from the authenticated server context. Missing or unauthenticated principal means DENY.
2. Validate tenant, business, workspace, assistant, conversation, and run bindings.
3. Verify that the resource exists, is active, and is owned by the expected module.
4. Collect grants for the user's current role and any explicitly configured user-level exception.
5. Apply matching explicit DENY before ALLOW.
6. Require at least one applicable ALLOW. No match means DENY.
7. Apply the Assistant/Agent Config allowlist and per-run constraints.
8. Return the decision plus obligations/metadata needed by the handler; the handler still enforces data scope.
9. On policy lookup or context validation failure, fail closed.

Initial subject types are **ROLE and USER only**. ORGANIZATION and DEPARTMENT are not accepted until the corresponding identity and membership models exist. Configuration APIs must reject unsupported subject types rather than storing ineffective grants.

Multiple current roles may contribute ALLOW grants. An applicable explicit DENY wins. User-level exceptions are exceptional, auditable grants/denials and must not become the normal administration path.

### 4.4 Actions and discovery

Do not require a separately granted `DISCOVER` permission for every resource. Discovery is derived from an actionable permission and the current Assistant/Agent Config allowlist.

For example:

- Tool discovery is derived from an effective `INVOKE` grant and the relevant RBAC permission.
- Knowledge discovery is derived from `SEARCH` or `READ`.
- Application access is derived from the corresponding server-enforced application permission.

An explicit discover-only grant may be added later only for a demonstrated use case. Resource discovery must not reveal the existence or metadata of resources the caller cannot use.

Initial actions are deliberately small:

| Resource | Initial action | Notes |
|---|---|---|
| Tool | `INVOKE` | Tool manifest separately declares access mode and side effects. |
| Knowledge Base | `SEARCH` | Existing KB visibility and access checks remain authoritative. |
| Document | `READ`, `SEARCH` | Later phase, owned by Knowledge Center. |
| Metric | `QUERY` | Later phase after Metric Catalog/service exists. |
| Skill | `USE` | Later phase after runtime loading exists. |
| Application / Tab | `ACCESS` | Later phase after server-side resource enforcement exists. |

Do not use broad wildcard resource grants in the initial implementation. Use exact immutable resource IDs. If patterns are introduced later, define a constrained grammar and require explicit review for broad namespaces.

## 5. Resource identity and registration

### 5.1 Stable resource IDs

Resource IDs are immutable, business-readable machine identifiers. Display names and localized labels are separate fields. Store `resource_type` separately from `resource_id`; do not parse authorization semantics by splitting IDs on punctuation. Each owning module defines a canonical key and resolves it to its internal primary key. Internal UUIDs may be stored as separate references, but are not the only human-facing authorization identifier.

For Tools, use a lowercase ASCII key with a fixed `tool:` type prefix and dot-separated namespace segments. Segments must match `[a-z0-9_-]+`; dots are separators only, and colon is reserved for the type prefix. Resolve the complete key through an exact registry mapping. Do not URL-decode, translate punctuation, split and reconstruct names, or guess an internal UUID.

Example:

```text
tool:customer.ticket.lookup
```

This key remains stable across display-name changes. Renaming a registered Tool key is an authorization migration and must update grants explicitly. The serialized resource reference is the pair `(resource_type, resource_id)`; if one string is required at an API or log boundary, use structured fields rather than ad hoc delimiter parsing.

For non-Tool resources, use a similarly stable, module-owned business key. Avoid repeating the type prefix inside `resource_id` unless an external serialized identifier requires it. UUIDs can remain internal references.

### 5.1.1 Tool resource ID mapping

The Authorization Tool key is a reviewed, stable business key mapped explicitly to a Tool Registry entry. It is not derived by transforming the Registry name. Keep the Registry UUID as an internal reference for joins and integrity checks. Initial mappings are:

```text
tool:{business_namespace}.{resource_name}
```

For example:

| Tool Registry name | Authorization resource ID | Scope |
|---|---|---|
| `ticket_lookup` | `tool:customer.ticket.lookup` | Read-only ticket lookup; business/workspace scope remains enforced by the handler |
| `knowledge_search` | `tool:knowledge.search` | Search invocation only; grants no document-level permission |
| `sample_operations_status` | `tool:platform.operations.status.read` | Include only after confirming active registration, read-only behavior, and scope |
| registered alert query Tool, if present | `tool:platform.alert.read` | Include only if implemented and read-only; do not pre-create a grant for planned Tools |

The mapping must be centralized and explicit. A grant is invalid if its resource key does not resolve to exactly one active Tool Registry entry or the stored Registry UUID does not match. Add a contract check for every active grant. Tool key changes are authorization migrations: update grants and audit the change; do not silently alias or reinterpret old IDs.

Other resource types must use the owning module's existing immutable identifier where available. The examples in this document are illustrative; they do not authorize creation of parallel resource IDs.

### 5.2 No standalone Resource Registry

Do not deploy a Resource Registry service. Prefer module adapters or database views as the source of resource metadata.

A materialized `auth_resource` projection is optional, not a prerequisite. Create it only for resource types that need indexed grants or discovery. It should not duplicate business resource records and must include at least:

- tenant/deployment scope where applicable;
- resource type and immutable resource ID;
- source module and source version;
- active/disabled/deleted lifecycle state;
- timestamps and reconciliation metadata.

Do not register every Document individually by default. Knowledge Center owns document metadata and ACL; the Authorization component should query the Knowledge authorization adapter for document decisions.

Resource lifecycle remains with the owning module. If a projection is used, synchronize it through existing in-process service calls initially; add an outbox/reconciliation mechanism only when reliability requirements justify it. Disabled, deleted, or missing resources must be denied at execution time.

## 6. Migration from existing RBAC and ExecutionPolicy

### 6.1 Permission mapping

Before writing new grants, inventory all 36 existing permission points and the five current ExecutionPolicy actions.

Create a version-controlled mapping table:

| Existing permission point | Resource type | Resource/action mapping | Enforcement point |
|---|---|---|---|
| Existing Tool-related permission | TOOL | Exact Tool resource + INVOKE | Tool Gateway |
| Existing Knowledge permission | KNOWLEDGE_BASE / DOCUMENT | SEARCH / READ, only when supported | Knowledge Center |
| Existing business permission | Business capability | Existing capability/action | ExecutionPolicy + handler |

The actual permission-point names must be copied from the target branch's canonical definitions; this architecture document does not invent or rename them.

### 6.2 Minimal L2 grant model — required before Phase 1

The first implementation must use one focused table, `resource_grants`. This is a grant store, not a generic policy DSL or a second IAM model.

| Field | Logical type | Required | Meaning |
|---|---|---:|---|
| `id` | UUID | Yes | Immutable grant record ID |
| `tenant_id` | string | Yes | Deployment/tenant boundary; one deployment is one tenant in the current model |
| `subject_type` | enum | Yes | `ROLE` or `USER` only in the initial phases |
| `subject_id` | string | Yes | Existing role key or immutable user ID |
| `resource_type` | string | Yes | Resource namespace, e.g. `TOOL` |
| `resource_id` | string | Yes | Exact immutable, business-readable resource key; for Tools use the reviewed `tool:<namespace>.<name>` key |
| `action` | string | Yes | Narrow action such as `INVOKE` |
| `effect` | enum | Yes | `ALLOW` or `DENY`; matching DENY takes precedence |
| `status` | enum | Yes | `ACTIVE`, `REVOKED`, `EXPIRED`, or `DISABLED` |
| `policy_version` | integer | Yes | Monotonic version used for cache invalidation and decision traceability |
| `reason` | text | No | Administrative justification |
| `expires_at` | timestamp | No | Optional expiry; expired rows are not effective |
| `created_by`, `updated_by` | string | Yes | Authenticated administrative actor IDs; set both to the creator on insert |
| `created_at`, `updated_at` | timestamp | Yes | UTC audit timestamps |
| `revoked_by`, `revoked_at` | string / timestamp | No | Revocation actor and time |

Required integrity rules:

- Check constraints restrict `subject_type`, `effect`, and `status` to the values above; reject ORGANIZATION and DEPARTMENT at the API boundary.
- A partial unique index prevents duplicate active grants for the same `tenant_id + subject_type + subject_id + resource_type + resource_id + action + effect` where `status = 'ACTIVE'`. Including `effect` permits an explicit DENY and ALLOW to coexist; the evaluator always gives DENY precedence.
- Index active lookup by tenant, subject, resource type/ID, action, and status. Never use wildcard resource IDs in the initial implementation.
- Grant creation, update, disable, and revoke operations require an authenticated administrative actor and write to the existing management audit store (`audit_records`). Authorization decisions continue to be recorded through the existing execution ledger / focused decision record; do not create a duplicate general audit store.
- A row with a missing, disabled, expired, or unresolvable resource is never effective.
- The evaluator checks `expires_at` on every decision. Grant administration must transition expired ACTIVE rows to `EXPIRED` before creating a replacement, preserving the partial-unique-index invariant; expiration must never be treated as an implicit renewal.

The following is a logical PostgreSQL shape. Final column types and naming must follow the repository's migration conventions and canonical ID types; this block is a design contract, not a migration already applied:

```sql
CREATE TABLE resource_grants (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    subject_type VARCHAR(16) NOT NULL CHECK (subject_type IN ('ROLE', 'USER')),
    subject_id VARCHAR(128) NOT NULL,
    resource_type VARCHAR(32) NOT NULL,
    resource_id VARCHAR(255) NOT NULL,
    action VARCHAR(64) NOT NULL,
    effect VARCHAR(8) NOT NULL CHECK (effect IN ('ALLOW', 'DENY')),
    status VARCHAR(16) NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED', 'EXPIRED', 'DISABLED')),
    policy_version INTEGER NOT NULL DEFAULT 1 CHECK (policy_version > 0),
    reason TEXT NULL,
    expires_at TIMESTAMPTZ NULL,
    created_by VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_by VARCHAR(128) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_by VARCHAR(128) NULL,
    revoked_at TIMESTAMPTZ NULL
);

CREATE UNIQUE INDEX uq_resource_grants_active
ON resource_grants (
    tenant_id, subject_type, subject_id, resource_type, resource_id, action, effect
)
WHERE status = 'ACTIVE';

CREATE INDEX ix_resource_grants_lookup
ON resource_grants (
    tenant_id, subject_type, subject_id, resource_type, resource_id, action, status
);
```

Migration and rollback:

1. Add the table and indexes through an Alembic migration; do not hand-edit the database. No existing IAM or ExecutionPolicy rows are migrated automatically until the permission mapping is reviewed.
2. Deploy with resource-grant mode `off`; verify schema, audit writes, and read paths without affecting authorization outcomes.
3. Populate only the explicitly approved read-only Tool slice, then run `shadow` and compare decisions before enabling `enforce`.
4. Roll back enforcement by switching the feature flag to `off`; retain grant rows and audit history for diagnosis. A destructive downgrade that drops the table is allowed only before any production grant is written or after an approved export/retention procedure. Never roll back by reopening a legacy Tool bypass.

### 6.3 Shadow mode and cutover

Introduce a server-side configuration mode:

- `off`: existing enforcement only; no new decision affects execution.
- `shadow`: evaluate the new resource grant and record the result, but do not change the existing allow/deny result.
- `enforce`: require both existing enforcement and the new resource grant.

The default is `off` until Phase 0 prerequisites are complete. Shadow mode must compare decisions against the existing path and record differences.

Cutover criteria, scaled to the initial internal rollout:

- All Tools in the approved read-only slice have an explicit mapping; unreviewed Tools receive no grant.
- Every mapped Tool is exercised by representative positive and negative cases, including cross-user, cross-business/workspace, disabled Tool, missing/revoked/expired grant, and expired context.
- Run shadow mode for one representative internal usage cycle (target: five business days). If volume is low, use the agreed representative scenarios and record that limitation instead of waiting for an arbitrary traffic threshold.
- Investigate and document observed mismatches. Any unexplained new allow, principal/scope mix-up, or bypass blocks enforcement. Explainable extra denies may be fixed or explicitly accepted by the authorization owner.
- Verify the feature flag and rollback to `off` before enabling enforcement for the approved slice.

Do not maintain two independent long-term policy sources. Existing RBAC/ExecutionPolicy remains authoritative for its current responsibilities; resource grants add only the missing resource-level dimension.

## 7. Tool authorization and execution enforcement

### 7.1 Principal propagation

Persist and propagate the authenticated principal through:

```text
Authenticated Request
  -> Conversation ownership
  -> RunRequest / Run record
  -> Worker execution context
  -> ToolExecutionContext
  -> PolicyContext
  -> Capability Handler
```

The trusted context must include the user ID, current role(s)/permission snapshot or resolvable identity reference, tenant, business, workspace, assistant, conversation, run, and authorization context reference.

Do not use `runtime:<run_id>` as the authorization principal. A runtime actor may remain as an execution/audit actor, but it must be linked to the initiating user and must not replace the user's permissions.

The client and LLM must not be allowed to supply trusted user ID, roles, business/workspace scope, or authorization decisions.

### 7.2 Tool manifest and read-only verification

Every Tool intended for the initial assistant slice must declare a capability manifest with:

- immutable Tool ID;
- required existing permission point(s);
- `access_mode` (READ_ONLY or WRITE);
- data domains and scope requirements;
- side effects and external network behavior;
- input/output schema and sensitivity classification.

A `READ_ONLY` label alone is not proof. Enforce read-only behavior using read-only database transactions/credentials where feasible, handler contract tests, and explicit side-effect review. A Tool with unknown side effects is not eligible for the read-only assistant allowlist.

At execution, intersect the principal's existing permissions with the Tool's `required_permissions`, evaluate ExecutionPolicy, evaluate the resource grant when enabled, and then invoke the handler with trusted data scope.

### 7.3 Close legacy bypasses — Phase 0 P0

All Tool execution entry points must pass through the same policy and ledger boundary. This includes base runtime, HTTP tools, connection tests, workspace live tests, Skill tests, and any direct ToolGateway caller.

Before enforcement:

1. Disable or explicitly gate legacy direct execution paths.
2. Route eligible execution through PlatformTools / ToolExecutionHarness.
3. Ensure every execution writes the appropriate policy decision and execution ledger record.
4. Add a contract test that enumerates execution entry points and proves policy + ledger coverage.
5. Keep narrowly scoped administrative diagnostics separate and explicitly authenticated/audited.

Adding authorization only to PlatformTools is insufficient while a direct ToolGateway path remains reachable.

## 8. Data scope and business isolation

### 8.1 Current scope model

The current platform is single-deployment-tenant. Use these meanings consistently:

- Tenant: deployment boundary.
- Business: business entity within the deployment.
- Workspace: workspace within a business.
- User: authenticated account.
- Role: existing fixed IAM role.

The initial data scope is limited to the current user, current business, and current workspace according to each handler's existing contract. Do not imply that organization, department, team, or reporting-line scopes exist.

### 8.2 Handler is the row-level enforcement point

ExecutionPolicy and Resource Authorization may return a coarse allow/deny and trusted scope metadata. They do not replace handler predicates.

Each business Capability Handler must derive scope from the trusted execution context and apply it to every query. User-provided filters may narrow the result but must never widen or overwrite the server-derived scope.

Workers must carry an explicit scope. If a worker cannot resolve the required business/workspace scope, it must fail closed rather than silently fall back to tenant-only access.

Add Tool Scope Contract Tests for every read Tool:

- business ID is always applied where required;
- workspace ID is always applied where required;
- cross-business and cross-workspace requests are denied;
- client/LLM parameters cannot override trusted scope;
- result fields and row limits follow the Tool manifest.

Do not claim database row-level security; it is not part of the current baseline.

## 9. Knowledge Center and Document ACL

### 9.1 Ownership boundary

Knowledge Center owns:

- document metadata and lifecycle;
- document ACL storage;
- folder/collection semantics;
- chunk-to-document relationships;
- retrieval filtering and vector projection.

The Authorization component owns the common decision contract and may delegate document decisions to a Knowledge authorization adapter. Do not create a second document ACL store in the Authorization module.

### 9.2 Collection semantics

The current model has a folder tree and many-to-many KB/document links, not a business Collection entity.

Before adding Collection authorization, choose and document one mapping:

1. map Collection to the existing folder tree if folder semantics provide a stable access boundary; or
2. introduce a real Collection entity in Knowledge Center with its own lifecycle and parent/child semantics; or
3. defer Collection grants and authorize at KB and Document levels.

Do not treat a many-to-many KB/document link as an authorization inheritance boundary without a clear ownership rule.

### 9.2.1 Collection mapping remains an explicit open decision

The current Knowledge model does not contain a first-class business Collection entity. Until the Knowledge owner confirms whether Collection maps to a folder, a Knowledge Base, or a future independent entity:

- Do not create Collection grants or expose Collection as an independently authorizable resource.
- Do not silently map Collection IDs to folder IDs in the Authorization layer.
- Keep the existing Knowledge Base / folder / Document model authoritative.
- Record the selected mapping and migration behavior in an ADR before enabling Collection-level enforcement.

This is the remaining AUTH-06 decision; it does not block the initial Tool-only authorization slice.


### 9.3 Phased ACL subjects

Document ACL is a later phase. Start with USER and ROLE subjects only. ORGANIZATION and DEPARTMENT are deferred until identity, membership, and synchronization models exist.

A Knowledge-owned ACL record should minimally define:

- document ID;
- subject type and subject ID;
- effect (ALLOW/DENY);
- actions (READ/SEARCH);
- lifecycle status;
- created/updated actor and timestamps;
- tenant/business scope where applicable.

Use a uniqueness constraint appropriate to the chosen schema and prevent duplicate active bindings. Validate subject references before accepting a grant. Unsupported subject types must fail validation.

### 9.4 Inheritance and explicit deny

Define inheritance only after Collection semantics are settled. The safe default is:

- parent authorization establishes the maximum boundary for descendants;
- child-level ALLOW cannot override an explicit parent DENY;
- explicit DENY at any applicable level wins;
- absent child rule inherits the parent result;
- no applicable ALLOW means DENY.

The algorithm must be implemented and tested in Knowledge Center, not merely described in prompt instructions.

### 9.5 RAG retrieval contract

A safe retrieval pipeline must prevent unauthorized content from reaching the model:

1. Resolve the authorized KB/document scope server-side.
2. Push a compact, backend-supported authorization filter into the vector query. Do not fetch the whole corpus and filter only after retrieval.
3. Over-fetch candidate chunks to compensate for post-filtering and preserve recall.
4. Re-check each candidate's document ACL in PostgreSQL before content is returned to the model.
5. Apply field/content redaction and result limits.
6. Make ACL revocation effective in PostgreSQL immediately; update/delete vector projections asynchronously.
7. Revalidate or remove revoked chunks from historical messages before those messages are sent to the model again.

Do not rely on an unbounded document-ID `IN` clause. Define a compact scope key/filter contract per vector backend and test query plans and recall. If a backend cannot enforce the required pre-filter, do not expose that backend for document-ACL-protected content until a safe adapter exists.

Re-embedding is not required merely because an ACL changes; ACL metadata/projections must be updated independently of embeddings.

## 10. Authorization Context lifecycle

### 10.1 Session baseline and per-run snapshot

Use two related records:

- **Session Authorization Baseline**: binds the conversation to its authenticated owner and assistant; records the identity/business context and policy version from which runs are evaluated.
- **Per-Run Effective Authorization Snapshot**: immutable snapshot/reference used by a particular run and its workers, including the effective resource constraints and version identifiers.

The session baseline is not a permanent permission grant. Each run receives a fresh effective snapshot. The snapshot is persisted in PostgreSQL or the durable run record so multiple workers and application instances can resolve it.

### 10.2 Lazy creation

Do not create authorization context during login or when opening the Assistant UI.

Create the session baseline when the first user message is submitted:

```text
User Login -> Open Assistant UI (no authorization context)
  -> First message
  -> AI Gateway resolves authenticated principal
  -> Validate conversation ownership / create conversation binding
  -> Create session authorization baseline
  -> Create per-run effective snapshot
  -> Inject trusted Agent Execution Context
  -> Start Agent Runtime
```

Subsequent messages reuse the session binding but create or refresh a per-run snapshot. This avoids loading permissions for users who never use the Assistant and prevents a stale session snapshot from becoming a long-lived credential.

### 10.3 Binding and lifecycle rules

Every context/snapshot must be bound to:

- user;
- deployment tenant;
- business and workspace where applicable;
- assistant / Agent Config version;
- conversation;
- run (for per-run snapshot);
- policy/configuration version;
- expiry and creation metadata.

A context ID is an opaque reference, never a bearer credential. Every access must authenticate the caller and verify all bindings.

Define and test:

- resume after worker restart;
- multiple tabs and concurrent runs;
- session expiration and renewal;
- role/permission changes;
- Agent Config publication or disablement;
- resource disablement and grant revocation;
- document ACL revocation;
- policy version change.

Before each Tool call, revalidate when the relevant version has changed. If revalidation fails or the required context cannot be loaded, deny the call. Never continue using stale authorization merely because a context TTL has not expired.

## 11. Agent Execution Platform and Runtime Provider compatibility

Authorization is a platform concern, not an Agent Engine feature.

The Agent Execution Platform injects the trusted principal and per-run authorization reference into the execution request. Runtime Providers must not implement their own competing authorization model.

The existing Multi-Agent Engine remains responsible for orchestration. Supervisor and Worker executions inherit the run's upper authorization boundary, but each worker receives only the capabilities needed for its assigned task. A worker cannot obtain broader access by changing its prompt, runtime provider, or tool list.

Codex CLI and future sandboxed providers must use the same platform-controlled resource gateways. A sandbox isolates processes, files, network, CPU, and memory; it does not decide business authorization. Direct database access from an untrusted runtime is prohibited.

If cross-process or sandbox access later requires a credential, issue a short-lived signed execution credential with explicit audience, expiry, run, principal, and scope. The credential is a transport mechanism for an already-decided boundary, not a replacement for server-side authorization checks.

## 12. Audit, cache, and operational behavior

### 12.1 Audit mapping

Reuse existing records according to their responsibility:

| Event | Existing/target record |
|---|---|
| Administrative role/permission changes | `audit_records` |
| Tool invocation and execution outcome | `tool_calls` / Tool execution ledger |
| Model gateway calls | `gateway_calls` |
| Resource authorization decision | Extend the relevant execution ledger or add one focused `authorization_decision_records` table only if existing ledgers cannot represent it |
| Knowledge ACL changes | Knowledge Center audit path, correlated to `audit_records` where appropriate |

A decision record should include principal, tenant/business/workspace, assistant, conversation/run, resource, action, ALLOW/DENY, reason code, matched grant IDs, policy/config version, latency, and cache-hit status. Do not log full document contents, secrets, or unnecessary business payloads.

Sample high-volume discovery events; always record denials and actual resource execution decisions according to the audit policy.

### 12.2 Cache

Correctness must not depend on Redis. Start with PostgreSQL persistence and bounded in-process caching where safe.

Cache keys must include at least tenant, user, role/permission version, assistant/config version, resource, action, scope hash, and policy version. Never share authorization cache entries across users or business/workspace scopes.

On grant, role, Agent Config, resource lifecycle, or document ACL changes, invalidate the relevant version/cache. If invalidation delivery is unavailable, execution-time version checks must still detect stale state.

### 12.3 Failure behavior and observability

- Identity resolution failure: deny.
- Context missing, expired, or binding mismatch: deny.
- Policy/resource decision failure: deny for protected operations.
- Handler cannot resolve required data scope: deny.
- Audit persistence failure: follow an explicit policy; for protected Tool execution, fail closed if the required security ledger cannot be written.
- Emit metrics for decision latency, allow/deny counts, shadow mismatches, cache hit rate, policy errors, and bypass-contract failures.
- Alert on repeated authorization failures, broad grant changes, and break-glass use.

### 12.4 Break-glass

Provide a narrowly scoped administrative recovery path so a mistaken explicit DENY cannot permanently lock out all administrators. It must require strong authentication, time limit, reason, actor, affected resource, and immutable audit/alerting. Do not implement an unaudited superuser bypass.

## 13. API and trust boundary

The following are logical internal contracts, not a commitment to expose public endpoints.

- Context creation is called by the AI Gateway using authenticated server context.
- Resource decision is called by trusted backend enforcement points.
- Data scope is produced by the handler/tenant-isolation layer, not supplied by the LLM.
- Browser and model-facing APIs must not expose a general-purpose policy check endpoint.

Every call must authenticate the service or user and validate context ownership. A stolen context ID must not enable resource enumeration or decision probing. Rate-limit discovery and return non-enumerating errors.

## 14. Implementation roadmap

### Phase 0 — P0 prerequisites (must complete first)

- Inventory and document all Tool execution entry points.
- Close or explicitly gate direct ToolGateway/legacy paths that bypass policy or ledger.
- Add a contract test proving every reachable Tool execution path passes policy and writes the expected ledger.
- Persist conversation ownership and bind assistant/conversation/run to the authenticated user.
- Propagate the principal into Run, Worker, ToolExecutionContext, and PolicyContext.
- Map the 36 permission points and current ExecutionPolicy actions to the intended Tool slice.
- Define immutable Tool resource IDs and manifest requirements.
- Add `authorization.mode = off | shadow | enforce` with safe defaults.
- Decide and document that organization/department authorization is out of scope until the identity model exists.

**Exit criteria:** no reachable Tool execution bypass; cross-user and cross-business/workspace context spoofing checks pass; principal propagation is durable across worker restart. The initial scope covers reviewed query-only read access to business data, knowledge search invocation, platform runtime data, and implemented alert queries; no write, execution, approval, or document-level content authorization is included.

### Phase 1 — Query-only Tool authorization

- Implement the thin resource-grant evaluator for exact, business-readable Tool resource keys.
- Support ROLE grants and exceptional USER grants only.
- Intersect existing principal permissions with Tool `required_permissions`.
- Keep ExecutionPolicy as the capability/action decision.
- Enforce through the single Tool execution path.
- Reuse existing ledgers or add one focused decision record.
- Run shadow mode, compare decisions, then enable enforcement by feature flag.
- Add read-only manifest verification and Tool Scope Contract Tests.
- Grant only reviewed query-only Tools covering business data, knowledge search invocation, platform runtime data, and implemented alert queries. Exclude all write, execution, approval, and document-level content access.

**Exit criteria:** reviewed query-only Tool mapping is complete; no unexplained shadow mismatch remains; the representative internal usage cycle and negative cases pass; rollback flag verified.

### Phase 2 — Knowledge ACL (USER/ROLE only)

- Knowledge Center owns ACL schema and management API.
- Resolve current folder/Collection semantics before implementing inheritance.
- Implement USER/ROLE Document ACL.
- Add vector pre-filter, over-fetch, PostgreSQL re-check, revocation propagation, and historical-message revalidation.
- Keep document grants out of the generic Resource Registry unless a demonstrated indexing requirement exists.

**Exit criteria:** unauthorized documents never reach the model; revocation takes effect in PostgreSQL immediately; vector projection lag is bounded and observable.

### Phase 2b — Organization and department (separate prerequisite project)

- Build organization, department, membership, and reporting-line data models.
- Define synchronization, lifecycle, and authorization semantics.
- Only then enable ORGANIZATION/DEPARTMENT ACL subjects and data scopes.
- Reject those subjects before this phase.

### Phase 3 — Additional resource types

Enable each resource only after its runtime and enforcement contract exists:

- Skill: after global Skill publish-to-runtime loading is implemented.
- Metric: after Metric Catalog and controlled Metric Query Service exist; include dimension allowlists and minimum aggregation group size to reduce inference risk.
- Application/Tab: after server-side Tab/resource identity and API enforcement exist.
- Assistant/Profile: model as a thin view over Agent Config publish versions and UI metadata; do not create a parallel configuration system.

### Phase 4 — Governance

- Policy/ACL management UI (minimal authenticated management API/CLI is required earlier for seed/configuration).
- Policy simulation and decision diff.
- Break-glass workflow and alerting.
- Audit search and anomaly detection.
- Administrative bulk grant/revocation with impact preview.

### Future — Write operations and sandbox credentials

Only after a separate security review:

- CREATE/UPDATE/DELETE/APPROVE.
- Approval-bound execution suspend/resume and idempotency.
- High-risk operation confirmation.
- Short-lived signed sandbox execution credentials.

## 15. Acceptance checklist

### Identity and migration

- [ ] Principal is resolved only from trusted server authentication.
- [ ] Conversation, run, worker, and tool execution are bound to the same principal.
- [ ] Existing 36 permission points and ExecutionPolicy actions have a reviewed mapping.
- [ ] Shadow mode records decision and reason without changing existing behavior.
- [ ] Enforcement cutover and rollback are feature-flagged.

### Tool enforcement

- [ ] Every Tool execution path passes policy enforcement and the execution ledger.
- [ ] Legacy direct Gateway paths are disabled or explicitly gated.
- [ ] A viewer cannot invoke a Tool whose required permission is not granted, even if it appears in an Agent Config snapshot.
- [ ] Missing grant, explicit DENY, disabled resource, expired context, and cross-user context are denied.
- [ ] Cross-business/workspace requests are denied.
- [ ] Read-only manifest claims are backed by transaction controls and contract tests.

### Context lifecycle

- [ ] No authorization context is created at login or Assistant page open.
- [ ] First message creates the session baseline and per-run snapshot.
- [ ] Snapshots persist across worker restart and multiple application instances.
- [ ] Multiple tabs/concurrent runs have defined behavior.
- [ ] Role, policy, config, resource, and ACL changes trigger revalidation.
- [ ] Context ID cannot be used as a bearer credential.

### Knowledge and RAG (Phase 2)

- [ ] Knowledge Center is the sole owner of document ACL.
- [ ] Collection/folder semantics and inheritance are explicit.
- [ ] ACL pre-filter is applied before vector retrieval.
- [ ] PostgreSQL re-check happens before content reaches the model.
- [ ] Over-fetch, revocation, vector projection updates, and historical message revalidation are tested.

### Operations

- [ ] Authorization failures fail closed and produce operational signals.
- [ ] Audit records decision, reason, principal, resource, version, and correlation IDs.
- [ ] Cache keys include user and business/workspace scope.
- [ ] Break-glass access is time-limited, alerted, and audited.

## 16. Architecture decision records

### ADR-021 — Add resource-level authorization without replacing ExecutionPolicy

| Item | Decision |
|---|---|
| Status | Approved as the target architecture by the 2026-12-04 re-review; Phase 1 enforcement remains gated by implementation prerequisites |
| Context | AI Assistant V2 review decision D4 prohibits a new ABAC Policy Engine. The authorization architecture review identifies a missing resource-level grant dimension but also confirms existing IAM/RBAC, ExecutionPolicy, PolicyProvider, and handler scope enforcement. |
| Decision | Keep IAM/RBAC, ExecutionPolicy/PolicyProvider, and handler `scope_predicate` as the existing sources of truth for their responsibilities. Add a thin exact-resource grant evaluator as L2. Do not introduce a generic ABAC DSL, standalone policy engine, organization/department subjects, or duplicate handler data-scope logic in the initial phases. |
| Consequence | This supersedes only the broad interpretation of the earlier D4 that would prohibit any additional resource-level authorization. D4 remains valid in prohibiting a new general-purpose ABAC Policy Engine. The AI Assistant permission and overall architecture V2 documents are aligned to this L0–L3 model and reference this baseline. The earlier AI Assistant D4 decision is explicitly superseded only to the extent that it was interpreted to prohibit all resource-level grants; its prohibition on a general-purpose ABAC engine remains in force. |
| Migration | Map existing permission points; close bypass paths; propagate principal; run `off → shadow → enforce`; preserve a rollback flag. |
| Rollback | Disable resource-grant enforcement and return to existing IAM/RBAC + ExecutionPolicy + handler scope checks. This rollback is permitted only after bypass paths are closed, so it does not restore an insecure direct execution route. |

### ADR-022 — Defer organization and department authorization

| Item | Decision |
|---|---|
| Status | Accepted as a target sequencing decision; implementation requires separate project |
| Decision | Only ROLE and exceptional USER grants are supported initially. ORGANIZATION and DEPARTMENT are rejected until the organization/membership model and synchronization exist. |
| Rationale | The current repository has no organization, department, membership, or reporting-line model. Storing unsupported grants would create false security expectations. |

### ADR-023 — Knowledge Center owns Document ACL

| Item | Decision |
|---|---|
| Status | Proposed; confirm with Knowledge Center implementation owner |
| Decision | Knowledge Center owns document ACL storage, inheritance, retrieval filtering, and revocation. The Authorization component provides a common decision contract and delegates to Knowledge. |
| Rationale | Avoid two ACL sources of truth and keep document/chunk lifecycle with the owning module. |

## 17. Terminology

| Architecture term | Current repository concept |
|---|---|
| Principal | Authenticated user plus trusted role/permission and business context |
| Capability/action | Existing ExecutionPolicy operation and Tool capability |
| Resource grant | New exact-resource USER/ROLE grant |
| Data scope | Existing business/workspace handler predicate |
| Session Authorization Baseline | Durable ownership and authorization-version reference for a conversation |
| Per-Run Effective Snapshot | Persisted authorization constraints for one run and its workers |
| Assistant Profile | Thin view over Agent Config publication plus UI metadata, not a parallel IAM role |
| Collection | Not currently a first-class Knowledge entity; semantics must be decided before grants |

---

## 18. Final architecture position

NexusDesk authorization should be implemented as a **layered extension of the current platform**, not as a wholesale replacement of its permission system.

```text
Authenticated Identity / Existing RBAC
                 |
                 v
       Existing ExecutionPolicy
                 |
                 v
      Thin Resource Grant Evaluator
                 |
                 v
     Agent Config / Session Constraints
                 |
                 v
     Capability Handler scope_predicate
                 |
                 v
       Business Data / Knowledge Data
```

The key implementation order is security-first:

1. Close execution bypasses and propagate the real user identity.
2. Map existing permissions and validate with shadow decisions.
3. Enforce exact Tool resource grants for the read-only slice.
4. Add Knowledge-owned Document ACL only after its retrieval contract is testable.
5. Add other resource types only when their runtime and server-side enforcement points exist.

The LLM may discover and select capabilities, but it never decides whether a user is authorized. The server remains the final enforcement authority at every execution boundary.
