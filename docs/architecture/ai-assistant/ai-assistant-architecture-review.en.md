# NexusDesk AI Assistant Architecture Review

| Item | Content |
|---|---|
| Documents under review | [Overall design](./nexusdesk-ai-assistant.md) · [Permission and capability governance](./assistant-permission-and-capability.md) · [Platform observability](./platform-observability.md) |
| Review type | Architecture feasibility and implementation risk review |
| Review baseline | Branch `integration`, commit `ced59b5` |
| Review date | 2026-11-29 |
| Review status | AI-assisted review · conclusions pending human confirmation |
| Method | Full document read-through + read-only static inventory of backend, frontend and deployment code |
| Revision | 2026-11-29 · Adjusted blocker severity, attribution wording, permission count and data-model count after a follow-up review |
| Overall conclusion | **Conditionally feasible**: the direction is sound, but the five blockers must be resolved per phase and six decisions made; B-01/B-03 block the documented Phase 2/P1, and B-04 is fixed first as an independent P0 item |

> This report is based on static code reading. No runtime verification, load testing or security testing was performed. Every finding of the form "does not exist / is not wired" should be re-verified on the implementation target branch. All paths are repository-relative.

---

## 1. Executive summary

1. The three documents have a clear product positioning, strong security boundaries and explicit non-goals. They distinguish planned work from implemented work, which makes them a relatively high-quality architecture baseline.
2. The repository foundation is stronger than the documents assume: identity and RBAC, the tool registry/gateway, the model gateway (versioned configuration profiles), the execution platform (Run/Worker/Lease/events/usage), conversations, Memory/Summary, the approval domain, audit, and the Skill library all have real implementations.
3. However, the documents treat three **not-yet-connected** paths as capabilities that can be reused directly, and underestimate their delivery cost: Skill loading at runtime, data-scope/organization modelling, and approval gating of tool execution. The documents do contain Phase 0 inventory prompts, but they do not mark these gaps as explicit prerequisites. There is also a **legacy tool path that bypasses policy and audit**.
4. The observability special design is a **separate engineering program** rather than an incremental enhancement (no Prometheus, OpenTelemetry, structured logging or dedicated observability storage). The documents already position it as an independent special design with a Phase 0 inventory, so this is a scope and dependency risk; it must not be a prerequisite for the first Assistant phase.
5. The documents correctly state that Profiles are not IAM Roles, but among the six Profiles, finance and operations lack business applications, the customer manager lacks an organization/team model, and ITSM is only a skeleton. The realistic first-phase scope is **customer service + platform runtime observability**.
6. Recommendation: do not advance Phase 2/P1 as written (Skill runtime and approval gating). First pass the six decision gates in Section 6 and narrow the first phase to a **read-only vertical slice built on existing primitives**. B-01/B-03 block the documented Phase 2/P1, not the read-only first phase in Section 7.

---

## 2. Scope and method

**Documents reviewed**

- `docs/architecture/ai-assistant/nexusdesk-ai-assistant.md`
- `docs/architecture/ai-assistant/assistant-permission-and-capability.md`
- `docs/architecture/ai-assistant/platform-observability.md`

**Code areas inspected**

- `backend/src/agent_platform/core_platform/`: identity, access_control, tenant_isolation, policy_harness, tool_gateway, model_gateway, observability, monitoring, agent_runtime, agent_execution
- `backend/src/agent_platform/business_capabilities/`: skill_library, memory, conversation, approval, customer_service, open_platform
- `backend/src/agent_platform/applications/`: customer_service, itsm, platform_runtime
- `backend/migrations/versions/`
- `frontend/src/`
- `compose.yaml`, `deploy/*/compose.yaml`

**Method**

1. Read the three documents and extract their capability assumptions and acceptance criteria.
2. Perform a read-only inventory of the corresponding models, services, routes, migrations and deployment configuration.
3. Map document terminology to code entities and classify each as existing / partial / missing.
4. Classify findings as blocker / high / medium / documentation quality, with recommendations.

**Limitations**

- No tests, services or load tests were run; no dynamic data-flow verification was performed.
- Frontend interaction details and multi-engine runtime behaviour were not exercised.
- This review does not replace formal decisions by product, security and operations owners.

---

## 3. Functional scope defined by the documents

| Document | Content defined |
|---|---|
| Overall design | Platform-level natural-language entry point; workbench bottom-right panel + global floating entry + full-screen workspace; one logical assistant + multiple Profiles; responsibility boundaries between Assistant Orchestrator/Session and the execution platform; reuse principles for Skill, Tool, Model and Memory; read-only-first and risk tiers; three-way context separation; data trustworthiness; Phase 0–4 roadmap and acceptance criteria |
| Permission special design | Seven-factor effective-permission model; login preloading + request pre-check + real-time authorization at execution; Profile is not an IAM Role; Skill only declares dependencies and grants no permissions; unified Tool Gateway authorization; server-enforced data-scope filtering; data sensitivity tiers; L0–L3 risk tiers and approval; admin permission matrix; audit events; session and Memory isolation |
| Observability special design | Three data domains (business / platform runtime / infrastructure); five signal types (Metrics/Logs/Traces/Events/Alerts); independent collection and storage; Metric Catalog; governed observability query API; unified result envelope and six data states; alerting and degradation; AI operations Skill and fact/inference separation |

---

## 4. Feasibility matrix

| Capability assumed by the documents | Current code | Key evidence | Feasibility |
|---|---|---|---|
| Unified assistant entry and UI | No in-console global assistant; the existing `embed.js` floating widget and page-level chat are reusable | `frontend/public/embed.js`, `frontend/src/features/open-platform/EmbedChat.tsx`, `app/App.tsx` | High |
| Conversation, messages and execution linkage | Exists; conversations and Runs are linked in both directions, with cancellation and interrupted-run recovery | `business_capabilities/conversation/`, `runtime_conversations`, `runtime_runs`, `runtime_routes.py` | High |
| Identity and RBAC | Exists; three fixed roles and 36 permission points, dependency-injected authorization | `platform_services/identity/access.py`, `permissions.py`, `access_control/service.py` | High |
| Tenant / data scope | Partial; one tenant per deployment, isolation relies on hand-written `business_id/workspace_id` SQL predicates, no RLS and no organization/team hierarchy | `platform_services/tenant_isolation/service.py`, `context.py` | Medium |
| Policy Engine | Partial; `ExecutionPolicy` is a hard-coded role→action matrix plus a `PolicyProvider` extension point, with no policy DSL, ABAC or data-scope decisions | `core_platform/policy_harness/service.py`, `contracts.py` | Medium |
| Tool Catalog / Gateway | Partial; registry, JSON Schema, risk levels, confirmation/idempotency and an operation ledger exist, but a legacy path bypasses policy and audit | `tool_gateway/service.py`, `registry.py`, `harness.py`, `ledger.py`, `applications/platform_runtime/runtime_composition.py` | Medium-high |
| Skill Center | Partial; definitions, versions, publishing and testing exist, but the runtime **does not load** the global Skill library | `business_capabilities/skill_library/models.py`, `service.py`, `routes.py`; compare `service_application_skills` | Low |
| Memory / Summary | Exists; summary generation, injection and tenant isolation are complete | `business_capabilities/memory/`, `runtime_conversations.summary`, `react_provider.py` | High |
| Approval | Partial; the approval domain state machine is complete, but it is **not bound** to tool execution and has no suspend/resume gate | `business_capabilities/approval/domain.py`, `service.py`, `tools.py` | Low |
| Model Gateway | Exists; Connection/Model/Profile layers with immutable `profile_id + version` snapshots | `platform_services/model_gateway/contracts.py`, catalog, `gateway_profile_versions` | High |
| Execution platform | Exists; native React plus Codex (disabled by default), with Run/Worker/Lease/events/usage; no Claude Code engine | `core_platform/agent_execution/`, `agent_runtime/`, `runtime_composition.py` | High |
| Observability stack | No standard stack; only PostgreSQL-backed aggregation queries and a notification centre | `platform_services/observability/service.py`, `monitoring/`; no Prometheus/OTel anywhere | Low (separate program) |
| Business application scope | Only customer service has complete business APIs; ITSM is a skeleton; no finance or operations application | `applications/customer_service/`, `applications/itsm/application.py` | Low (scope must narrow) |
| Audit / ledgers | Exists but split in two: management audit `audit_records` and execution ledgers `tool_calls` / `gateway_calls` | `persistence/store.py`, `tool_gateway/ledger.py`, migrations `0002/0039/0050` | Medium |

---

## 5. Findings

Severity: **blocker** = the documented roadmap cannot enter the corresponding phase until resolved (B-01/B-03 apply to Phase 2/P1, not the read-only first phase in Section 7); **high** = causes rework, duplicate construction or a security gap; **medium** = affects maintainability or verifiability; **documentation** = standards and process issues.

### 5.1 Blockers

#### B-01 Skill runtime is not connected

- **Finding**: The documents list Skill Center as reusable, but the global Skill library is used only by the admin UI and seeds. Agent/Application runtime has no loading path. `service_application_skills` and the global library are two separate models.
- **Evidence**: `business_capabilities/skill_library/models.py`, `routes.py`, `applications/seed_sample_skills.py`; runtime loading in `applications/platform_runtime/runtime_factory.py` consumes only Agent snapshots.
- **Impact**: "Skill binding and version management" and "routing by Skill" in Phase 2 cannot hold. Implementing as written would build UI before discovering there is no runtime consumer. This gap blocks the documented Phase 2, not the read-only first phase that uses Agent configuration instead.
- **Recommendation**: Choose and document one: (a) use Agent configuration instead of Skill in the first phase; or (b) first add "publish → runtime resolution → inject instructions/tools", then expose Profile binding.

#### B-02 Data scope and organization model are missing, and Policy is insufficient

- **Finding**: The seven-factor authorization assumes Policy decides resources and data scope, but `ExecutionPolicy` only has a fixed role matrix. There is no team/organization hierarchy and no general ABAC. Isolation relies on hand-written `business_id/workspace_id` predicates in each query.
- **Evidence**: `core_platform/policy_harness/service.py`, `contracts.py`; `platform_services/tenant_isolation/service.py`, `context.py`; `access_control/service.py` (member directory, no team tree); no `ROW LEVEL SECURITY` in migrations.
- **Impact**: "Managers see team tickets" and "filter by data scope" lack both the data model and the decision mechanism. Supervisor Profiles cannot be delivered.
- **Recommendation**: Define two layers explicitly — Policy makes coarse allow/deny decisions and returns scope hints; capability handlers enforce scope via `scope_predicate`. If team scope is required, build the organization model first; otherwise the first phase supports only "self / current business / current workspace".

#### B-03 Approval is not bound to tool execution

- **Finding**: The approval domain (draft/pending/approved/rejected/cancelled, optimistic locking, idempotency, audit) exists, but `approval_requests` has no `run_id` / `tool_call_id` foreign key and there is no "suspend the tool call, wait for approval, then resume" mechanism. Customer-service `pending_actions` is a separate business confirmation flow.
- **Evidence**: `business_capabilities/approval/domain.py`, `service.py`, `tools.py`; `customer_service/confirmation.py`.
- **Impact**: The documents put "second confirmation for high-risk operations" in P1 (permission design Phase 3), but it is a cross-execution-platform suspend/resume/idempotency project and should be treated as P2/Phase 4. It does not block the read-only first phase.
- **Recommendation**: Keep the first phase read-only; defer all writes and approval gating, and correct the priority and dependencies in the documents.

#### B-04 A legacy tool path bypasses policy and audit

- **Finding**: The normal Agent path goes through `PlatformTools → policy.evaluate_tool → ToolExecutionHarness → ledger`, but `runtime_composition.py` still builds a compatibility path that calls `ToolGateway` directly and performs only schema/egress/concurrency checks, with no policy, confirmation or audit.
- **Evidence**: `applications/platform_runtime/runtime_composition.py`, `runtime_factory.py`, `core_platform/tool_gateway/service.py`.
- **Impact**: The acceptance criterion "all Tool calls must pass through the unified Gateway with real-time authorization" is currently false. An assistant reusing the compatibility path would bypass all governance.
- **Recommendation**: Treat this as an independent P0 security fix outside the assistant project: close or explicitly disable the path first, then add a contract test asserting every execution path passes through a policy decision and writes to the ledger. The issue affects existing execution paths and should not wait for assistant implementation.

#### B-05 Profiles, roles and business scope do not match

- **Finding**: The documents define six job Profiles and correctly state that Profiles are not IAM Roles, with mapping rules delegated to the permission design. But IAM has only three fixed roles (admin / operator / viewer); the repository contains only customer service; ITSM is a skeleton; finance and operations applications do not exist; and the customer manager Profile lacks an organization/team model. The real problem is missing business capabilities and data models, not the mapping concept itself.
- **Evidence**: `platform_services/identity/permissions.py`; `applications/`; `applications/itsm/application.py` (health/modules only).
- **Impact**: Of the "customer service, finance, operations read-only Skills" in Phase 2, the latter two have no business API, and the customer manager Profile has no team data model. The realistic first-phase Profile set is limited to customer-service staff / platform operations / platform administrator.
- **Recommendation**: Keep only three Profiles in the first phase — customer-service staff / platform operations / platform administrator — and state their mapping to existing roles and business/workspace. Move finance and operations out of the first-phase roadmap.

### 5.2 High-risk findings

| ID | Finding | Evidence | Recommendation |
|---|---|---|---|
| H-01 | The documents list 12 logical entities; seven configuration tables (`assistant`, `assistant_profile`, `*_binding`, etc.) would create a fourth configuration system alongside `agent_config` (published versions and `tool_snapshot`), `skill_library` and `tool_workspace`; the other five session/audit tables also need a relationship review against `runtime_conversations`/`runtime_runs` | `business_capabilities/agent_config/service.py`, `tool_gateway/workspace.py`, migration `0076`, overall design section 12 | Model Profile as a thin wrapper over an Agent configuration release plus UI metadata; reuse tool snapshots instead of parallel binding tables |
| H-02 | `assistant_session + assistant_message` would duplicate `runtime_conversations / conversation_messages`, splitting message and run linkage. `runtime_one_active_conversation` already limits a conversation to one queued/running run, so multi-tab and full-screen behavior must explicitly choose queueing, rejection or forking | `business_capabilities/conversation/`, migrations `0001/0002`, `runtime_one_active_conversation` | Make `assistant_session` a thin container referencing `conversation_id`; define queuing, rejection, forking and cancellation-race rules |
| H-03 | Structured answers have no executable contract; "do not let the LLM invent numbers" cannot be guaranteed by prompting because ReAct output is a text stream | `agent_runtime/engine.py`, `agent_execution/instructions/react_provider.py` | Define an answer envelope; numeric blocks copy tool results directly and are rendered by the frontend. The LLM selects and explains but never rewrites values |
| H-04 | No unified Prompt Injection trust boundary; tool outputs, page context, Memory and imported `SKILL.md` can all carry instructions | Page context design in overall doc 4.2; `skill_library/importing.py` | Treat all of the above as untrusted data; isolate read and write tools; add injection red-team cases |
| H-05 | The observability special design is a separate engineering program rather than an existing-capability enhancement (no Prometheus/OTel/dedicated storage); observability queries share the business PostgreSQL, so fault domains are not isolated. The documents already scope it as an independent special design with a Phase 0 inventory, making this a scope/schedule risk | `platform_services/observability/service.py`, `monitoring/`; no Prometheus/OTel | Make observability a separate platform program; the assistant's first phase consumes existing DB aggregates and documents the non-isolated fault domain |
| H-06 | Data scope depends on hand-written SQL predicates and no RLS; the acceptance criterion "server-enforced filtering" cannot be proven with current mechanisms | `tenant_isolation/service.py`, `scope_predicate` call sites | Merge with B-02 into one data-scope workstream: enumerate all `scope_predicate` call sites, add contract tests (every tool query carries a scope predicate), and add cross-business/workspace isolation tests |
| H-07 | No context or cost budget; only observability queries limit row counts, while other tool results have no unified truncation, summarization or redaction | `tool_gateway/service.py`, `runtime_usage_ledger` | Set a uniform tool-result size cap, field allowlist and summarization policy; reuse execution budgets and gateway quotas |
| H-08 | "Preload effective capabilities at login" lacks a capability discovery endpoint and cache invalidation; authentication is local session/SSO and no capability endpoint was found | `identity/access.py`, `permissions.py` | Provide `GET /assistant/capabilities` in the first phase with lazy resolution and a short-TTL cache; do not couple it to the login critical path |

### 5.3 Medium-risk findings

| ID | Finding | Recommendation |
|---|---|---|
| M-01 | The seven-factor formula makes "Skill tool dependency" a necessary authorization condition, turning Skill publishing into a permission change and rejecting legitimate requests | Treat Skill dependencies as candidates/recommendations only; keep authorization at IAM + Profile allowlist + Policy |
| M-02 | Concurrent questions, cancellation and retries across the panel, full-screen workspace and multiple tabs are undefined | Define concurrency policy and execution isolation within one Assistant Session |
| M-03 | No threat model or output-rendering security: Markdown, external images and sensitive log fields can leak data | Rendering allowlist, external-link proxying/blocking, tool-output redaction and minimization |
| M-04 | Three record stores are not mapped: `audit_records` (management audit), `tool_calls` (tool ledger), `gateway_calls` (model ledger) | State in the permission document which events go to which store and define a unified query view |
| M-05 | Acceptance criteria are all "has/supports", with no thresholds, test methods or error-classification mapping | Add test methods and baseline values to every criterion; map errors to existing execution error classes |
| M-06 | The documents assume tenant switching, while reality is one tenant per deployment with business/workspace isolation | Align terminology: tenant = deployment; users switch business/workspace |
| M-07 | Terminology drift: Policy Engine, Skill Center, Tool Catalog, Assistant Session, `customer_memory`, `summary_message` | Add a terminology mapping table (Appendix A); implementation documents use mapped entity names only |
| M-08 | The new "AI Assistant" admin tab overlaps existing Agent/Tool/Skill management pages | Prefer adding assistant configuration to existing pages instead of a parallel admin area |

### 5.4 Documentation and process findings

| ID | Issue | Description and recommendation |
|---|---|---|
| D-01 | English versions are missing | `AGENTS.md` requires English for documents under `docs/`; sibling documents follow the `xxx.md` + `xxx.en.md` pattern. The three new documents are Chinese-only and need English versions |
| D-02 | Not indexed and not tracked | The directory is currently `?? docs/architecture/ai-assistant/` (untracked); `docs/architecture/overview.md` does not list it |
| D-03 | No implementable contracts | No OpenAPI/Pydantic/DDL/tool inventory. Promote key "suggested examples" to versioned contracts and remove the rest to avoid misleading readers |
| D-04 | Requirement lifecycle not followed | Per `groundedcoreai-requirement-lifecycle`, a phase this size needs the five-document suite (business goals/requirements/technical design/test plan/acceptance plan) before implementation; architecture documents do not replace it |
| D-05 | No owners or change mechanism | No owner, review record or version date. Cross-document conflicts only say "raise an architecture change", with no ADR process |
| D-06 | No delivery or rollback plan | No canary, feature flag, configuration rollback, data migration or compatibility plan for existing Agent configuration |

---

## 6. Decision gates (resolve before implementation)

| Decision | Question | Recommendation |
|---|---|---|
| D1 First-phase scope | Accept a read-only "customer service + platform observability" vertical slice? | Accept; move finance, operations and ITSM out of the first phase |
| D2 Session model | New Assistant Session/Message tables, or reuse conversation/run? | Reuse; `assistant_session` is a thin container referencing `conversation_id` |
| D3 Configuration model | Seven new assistant tables, or reuse Agent configuration and tool snapshots? | Reuse first; Profile = release version + UI metadata |
| D4 Permission semantics | Build a new ABAC Policy Engine? | No general-purpose ABAC engine. `ExecutionPolicy + PolicyProvider` decides capability/action access; handlers enforce data scope through `scope_predicate`. |

> **D4 follow-up decision (2026-12-04):** D4 continues to prohibit a general-purpose ABAC Policy Engine, policy DSL, or second IAM system. Authorization Architecture ADR-021 approves a thin, exact-resource L2 Resource Grant layer. This is not generic ABAC and does not replace the existing ExecutionPolicy. Implementation must follow the [Authorization Architecture](../authorization/authorization-architecture.md), its L0–L3 model, the minimal `resource_grants` contract, and the Phase 0 / Phase 1 gates.
| D5 Observability positioning | Is observability a prerequisite for Assistant Phase 3? | Separate platform program; the assistant's first phase consumes existing DB aggregates |
| D6 Skill strategy | Introduce Skill runtime in the first phase? | Use Agent configuration instead; schedule Skill runtime as its own project |

---

## 7. Revised first-phase proposal (vertical slice)

### 7.1 Scope

**In scope**

- A single in-console entry: assistant panel + full-screen workspace.
- One logical assistant and three Profiles (customer-service staff / platform operations / platform administrator).
- Three to five read-only tools: ticket query, customer query, platform runtime summary (reusing existing observability aggregates).
- Only the ReAct Engine is enabled; Codex stays disabled and Claude Code is out of scope for the first phase.
- Reuse `runtime_conversations`, `runtime_runs`, the SSE event stream and Memory/Summary.
- A server-side capability discovery endpoint and evidence-card rendering.
- Basic audit: calls to `tool_calls`, administrative actions to `audit_records`.

**Out of scope**

- A dedicated Metrics/Logs/Traces stack and observability query API.
- Approval gating and any write operations.
- Skill runtime loading.
- Finance, operations and ITSM business integration.
- A full assistant admin console (profiles via seed/configuration files first).

### 7.2 Two required contracts

1. `GET /api/v1/assistant/capabilities`

Returns the current user's Profile, available tools, quick actions and limits. Driven by server-side authorization; the frontend does not infer. Short-TTL cache with invalidation on permission change.

2. Answer Envelope

```json
{
  "answer_id": "ans_001",
  "blocks": [
    {
      "type": "metric",
      "data": { "metric": "worker.failure_rate", "value": 3.5, "unit": "%" },
      "evidence": {
        "source": "runtime_events",
        "time_range": "last_1_hour",
        "scope": "business_scope",
        "status": "available",
        "collected_at": "2026-11-29T21:00:00+08:00"
      }
    },
    {
      "type": "text",
      "data": { "text": "Failure rate rose compared with the previous hour; a possible cause is ..." },
      "evidence": { "status": "inference" }
    }
  ]
}
```

Constraint: `data` for `type=metric/table` must come directly from tool results, be validated by the server and passed through unchanged. The LLM may only produce `text` blocks citing block IDs and must never rewrite numeric values.

### 7.3 Security gates (before launch)

- Treat tool outputs, page context, Memory and Skill text as untrusted data that cannot override system policy.
- Apply uniform redaction, field allowlists and size caps to tool results.
- Allowlist Markdown, links and image rendering; block arbitrary external URLs.
- Add policy decision-table tests, cross-business/workspace isolation tests and Prompt Injection red-team cases to CI.
- Assistant failures must not block login or the workbench; provide an independent feature flag and kill switch.

### 7.4 Measurable acceptance criteria

Do not invent fixed numbers in the documents; measure a baseline first, then set thresholds. The first phase must at least cover:

- Authorization denial correctness: 100% agreement with the policy test matrix.
- Data isolation: zero successful cross-business/workspace access cases.
- Numeric consistency: `metric/table` blocks match raw tool results field by field; zero model rewrites.
- Observability: sessions, Executions, Runs and tool calls can be correlated by trace/execution ID.
- Degradation: tool timeouts, unavailable data sources and partial failures all return explicit status, with no fabricated results.

---

## 8. Remediation priority

| Priority | Action | Findings | Exit criteria |
|---|---|---|---|
| P0 | Produce an existing-capability inventory table (exists / partial / missing / needs rework + code paths) and complete terminology mapping | M-07, D-03 | Inventory and mapping tables confirmed by code owners |
| P0 | Resolve scope and dependency decisions for B-01 to B-05 | B-01–B-05 | All Section 6 gates decided |
| P0 (outside project) | Close or disable the legacy tool path | B-04 | Contract test proves every path passes policy and ledger; the fix is independent of the assistant project |
| P0 | Define the capability endpoint and answer envelope | H-03, H-08 | Contract review passed |
| P1 | Deliver the read-only vertical slice | Section 7 | 7.4 metrics met |
| P1 | Add English versions, indexing and the five-document requirement suite | D-01, D-02, D-04 | Documents merged |
| P2 | Start observability as a separate program | H-05 | Independent roadmap and budget |
| P2 | Skill runtime, approval gating, write operations | B-01, B-03 | Separate designs and acceptance |

---

## 9. Open questions

1. Is the assistant for internal console users only, or must it also cover Hosted/Open Platform external sessions? The data boundaries differ.
2. Is "one tenant per deployment" the long-term architecture? If so, tenant switching and cross-tenant governance in the documents must be rewritten.
3. Is the first-phase business scope confirmed as customer service + platform observability? Do finance and operations have product plans?
4. Is Skill runtime a first-phase prerequisite, or is using Agent configuration acceptable?
5. Is approval gating in first-phase scope? If not, the documents must lower its priority.
6. Who owns the observability platform's budget and deployment model?

---

## 10. Review conclusion

**Conditionally feasible.** The architecture direction, boundary separation and security principles are worth keeping, and the existing platform foundation can support a high-quality read-only vertical slice. Implementation should not start as written until the following conditions are met, especially not the documented Phase 2/P1:

1. B-01 to B-05 all have explicit dispositions; B-01/B-03 are scoped to the documented Phase 2/P1, and B-04 is completed first as an independent P0 security fix.
2. All six decision gates in Section 6 are decided and written back into the documents.
3. English versions, indexing, terminology mapping and measurable acceptance criteria are added.
4. The first-phase scope is narrowed to customer service + existing DB aggregation observability as a read-only loop, with the independent observability stack scoped separately.
5. Observability, Skill runtime and approval gating are scheduled as separate projects and do not block the first phase.

---

## Appendix A: Terminology mapping

| Document term | Code entity | Location |
|---|---|---|
| Policy Engine | `ExecutionPolicy` + `PolicyProvider` | `core_platform/policy_harness/`, `extension_contracts/policy.py` |
| Tool Catalog | `ToolRegistry` / `registered_tools` / `tool_versions` | `core_platform/tool_gateway/registry.py` |
| Tool Gateway | `ToolGateway` (HTTP execution) + `PlatformTools` (orchestration) | `tool_gateway/service.py`, `applications/platform_runtime/runtime_factory.py` |
| Skill Center | `skill_library` (management plane) | `business_capabilities/skill_library/` |
| Assistant Session | Recommended mapping: `runtime_conversations` + thin container | `business_capabilities/conversation/` |
| Agent Execution / Run | `runtime_runs` + `agent_execution` | `core_platform/agent_execution/`, `agent_runtime/` |
| Memory / Summary | `memory_customers` / `memory_items` / `runtime_conversations.summary` | `business_capabilities/memory/` |
| Audit | `audit_records` (management) + `tool_calls` / `gateway_calls` (execution ledgers) | `persistence/store.py`, `tool_gateway/ledger.py` |
| Tenant | Deployment-level `settings.tenant_id`; actual isolation is business/workspace | `platform_services/tenant_isolation/` |

## Appendix B: Evidence index

- `backend/src/agent_platform/core_platform/policy_harness/service.py`
- `backend/src/agent_platform/core_platform/tool_gateway/service.py`
- `backend/src/agent_platform/core_platform/tool_gateway/registry.py`
- `backend/src/agent_platform/core_platform/platform_services/identity/permissions.py`
- `backend/src/agent_platform/core_platform/platform_services/tenant_isolation/service.py`
- `backend/src/agent_platform/core_platform/platform_services/observability/service.py`
- `backend/src/agent_platform/business_capabilities/skill_library/models.py`
- `backend/src/agent_platform/business_capabilities/approval/domain.py`
- `backend/src/agent_platform/applications/platform_runtime/runtime_composition.py`
- `backend/src/agent_platform/applications/platform_runtime/runtime_factory.py`
- `backend/src/agent_platform/applications/itsm/application.py`
- `frontend/public/embed.js`
- `frontend/src/features/open-platform/EmbedChat.tsx`
- `compose.yaml`, `deploy/*/compose.yaml`
