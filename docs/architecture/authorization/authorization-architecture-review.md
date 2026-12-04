# Authorization Architecture Review

| Item | Value |
|---|---|
| Review target | [Authorization Architecture](./authorization-architecture.md) (V2.0) |
| Original review | 2026-12-03 (V1.0) |
| Re-review date | 2026-12-04 |
| Latest reviewed commit | `b7f8c62` |
| Status | Re-reviewed after alignment commits — design approved; implementation readiness reviewed 2026-12-04 |
| Review scope | Architecture soundness, current-state feasibility, security, migration, documentation consistency |
| Related documents | [AI Assistant architecture](../ai-assistant/nexusdesk-ai-assistant-v2.md), [AI Assistant permission and capability](../ai-assistant/assistant-permission-and-capability-v2.md), [AI Assistant architecture review](../ai-assistant/ai-assistant-architecture-review.md), [Agent Execution Platform v2](../agent-execution-platform-v2.md) |
| Related code | `backend/src/agent_platform/core_platform/{identity,policy_harness,tool_gateway,platform_services}`, `backend/src/agent_platform/business_capabilities/{knowledge,agent_config}`, `backend/migrations/versions` |

## Re-review of V2.0 (2026-12-04)

V2.0 restructures the authorization architecture into an English 703-line target baseline and aligns the AI Assistant, observability, Agent Execution Platform, and architecture index documents. The revision explicitly:

- keeps IAM/RBAC and `ExecutionPolicy` as existing sources of truth;
- adds a thin L2 exact-resource grant layer instead of a general ABAC engine;
- defines L0–L3 and requires every layer to allow execution;
- makes principal propagation and legacy-path closure mandatory Phase 0 work;
- defers organization/department and document ACL until their data models exist;
- defines session authorization baseline plus per-run effective snapshot;
- defines audit, cache, failure, API trust, and break-glass behavior;
- records ADR-021 (thin resource grants), ADR-022 (defer org/department), and ADR-023 (Knowledge owns document ACL).

The V2.0 re-review confirms that the original design-level P0 findings are addressed at the architecture level, except the Collection ownership/mapping decision in AUTH-06, which remains open. The remaining items are implementation-readiness details and documentation consistency issues, not a reason to reject the target architecture.

### Disposition of the original findings

| ID | Original finding | V2.0 disposition |
|---|---|---|
| AUTH-01 | Conflict with AI Assistant V2 decision D4 | Resolved in design by ADR-021 and the aligned AI Assistant documents; residual documentation issue AUTH-16 |
| AUTH-02 | User identity absent from tool execution | Addressed in design (§7.1, Phase 0); implementation pending |
| AUTH-03 | Legacy execution paths bypass policy and ledger | Addressed in design (§7.3, Phase 0 P0); implementation pending |
| AUTH-04 | No migration bridge from RBAC/ExecutionPolicy | Addressed in design (§6 mapping and shadow mode); mapping data pending |
| AUTH-05 | Organization/department authorization not implementable | Resolved by explicit deferral (ADR-022) and rejection of unsupported subjects |
| AUTH-06 | Document ACL and Collection semantics mismatch | Partially addressed: ownership and three Collection options are defined; the Collection mapping decision remains open |
| AUTH-07 | RAG ACL filtering underspecified | Addressed in design (§9.5 pipeline); backend-specific filter contract and tests pending |
| AUTH-08 | Authorization Context lifecycle incomplete | Resolved in design (§10 session baseline plus per-run snapshot) |
| AUTH-09 | DISCOVER treated as a separately granted action | Resolved (§4.4 derives discovery from actionable permissions) |
| AUTH-10 | Policy schema gaps | Closed by removing the generic policy tables; minimal grant schema is now AUTH-17 |
| AUTH-11 | Audit duplication and cache/availability gaps | Resolved in design (§12 reuse of existing ledgers, explicit cache keys, fail-closed behavior) |
| AUTH-12 | Phase ordering and management-UI dependency | Resolved (Phase 4 notes a minimal authenticated management API/CLI is required earlier) |
| AUTH-13 | Break-glass, metric inference, and read-only verification | Resolved in design (§12.4, §7.2, Phase 3 metric controls) |
| AUTH-14 | Authorization API trust boundary | Resolved (§13 internal contracts; no general-purpose public check endpoint) |
| AUTH-15 | Documentation consistency and language requirements | Mostly resolved: English summaries, index entry, V1 superseded notices, corrected links; residual AUTH-19/22/24 |

### Latest alignment commits (b7f8c62, 2026-12-04)

Twelve commits after `7fef30e` add the minimal grant schema, canonical Tool ID mapping, Profile eligibility mapping, the D4 supersession note, English summaries, and overview fixes. Current status:

| ID | Status after b7f8c62 | Resolution |
|---|---|---|
| AUTH-06 | Open (explicit) | Collection mapping remains an explicit open decision; it does not block the Tool-only slice |
| AUTH-16 | Resolved | D4 note added to the AI Assistant review |
| AUTH-17 | Resolved | `resource_grants` schema, indexes, migration, and rollback added in §6.2 |
| AUTH-18 | Superseded by owner decision | §5.1.1 now defines reviewed business-readable Tool keys mapped explicitly to Registry entries |
| AUTH-19 | Partially resolved | English summaries added; the language model and labels are still inconsistent (AUTH-22/24) |
| AUTH-20 | Resolved | Review baseline path replaced with a relative link |
| AUTH-21 | Resolved | Overview wording now separates authorization and policy_harness |

### Remaining findings after the latest commits

> **Disposition update (2026-12-04):** The architecture owner approved the target baseline. All authenticated roles, including `viewer`, are intended to qualify for the documented Profiles when their permission checks pass. Tool authorization keys use stable, business-readable keys mapped explicitly to Registry entries; the Registry UUID is retained separately for internal joins. Phase 1 is limited to reviewed query-only Tools for business data, knowledge search invocation, platform runtime data, and implemented alert queries. It excludes every write, execution, approval, and document-level content permission. Shadow cutover uses one representative internal usage cycle (target five business days); low-volume runs may use agreed scenarios with the limitation recorded. Any unexplained new allow, principal/scope mix-up, or bypass blocks enforcement.

AUTH-22 navigation is corrected in the quick reference. AUTH-24 is partially resolved there; repository-wide language policy remains open. AUTH-23 is resolved by the owner approval and updated main baseline status. AUTH-25 is resolved by explicit Profile eligibility confirmation. AUTH-26 is resolved for the Tool-only first phase by the stable business-key mapping contract; non-Tool resource IDs remain owned by their modules. Collection mapping remains deferred and does not block this scope.

#### AUTH-22 — English authorization baseline is mislabeled as Chinese (resolved)

**Historical evidence:** The full `authorization-architecture.md` is English. The former `.en.md` page incorrectly labeled it as a Chinese full baseline; the page is now titled Quick Reference and links to the authoritative full design. Architecture-wide navigation references may still need cleanup.

**Impact:** Before correction, readers could be misdirected and treat a summary as the authoritative design.

**Resolution:** The full `authorization-architecture.md` is the English authoritative baseline; the `.en.md` page is explicitly a quick reference.

#### AUTH-23 — Baseline status is inconsistent (resolved by owner)

**Historical evidence:** Before owner confirmation, the full baseline said "Proposed target architecture" while the quick reference and ADR/review said "Approved".

**Impact:** Readers could not tell whether the architecture was approved or still proposed.

**Resolution:** The architecture owner approved the target baseline. The authoritative full baseline and quick reference now agree that implementation remains gated by Phase 0.

#### AUTH-24 — English-summary policy conflicts with AGENTS.md (partially resolved)

**Evidence:** `overview.en.md` declares that "English summaries are the required English documentation entry points" and Chinese files are the synchronized working versions. `AGENTS.md` requires English for `docs/` and says Chinese versions are optional but must be synchronized when maintained.

**Impact:** The repository retains two different documentation-language policies; the quick reference is not a full equivalent of the authoritative design.

**Resolution:** The authorization `.en.md` page is now labeled as a quick reference and links to the authoritative full design. Repository-wide language policy remains outside this change and should be resolved separately.

#### AUTH-25 — Profile eligibility is broader than the Profile names imply (resolved by owner)

**Evidence:** The Profile mapping requires `ticket.read` + `conversation.read` for customer-service and `observability.read` for platform-ops. `permissions.py:67-73` grants these permissions to viewer as well as operator/admin.

**Impact:** Viewer qualifies for both Profiles, which is broader than their names may suggest but has now been confirmed as intended.

**Resolution:** The architecture owner confirmed that all authenticated roles, including viewer, may qualify when documented permission checks pass.

#### AUTH-26 — Resource ID grammar still has two shapes (resolved for Phase 1 Tools)

**Evidence:** The former §5.1 grammar and §5.1.1 Tool mapping allowed implementers to infer different encodings. The owner requested business-readable IDs without relying on UUIDs as the only visible identifier.

**Impact:** Multiple encodings could create ambiguous lookup and migration behavior.

**Resolution:** Tools now use explicit readable business keys, e.g. `tool:customer.ticket.lookup`, stored with `resource_type` separately and mapped exactly to a Registry entry. Registry UUID remains an internal reference. Non-Tool resource identifiers remain owned by their modules.

### Remaining findings at 7fef30e (historical)

#### AUTH-16 — AI Assistant review D4 has not been marked superseded

**Evidence:** `docs/architecture/ai-assistant/ai-assistant-architecture-review.md:179` still records D4 as "do not build an ABAC Policy Engine" without a note that ADR-021 now permits a thin L2 exact-resource grant.

**Impact:** Readers can cite D4 against the new resource-grant layer and conclude that the approved design is being violated.

**Recommendation:** Add a note to D4 and the decision-gate section of the review report: D4 continues to prohibit a general-purpose ABAC engine, while ADR-021 authorizes the thin exact-resource L2 layer. Link to `authorization-architecture.md`.

#### AUTH-17 — The minimal L2 grant schema is not defined

**Evidence:** V2.0 describes a thin resource-grant evaluator in §4.1, §6, and §7.2 but does not define a grant table/model. The previous `auth_policy` and `auth_policy_binding` tables were removed.

**Impact:** Phase 1 will invent its own schema; missing uniqueness, effect, lifecycle, version, or audit fields can cause duplicate grants, stale decisions, or unclear rollback.

**Recommendation:** Add a minimal `resource_grants` schema before Phase 1: tenant/deployment scope, subject type and ID, resource type and immutable ID, action, effect, lifecycle status, policy version, created/updated actor and timestamps, and a uniqueness constraint for active grants. Include the migration and rollback plan.

#### AUTH-18 — Resource ID grammar does not match current Tool IDs

**Evidence:** V2.0 §5.1 uses examples such as `tool:customer:ticket-query`, while the current Tool registry uses names such as `customer.ticket.query` and treats the registered name as the stable key.

**Impact:** Grants may be written against IDs that do not match the runtime Tool name. A second naming scheme increases mapping errors and migration friction.

**Recommendation:** Add an explicit mapping table using actual Tool IDs and define one normalization rule. For example, wrap the existing name as `tool:customer.ticket.query` if a type prefix is required, rather than introducing a parallel hyphenated identifier. Add a contract test that every granted Tool ID resolves through the Tool Registry.

#### AUTH-19 — Modified Chinese documents do not satisfy the English documentation rule

**Evidence:** `AGENTS.md` requires English for documents under `docs/`. The new authorization architecture is English, but the modified AI Assistant, observability, and overview documents remain Chinese-only.

**Impact:** The repository has an inconsistent documentation-language policy. Future translations may drift from the reviewed baseline.

**Recommendation:** Decide whether architecture documents are intentionally exempt. If not, add English versions or English summaries for the modified sections and record the exception explicitly in the documentation index.

#### AUTH-20 — Broken review-baseline path in the architecture header

**Evidence:** `authorization-architecture.md:8` references `docs/authorization-architecture-review`, which does not exist. The actual file is `docs/architecture/authorization/authorization-architecture-review.md`.

**Impact:** Readers cannot follow the review reference from the baseline document.

**Recommendation:** Replace the text with a relative Markdown link to `./authorization-architecture-review.md`.

#### AUTH-21 — Overview wording still assigns authorization to policy

**Evidence:** `docs/architecture/overview.md:80` says "policy 负责授权" after the new index row says authorization defines the unified boundary.

**Impact:** The responsibility split between `authorization` and `policy_harness` remains ambiguous.

**Recommendation:** Change the sentence to state that `authorization` defines the unified authorization boundary and `policy_harness` provides the existing `ExecutionPolicy` implementation.

### Updated verdict

V2.0 remains **approved as the target authorization architecture**. The latest alignment commits resolve AUTH-16, 17, 18, 20, and 21 and partially resolve AUTH-19. AUTH-06's Collection mapping remains an explicit open decision and does not block the Tool-only slice.

Before declaring the baseline settled, resolve AUTH-22 (language labeling), AUTH-23 (baseline status), and AUTH-24 (documentation-language policy), and clarify AUTH-26 (resource ID grammar). Confirm AUTH-25 (Profile eligibility) before enabling the customer-service and platform-ops Profiles. Do not claim implementation before the Phase 0 exit criteria are met.

> **Historical record:** Sections 1–9 below preserve the original V1.0 review for traceability. Use the disposition table above for the current status. Section 10 has been updated to the V2.0 conclusion.

## 1. Executive summary (original V1.0 review)

The design is directionally sound. It separates policy decision from policy enforcement, keeps the LLM out of the authorization decision, defaults to deny, gives explicit deny precedence, filters knowledge before vector retrieval, and keeps the existing Multi-Agent Engine. Those are the right foundations for a reusable authorization center.

However, V1.0 is a **target architecture, not an implementation baseline**. Several capabilities it assumes do not exist in the repository, and in two places the document conflicts with decisions already recorded in the AI Assistant baseline:

1. **User identity is not propagated into tool execution.** Runtime tool calls use `actor_id = runtime:<run_id>` and the policy layer only grants the synthetic `runtime` role. `ToolDefinition.required_permissions` exists but is never intersected with the signed-in user's permissions at execution time.
2. **The legacy execution path can bypass policy and the execution ledger.** The base runtime calls `ToolGateway` directly, and several test/connection endpoints do the same.
3. **Organization/department and document-level ACL models do not exist.** Data scope is limited to tenant/business/workspace and is enforced by hand-written SQL predicates that fall back to tenant-only in workers.
4. **The document redefines the permission model while the AI Assistant V2 review decision D4 says "do not build a new ABAC Policy Engine".** Without an explicit superseding ADR, the team will implement two permission systems.

**Recommendation:** keep the document as the long-term target architecture, create an ADR that explicitly supersedes D4, and implement only a thin Tool read-only slice after the Phase 0 prerequisites below. Defer document ACL, organization/department authorization, Metric permissions, Skill permissions, and Tab permissions to separate phases.

## 2. What the design specifies

| Capability | Design intent | Document section |
|---|---|---|
| Unified resource model | Eight resource types (TOOL, SKILL, KNOWLEDGE_BASE, COLLECTION, DOCUMENT, APPLICATION, TAB, METRIC) with stable resource IDs | §3 |
| Unified policy model | RBAC + ABAC + resource policy + execution policy; ALLOW/DENY; default deny; explicit deny wins | §3, §5, §6 |
| Authorization subjects | USER, ROLE, ORGANIZATION, DEPARTMENT; roles are the primary grant path | §5 |
| Resource registry | Lightweight `auth_resource` index maintained by owning modules | §4 |
| Document-level ACL | KB → Collection → Document inheritance; RAG filters before retrieval; chunks inherit document permission; revocation does not require re-embedding | §7 |
| Assistant Profile | Assistant-scoped resource boundary; effective permission = user ∩ assistant ∩ session ∩ runtime | §8 |
| AI Authorization Context | Created on the first AI message, reused by the session, versioned and TTL-bound; part of the Agent Execution Context | §9 |
| Runtime enforcement | Tool Gateway, Skill Runtime, Knowledge Retrieval, Metric Query Service, Application API | §10 |
| Data scope and Metric permissions | Tenant/Org/Dept/User scope; metric, dimension, time range, aggregation, sensitive field, export | §12, §14 |
| Audit, cache, roadmap | Decision audit, policy versioning, invalidation, five implementation phases, twenty ADRs | §16–§19 |

The document is explicitly read-only for the first phase and reserves CREATE/UPDATE/DELETE/APPROVE actions. That scope is appropriate.

## 3. Current implementation baseline

The following is the repository state at review time. It is not a claim that any target capability is implemented.

| Area | Current state | Evidence |
|---|---|---|
| Identity and RBAC | Three fixed roles (`admin`, `operator`, `viewer`) and 36 permission points; no roles or permissions tables; role is a text column on `enterprise_users` | `identity/permissions.py:8-10`, `migrations/versions/0027_enterprise_identity.py:12` |
| Permission enforcement | `require_permission()` dependency exists, but many routes still use legacy role aliases; tool `required_permissions` are not checked against the principal | `identity/access.py:239-260`, `extension_contracts/tools.py:25` |
| Tenant / business / workspace | Single deployment tenant; actual isolation is `business_id`/`workspace_id` SQL predicates, not row-level security; workers without a bound request scope fall back to tenant-only | `platform_services/tenant_isolation/service.py:170-186`, `applications/application_factory.py:237-263` |
| Organization / department | No organization, department, membership, or reporting-line model exists | repository-wide search |
| Policy harness | Hard-coded five-action role matrix; `Decision` has effect/reason/version; `PolicyProvider` is an extension point with no resource ID and no call arguments | `policy_harness/service.py:22-49`, `extension_contracts/policy.py:61-73` |
| Tool execution | Application/agent runs go through `PlatformTools → ExecutionPolicy → ToolExecutionHarness → ledger`; HTTP tools skip the harness; the base runtime and several test endpoints bypass policy and ledger | `platform_tools.py:130-248`, `runtime_composition.py:1369-1376`, `runtime_factory.py:237-240` |
| Tool execution identity | `ToolExecutionContext.actor_id` is set to `runtime:<run_id>`; the policy layer forces the `runtime` role | `platform_tools.py:94`, `policy_harness/service.py:70-84` |
| Conversation identity | `runtime_conversations` has no user/assistant owner column; `RunRequest` only carries `conversation_id` and `message` | `migrations/versions/0001_runtime.py:13`, `agent_runtime/schemas.py:12-15` |
| Knowledge model | KB, folder tree, document, version, chunk, many-to-many KB↔document links; no business "Collection" entity with its own permission boundary | `migrations/versions/0019_knowledge_workspace.py:12-49` |
| Document ACL | No ACL, owner, visibility, subject, or effect fields on documents or chunks; retrieval filters tenant/business/workspace/KB/enabled/published only | `knowledge/README.md:43`, `knowledge/retrieval.py:62-195` |
| Vector stores | Milvus stores and filters only `tenant_id` and `kb_id`; pgvector stores scope and KB fields; no document ACL field | `knowledge/vector_backends.py:141-174`, `migrations/versions/0063_knowledge_pgvector.py` |
| Metric Center | No Metric Center implementation; only `ObservabilityService` aggregate queries | `platform_services/observability/service.py:83` |
| Application / Tab | `service_applications` exists; there is no backend Tab entity; tabs are frontend-only | `migrations/versions/0058_service_application_v2.py:34-78`, `frontend/src/features/service-apps/detail/ApplicationDetail.tsx:36-44` |
| Assistant config | `AgentConfig` has `tool_names` and `knowledge_base_ids` publish-time snapshots; no assistant/profile table or authorization context | `agent_config/service.py:58-103`, `service_apps/runtime.py:568-595` |
| Events and cache | No Redis, Celery, Kafka, or RabbitMQ; in-process event bus plus durable `memory_tasks` delivery; PostgreSQL LISTEN/NOTIFY for live runtime events | `platform_services/events.py:28,117`, `agent_runtime/notify.py:13-32` |
| Audit | `audit_records`, `tool_calls`, and `gateway_calls` exist with different responsibilities; no authorization decision ledger | `persistence/store.py:37-60`, `tool_gateway/ledger.py:7-44` |

Two configuration fields already show the risk this design must avoid: `knowledge_applications.access` is stored but never read for authorization, and `SkillSafety.allowed_roles` is defined but never evaluated. A permission field that is not enforced creates a false sense of security.

## 4. Feasibility assessment

| Capability | Feasibility | Rationale | Required prerequisite |
|---|---|---|---|
| Reuse existing identity and roles | High | 36 permission points and `require_permission()` already exist | Map permission points to resource/action grants |
| Tool runtime authorization | Medium | Policy, harness, and ledger exist | Propagate the user principal; close legacy bypass paths |
| Resource registry and policy tables | Medium-low | No `auth_resource`, `auth_policy`, or `auth_policy_binding` tables exist | Define ownership, schema, migration, and reconciliation |
| Authorization Context | Medium-low | No context object, no conversation-user binding, no context storage | Bind conversations/runs to user and assistant; persist context |
| Assistant Profile | Medium | Agent configuration snapshots exist | Model Profile as an authorization view of Agent Config, not a parallel config system |
| Document ACL and RAG pre-filter | Low-medium | No ACL fields; vector stores filter only tenant/KB; Knowledge README lists ACL as P1 | Define ACL owner, schema, inheritance algorithm, and vector-store filter contract |
| Organization/department scope | Low | No organization model exists | Build the organization model first or defer org/dept grants |
| Metric permissions | Low | No Metric Center or metric registry exists | Build a metric catalog and query service first |
| Application/Tab permissions | Medium-low | Application model exists; Tab is frontend-only | Add a server-side Tab/resource model |
| Skill permissions | Low | Global Skill library is not loaded by the runtime | Implement Skill runtime first |
| Audit | Medium-high | Three existing ledgers | Extend existing ledgers rather than create a fourth store |

### 4.1 Hard prerequisites

The following items block meaningful implementation of the design and should be treated as Phase 0:

1. **Bind conversations and runs to a user and assistant.** Add a durable owner column or mapping. Without it, an Authorization Context cannot be bound to a principal.
2. **Propagate the user principal into worker and tool execution.** Pass user ID, roles, tenant, business, workspace, assistant, and authorization context into the Run and `ToolExecutionContext`. Do not rely on the synthetic `runtime` actor for user authorization.
3. **Close the legacy execution path.** Disable or explicitly gate the base runtime and direct `ToolGateway` test paths, and add a contract test that every execution path writes policy and ledger records.
4. **Decide the document ACL owner.** Knowledge Center should own document ACL data and retrieval filtering; the Authorization Module should evaluate policy. Do not create two ACL stores.
5. **Decide whether organization/department is in scope.** If it is not, reject org/dept grants at configuration time instead of storing dead policy rows.

## 5. Findings

Severity: **P0** blocks implementation of the stated capability; **P1** causes rework or a security gap; **P2** affects maintainability or documentation.

### P0 findings

#### AUTH-01 — Direct conflict with the AI Assistant V2 decision D4

**Evidence:** The AI Assistant architecture review records D4: "do not build a new ABAC Policy Engine; use `ExecutionPolicy + PolicyProvider` and handler `scope_predicate`" (`ai-assistant-architecture-review.md:179`). The new document introduces a general policy model, policy tables, and a resource-level evaluator. It also revives several concepts from the superseded V1 permission document.

**Impact:** Two competing permission models will exist. Implementers cannot tell whether the source of truth is the hard-coded `ExecutionPolicy`, the new policy tables, or the handler checks. Tests may pass in one path and fail in another.

**Recommendation:** Add an ADR that explicitly supersedes D4, states why the target architecture changed, and defines the migration and rollback plan. Update the review report and both AI Assistant documents to point to the new baseline. Until that ADR is approved, do not implement the new tables.

#### AUTH-02 — User identity is absent from tool execution

**Evidence:** `platform_tools.py:94` sets `actor_id` to `runtime:<run_id>`. `policy_harness/service.py:70-84` forces `roles=frozenset({"runtime"})`. `ToolDefinition.required_permissions` is defined at `extension_contracts/tools.py:25` but is never intersected with `Principal.permissions` during execution.

**Impact:** The design's core formula "user permission ∩ assistant policy ∩ session constraint ∩ runtime policy" cannot be evaluated. Any tool included in an Agent snapshot can be invoked regardless of the signed-in user's permission points.

**Recommendation:** Persist the user principal on the conversation/run and pass it into `ToolExecutionContext` and `PolicyContext`. Add an explicit check that intersects the principal's permissions with tool `required_permissions`. Add negative tests proving a viewer cannot invoke `ticket.manage` or `knowledge.manage` tools even if an Agent snapshot includes them.

#### AUTH-03 — Legacy execution paths bypass policy and ledger

**Evidence:** The composition root builds `RuntimeEngine(model, ToolGateway(...))` (`runtime_composition.py:1369-1376`), and `RuntimeFactory.for_run()` returns this base runtime when the run has no `config["agent"]` (`runtime_factory.py:237-240`). The base runtime calls `ToolGateway.execute()` directly. Tool workspace live tests, skill library live tests, and connection tests also call the gateway directly.

**Impact:** Any new authorization check added only to `PlatformTools` is bypassable. The design's "all execution entry points must enforce" guarantee would be false.

**Recommendation:** Make Phase 0 close or explicitly disable these paths. Add a contract test that asserts every tool execution path produces a policy decision and a ledger record. Do not rely on code review alone.

#### AUTH-04 — No migration bridge from the existing RBAC and ExecutionPolicy

**Evidence:** The existing model is 36 permission points plus a hard-coded five-action role matrix. The new model is resource/action policies with subjects and conditions. The document does not define how existing grants map to new policies, how both models run in parallel, or when the old model is retired.

**Impact:** Dual authorization systems will drift. A route may allow an action while the new policy denies it, or vice versa. Cutover becomes a risky switchover instead of a controlled migration.

**Recommendation:** Define a mapping table from each existing permission point and each `ExecutionPolicy` action to resource/action grants. Run the new evaluator in shadow mode and compare decisions against the current path. Cut over only when the decision matrix has 100% parity and unexplained differences have been zero for an agreed observation period. Keep a feature flag for rollback.

#### AUTH-05 — Organization and department authorization is not implementable

**Evidence:** No organization, department, membership, or reporting-line table exists. The only real scope dimensions are tenant, business, and workspace (`tenant_isolation/service.py:170-186`). The design's ORGANIZATION/DEPARTMENT subjects and org/dept data scope have no resolvable subject attributes.

**Impact:** Org/dept grants become dead configuration. If the system silently treats them as no-ops, administrators believe access has been granted or denied when it has not.

**Recommendation:** Remove org/dept from the first two phases. If an org grant is configured before the model exists, fail validation with a clear error. Treat the organization model as a separate project with its own data migration and membership synchronization.

#### AUTH-06 — Document ACL and Collection semantics do not match the current knowledge model

**Evidence:** The knowledge model is KB → folder tree → document → version → chunk, plus many-to-many `knowledge_links`. There is no business Collection entity with its own permission boundary (`migrations/versions/0019_knowledge_workspace.py:12-49`). Documents and chunks have no ACL fields. The Knowledge module's own roadmap lists document ACL, revocation, and cache invalidation as P1 (`knowledge/README.md:43`).

**Impact:** The design's KB → Collection → Document inheritance cannot be implemented as written. The Authorization Module and Knowledge Center could both create ACL data, producing conflicting decisions.

**Recommendation:** Decide that Knowledge Center owns document ACL data and retrieval filtering; the Authorization Module owns policy evaluation. Define whether Collection maps to the existing folder tree, to `knowledge_links`, or to a new entity. Add a concrete `auth_document_acl` schema and an inheritance algorithm with explicit deny behavior.

#### AUTH-07 — RAG ACL filtering is underspecified for the actual vector stores

**Evidence:** Milvus stores and filters only `tenant_id` and `kb_id` (`knowledge/vector_backends.py:141-174`). pgvector stores tenant/business/workspace/KB/dimension (`knowledge_pgvector.py`). The design says to obtain "the set of documents the user may access" and then filter vector search, but it does not define how that set is represented, how large it may become, or how revocation affects already-retrieved chunks.

**Impact:** A naive document-ID `IN` filter will not scale and may reduce recall. A retrieve-then-filter implementation would violate the design's own rule. Revoked chunks already present in conversation history can continue to be sent to the model.

**Recommendation:** Define a server-generated authorization scope key or a compact allowed-document filter contract for each backend. Over-fetch candidates to compensate for filtered results. Re-check documents against PostgreSQL after retrieval and before the content is sent to the model. On revocation, make PostgreSQL effective immediately, then update or delete the vector projection asynchronously. Re-validate or remove chunks from historical messages before re-sending them.

### P1 findings

#### AUTH-08 — Authorization Context lifecycle is incomplete

The design says to create the context on the first message and reuse it for the session. It does not define whether the context belongs to the session or the run, where it is stored in a multi-process deployment, what happens on resume, how TTL is renewed, how role changes or document revocations invalidate it, or how multiple tabs and concurrent runs interact. The current runtime has no context object and `runtime_conversations` has no user owner.

**Recommendation:** Use a session authorization baseline plus a per-run effective snapshot. Persist the snapshot in PostgreSQL or in the run record. Re-evaluate on every tool call when the policy version changes, and fail closed if re-evaluation is impossible. Define TTL, renewal, resume, and multi-tab behavior explicitly.

#### AUTH-09 — DISCOVER should not be a separately granted action

The design lists DISCOVER as an action that can be granted. This forces administrators to grant both discovery and the real action for every resource, and it creates a path where a resource is visible but unusable. Resource patterns such as `tool:customer.*` also risk over-granting future sensitive tools.

**Recommendation:** Derive discovery from READ/INVOKE/USE/ACCESS. Reserve an explicit DISCOVER grant only for the unusual case where visibility without use is intentional. Validate wildcard patterns at configuration time and require review for broad namespaces.

#### AUTH-10 — Policy schema gaps will cause operational problems

The proposed `auth_policy` and `auth_policy_binding` tables lack `tenant_id`, soft-delete fields, actor/audit columns, a uniqueness constraint on bindings, and a typed condition schema. A single `resource_id` per policy can cause policy-row explosion. `resource_id` examples in the document use both two and three colon-separated segments, so the ID grammar is ambiguous.

**Recommendation:** Add tenant, lifecycle, and audit columns. Add a unique constraint on `(subject_type, subject_id, policy_id, scope_type, scope_id)`. Define a typed condition schema with an allowlist of operators instead of free-form JSON. Add a resource-pattern column or a policy-resource join table. Define a single resource ID grammar and keep the display name separate from the immutable ID.

#### AUTH-11 — Audit and cache design risks duplication and availability gaps

The design proposes authorization audit records without mapping them to the existing `audit_records`, `tool_calls`, and `gateway_calls` stores. It also says Redis can be reused "when available", but the repository has no Redis. Per-call decision logging and policy evaluation can become a latency and volume problem.

**Recommendation:** Extend the existing tool ledger or add one `decision_records` store, not a fourth audit system. Record decision, reason code, policy version, matched policy IDs, latency, and cache hit. Use a cache key that includes tenant, user, assistant, resource, action, scope hash, and policy version. Sample discovery audits. Fail closed on policy-service errors, with an explicit alert.

#### AUTH-12 — Phase ordering creates a management dependency

Phase 2 requires document ACL configuration and Phase 3 requires Assistant Profile configuration, but the management UI is in Phase 4. Without a minimal management API, CLI, or seed path, Phase 2 and Phase 3 can only be configured by hand-written SQL.

**Recommendation:** Provide a minimal policy/ACL management API or CLI in Phase 1, with Admin authentication and audit. Keep the full UI in Phase 4. Define seed and migration paths for the initial role grants.

#### AUTH-13 — Missing break-glass, metric inference controls, and read-only verification

An explicit user-level DENY can lock out the last administrator. Metric aggregations can leak sensitive data through small groups. The design says tools must declare `access_mode: READ_ONLY`, but it does not define how the platform verifies that a handler is actually read-only.

**Recommendation:** Add an audited break-glass admin path with alerting. Add a minimum aggregation group size and dimension allowlists for metric queries. Require a tool capability manifest with `access_mode`, data domains, and side effects at registration, and enforce read-only behavior with a read-only database transaction and contract tests.

### P2 findings

#### AUTH-14 — Authorization APIs need an internal trust boundary

The proposed context, discover, check, and data-scope endpoints are logical APIs. If they are exposed to the browser or LLM, a stolen context ID could be used to enumerate resources or query decisions. The design says the context ID is not a credential but does not state how the API distinguishes an internal caller from a user session.

**Recommendation:** Keep these APIs internal to the backend or require a service credential. Bind the context to the authenticated user and conversation. Reject cross-user context access. Rate-limit discovery and do not return resource existence information to the LLM.

#### AUTH-15 — Documentation consistency and language requirements

The document is Chinese-only and currently untracked. `AGENTS.md` requires English for documents under `docs/`. The suggested filenames `ai-assistant-permission-design.md` and `ai-assistant-architecture.md` do not exist in the repository. The actual files are `assistant-permission-and-capability-v2.md` and `nexusdesk-ai-assistant-v2.md`. The V2 architecture document links to the V1 permission document, and the V2 permission document links to the V1 architecture document.

**Recommendation:** Follow the documentation plan in section 8. Use the existing filenames or rename with all references updated and the old versions archived. Do not create a third parallel baseline.

## 6. Recommended target model

### 6.1 Use three authorization layers

The existing `PolicyProvider` contract explicitly says resource-level rules belong to the capability handler. The new design should preserve that boundary instead of replacing it:

| Layer | Question | Owner | Example |
|---|---|---|---|
| L1 — Capability/action | May this execution invoke this capability? | Existing `ExecutionPolicy` / `PolicyProvider` | The runtime may invoke `knowledge_search` |
| L2 — Resource grant | May this principal access this Tool, KB, Document, or Metric? | New resource authorization evaluator | User has READ on `document:...` |
| L3 — Data scope | Which rows may the handler read? | Existing capability handler with `scope_predicate` | Only tickets in the current business/workspace |

L2 must not replace L3. The handler remains the final authority for row-level data and must still apply scope predicates.

### 6.2 Decision flow

```text
principal = resolve_principal(server_authenticated_context)
if principal is None or not authenticated: deny

candidates = policies_for(principal, resource, action)
if any explicit DENY matches: deny
if no ALLOW matches: deny
if assistant_profile does not allow resource: deny
if session_or_run_constraint does not allow: deny

scope = resolve_data_scope(principal, resource, action)
return ALLOW with obligations (scope, confirmation, budget)
```

The decision must be made on the server, using trusted context. The model, page context, memory, and tool output are never authorization inputs.

### 6.3 Resource registry

Prefer adapters or database views over a second source of truth. If a materialized `auth_resource` table is required, add:

- `tenant_id`, `resource_type`, immutable `resource_id`;
- `source_module`, `source_version`, `status`, `deleted_at`;
- a reconciliation job and an outbox-based sync;
- validation that policies cannot reference a missing or disabled resource at execution time.

Do not register every document individually unless the scale is proven. Register KB/Collection-level resources and resolve document ACL through Knowledge Center.

### 6.4 Context and enforcement

Use a per-run effective authorization snapshot and a session baseline. Persist the snapshot so workers and multiple application instances can read it. Re-evaluate before each tool call when the policy version changes. If re-evaluation fails, deny the call. The context must be bound to the user, tenant, assistant, conversation, and run; a context ID alone is never a credential.

### 6.5 Document ACL and retrieval

- Knowledge Center owns ACL rows, document metadata, and retrieval filtering.
- Authorization evaluates the policy decision; it does not duplicate ACL storage.
- Define KB → Collection → Document inheritance precisely, including explicit deny and the case where a lower level has no rule.
- Push a compact authorized scope into the vector query; re-check documents in PostgreSQL after retrieval; over-fetch to offset filtered results.
- Make revocation effective in PostgreSQL immediately; update or delete the vector projection asynchronously.
- Re-validate or remove chunks from historical messages before sending them to the model again.

## 7. Recommended implementation phases

### Phase 0 — Blocking prerequisites

- Close or disable legacy execution paths; add a contract test for policy and ledger coverage.
- Bind conversations and runs to a user and assistant.
- Propagate the principal and authorization context into workers and tool execution.
- Map the 36 permission points and the five `ExecutionPolicy` actions to resource/action grants.
- Define resource IDs and the resource adapter/view contract.
- Add `authorization.mode = off | shadow | enforce`.
- Decide whether the organization model is in or out of scope.

### Phase 1 — Tool read-only slice

- User/role grants for Tool resources.
- Resource authorization in the Tool Gateway.
- Per-run authorization snapshot with version revalidation.
- Decision audit in the existing ledger.
- Negative tests for cross-user, cross-business/workspace, disabled tools, revoked grants, and expired context.

### Phase 2a — Knowledge ACL without organization

- Document ACL owned by Knowledge Center.
- User/role subjects only.
- RAG pre-filter, PostgreSQL re-check, over-fetch, and revocation handling.
- No organization/department grants.

### Phase 2b — Organization/department (separate project)

- Organization, department, membership, and reporting-line models.
- Membership synchronization and invalidation.
- Org/dept policy subjects and data scope.

### Phase 3 — Assistant, Metric, Application/Tab, Skill

Only after the corresponding resource runtimes exist. Do not expose configuration for a resource that cannot be enforced.

### Phase 4 — Governance

- Policy and ACL management UI.
- Policy simulation and diff.
- Break-glass workflow with alerting.
- Full audit search and anomaly detection.

## 8. Documentation consistency plan

The user-proposed filenames do not exist in this repository. Use the actual files or rename them with all references updated.

| File | Current problem | Recommended change |
|---|---|---|
| `docs/architecture/authorization/authorization-architecture.md` | Chinese-only, untracked, not indexed; missing current-state mapping, decision algorithm, ACL SQL, and phase exit criteria | Make this the single authoritative baseline; add an English version; add implementation mapping, decision algorithm, schema, and acceptance matrix; add ADR-021 superseding D4 |
| `docs/architecture/ai-assistant/assistant-permission-and-capability-v2.md` | Duplicates RBAC/policy/data-scope definitions and states "do not build a new ABAC Policy Engine" | Rewrite as an integration guide: identity/tenant semantics, capability discovery, handler data scope, read-only limits, audit mapping; link the authorization baseline; remove duplicated model |
| `docs/architecture/ai-assistant/nexusdesk-ai-assistant-v2.md` | Permission section only links a separate document; no Authorization Context integration | Add first-message context creation, Execution Context injection, effective tool filtering, failure/degradation behavior, and revalidation on resume |
| `docs/architecture/ai-assistant/ai-assistant-architecture-review.md` | D4 and B-02 conclusions conflict with the new baseline | Add a superseded note referencing ADR-021 |
| `docs/architecture/agent-execution-platform-v2.md` | Has Policy Resolution but no Authorization Context mapping | Add §6.4 "Effective capability = authorization decision" and §18.3 revalidation details |
| `docs/architecture/overview.md` | Does not index the authorization document | Add an authorization row to the planning index |
| V1 documents (`nexusdesk-ai-assistant.md`, `assistant-permission-and-capability.md`) | Coexist with V2 and have crossed references | Archive or mark superseded; fix cross-references |
| `AGENTS.md` requirement | New document is Chinese-only | Provide an English version or make English the authoritative version |

Documentation changes should be made in one coordinated commit or a small sequence, so the repository never contains three competing "current" permission baselines.

## 9. Acceptance and test checklist

### Authorization decisions

- [ ] A decision matrix covers every role, resource type, action, and scope combination.
- [ ] Default deny is proven for an unmatched resource/action.
- [ ] Explicit DENY overrides ALLOW.
- [ ] Multi-role ALLOW composition is tested.
- [ ] User-level, role-level, and (when enabled) organization-level precedence is tested.
- [ ] Break-glass access is audited and alerted.

### Execution enforcement

- [ ] Every tool execution path writes a policy decision and a ledger record.
- [ ] The legacy base runtime and direct gateway test paths are closed or gated.
- [ ] A viewer cannot invoke a tool whose `required_permissions` are not granted, even if an Agent snapshot includes it.
- [ ] Cross-tenant, cross-business, and cross-workspace calls are denied.
- [ ] Disabled or archived resources are denied at execution time.
- [ ] Read-only tools are verified by manifest and runtime behavior.

### Context lifecycle

- [ ] Contexts are bound to user, tenant, assistant, conversation, and run.
- [ ] A context ID cannot be used as a standalone credential.
- [ ] Expired contexts are denied.
- [ ] Role or policy changes invalidate or re-evaluate active contexts.
- [ ] Resume and multi-tab behavior is defined and tested.
- [ ] Worker restart and multi-instance deployment preserve the context.

### Knowledge and RAG

- [ ] Document ACL inheritance and explicit deny are tested.
- [ ] Retrieval filters before the model sees content.
- [ ] Over-fetch compensates for filtered candidates.
- [ ] PostgreSQL re-check occurs after retrieval and before generation.
- [ ] Revocation affects new retrieval immediately and the vector projection asynchronously.
- [ ] Revoked chunks are not re-sent from conversation history.

### Operations and audit

- [ ] Decision latency and cache hit rate are measured.
- [ ] Policy-service failure fails closed and alerts.
- [ ] Audit includes decision, reason, policy version, and matched policies.
- [ ] Discovery is rate-limited and does not leak unauthorized resource existence.
- [ ] Shadow mode covers the reviewed Tool slice and representative positive/negative scenarios; no unexplained new allow, principal/scope mix-up, or bypass remains before enforcement.

## 10. Conclusion (updated for owner-approved V2.0 scope)

The authorization architecture is an approved target design aligned with the platform's sequencing. Its L0–L3 model, lazy context creation, Knowledge-owned document ACL, minimal `resource_grants` contract, and Phase 0 security prerequisites address the original review's core concerns. The owner-approved initial authorization scope is query-only and excludes writes, execution, approvals, and document-level content permissions.

**Review decision:** V2.0 is approved as the target architecture, not an implemented capability. AUTH-23 and AUTH-25 are resolved by owner confirmation; AUTH-26 is resolved for the Tool-only phase. AUTH-22 navigation is corrected in the quick reference; AUTH-24 is partially resolved there, while the repository-wide language policy remains open. AUTH-06 Collection mapping remains deferred and does not block query-only Tool authorization. Execute Phase 0, then validate the approved read-only slice in shadow mode before enforcement.

## Appendix A — Key code evidence

- `backend/src/agent_platform/core_platform/platform_services/identity/permissions.py:8-10` — three fixed roles and 36 permission points.
- `backend/src/agent_platform/core_platform/policy_harness/service.py:22-49` — hard-coded five-action role matrix.
- `backend/src/agent_platform/extension_contracts/policy.py:61-73` — `PolicyProvider` deliberately has no resource ID or call arguments.
- `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py:94` — runtime actor is `runtime:<run_id>`.
- `backend/src/agent_platform/extension_contracts/tools.py:25` — `required_permissions` exists on tool definitions.
- `backend/migrations/versions/0001_runtime.py:13` — `runtime_conversations` has no user owner.
- `backend/src/agent_platform/core_platform/agent_runtime/schemas.py:12-15` — `RunRequest` carries only conversation and message.
- `backend/src/agent_platform/core_platform/platform_services/tenant_isolation/service.py:170-186` — scope is business/workspace only; no bound scope means tenant-only.
- `backend/src/agent_platform/business_capabilities/knowledge/README.md:43` — document ACL and revocation are P1, not implemented.
- `backend/src/agent_platform/business_capabilities/knowledge/vector_backends.py:141-174` — Milvus filters only tenant and KB.
- `backend/src/agent_platform/applications/platform_runtime/runtime_composition.py:1369-1376` — base runtime constructs a direct `ToolGateway`.
- `backend/src/agent_platform/applications/platform_runtime/runtime_factory.py:237-240` — base runtime is used when no agent snapshot exists.
- `backend/migrations/versions/0019_knowledge_workspace.py:12-49` — KB/folder/document/version/chunk and KB↔document links; no Collection entity.
- `backend/src/agent_platform/business_capabilities/agent_config/service.py:58-103` — Agent Config tool and KB snapshots.
- `backend/src/agent_platform/core_platform/platform_services/events.py:28,117` — in-process and durable event buses; no Redis.

### V2.0 document evidence

- `docs/architecture/authorization/authorization-architecture.md:5` — approved target baseline with Phase 0 implementation gate.
- `docs/architecture/authorization/authorization-architecture.en.md:5,8` — quick reference status and authoritative link.
- `docs/architecture/overview.en.md` — declares English summaries as the required English entry points and lists the authorization full document as a Chinese baseline.
- `docs/architecture/authorization/authorization-architecture.md` §5.1.1, §6.2 — canonical Tool ID mapping and minimal `resource_grants` schema.
- `backend/src/agent_platform/core_platform/platform_services/identity/permissions.py:67-73` — the `viewer` role includes `conversation.read`, `ticket.read`, and `observability.read`.
