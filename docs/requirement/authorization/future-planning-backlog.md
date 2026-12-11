# Authorization delivery plan after Phase 1

> Status: Proposed requirements and work packages. No subsequent phase is approved for implementation.
> Updated: 2026-12-05 (Asia/Shanghai)
> Baseline: `origin/integration` at `c2adbd3` (#208), with migration head `0084_authorization_grants`.
> Basis: [Authorization architecture](../../architecture/authorization/authorization-architecture.md), §§8–15, and the signed [Phase 0](phase-0-identity-enforcement/07-acceptance-report.md) and [Phase 1](phase-1-query-tool-grants/07-acceptance-report.md) acceptance records.

## 1. Baseline and sequencing

Phase 0 delivered durable ownership, fail-closed dispatch and decision records. Phase 1 delivered a scoped, versioned grant lifecycle and enforce readiness for `ticket_lookup` v1. Neither acceptance authorizes production enablement, adds Document ACLs, or opens runtime dispatch for `knowledge_search`. Retain the existing query-only boundary while building later phases.

| Order | Package | Entry gate | Exit outcome |
|---|---|---|---|
| 1 | 2A — Knowledge ACL decisions and management | Approve document-content scope, Knowledge owner, Collection disposition and legacy migration behavior | One authoritative USER/ROLE evaluator for KB and Document, with auditable management |
| 2 | 2B — Protected retrieval and revocation | 2A accepted | One protected search-to-model path, then backend parity and historical replay before the Phase 2 cutover |
| Independent | 2b — Organization and department | Approve a separate identity project and synchronization source | Verified memberships and revocation; only then extend ACL subject types |
| Independent slices | 3 — Additional resource types | Each resource has an authoritative identity, a real runtime and a reviewed query adapter | Independently accept and enable each resource |
| After the first stable decision sources | 4 — Governance | Operator roles, retention scope and administrative workflows approved | Protected explanation, administration, simulation and recovery |
| Separate initiative | Writes and sandbox credentials | Separate product and security review | Operational authorization and approval lifecycle, outside this roadmap's query releases |

The internal packages **2A and 2B** divide Knowledge ACL delivery. Architecture **2b** refers to the separate organization/department project and is not required for USER/ROLE ACL.

## 2. Phase 2 — Knowledge ACL

### 2.1 Requirements and unresolved decisions

Knowledge Center owns document metadata, ACLs and retrieval. Existing code provides concrete integration seams:

- `business_capabilities/knowledge/workspace.py` manages folder trees, document links, source, previews, drafts and publication. Library membership can be many-to-many.
- `knowledge/retrieval.py` resolves scoped published KBs and combines keyword/vector candidates. It may send candidate excerpts to the reranker before a new Document ACL recheck exists.
- `knowledge/vector_backends.py` restricts pgvector and Milvus searches by tenant and KB, with no document-level authorization filter contract yet. `knowledge/vector_store.py` and `knowledge/semantic.py` are adapter and projection integration points.
- `knowledge/routes.py`, customer service `platform_routes.py`, Knowledge Center application tests in `knowledge/center.py`, and `knowledge/tools.py` are separate entry points. Runtime history, rolling summaries and message rebuilding must be inventoried in addition to retrieval.

**Recommended AUTH-06 decision for review:** Defer Collection grants and folder inheritance in the first release. Use KB as the request boundary and Document as the content decision boundary. A link provides membership for a requested KB; it does not itself grant access or carry an ALLOW between KBs. Require an authorized path through the requested KB and Document, with applicable denies taking precedence. Specify how a document-wide deny applies across all links and how path-specific denials interact with independently authorized paths. Preserve folder metadata without treating moves as grant changes. Record the approved rule in an ADR before implementation.

**Legacy transition decision:** Choose which existing libraries enter protected mode, how initial ACLs are proposed and reviewed, and which service/channel principals can participate. An unidentified or missing-scope request cannot enter a protected lane. An empty policy does not silently grant access. Existing unprotected libraries require a separate, explicit disposition. Rollback for a protected lane may stop serving it while preserving ACL and audit data.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| P2-R1 | Support scoped KB/Document READ and SEARCH for canonical USER/ROLE only, with explicit deny, deterministic parent/path rules and no allow by default in protected scope. | Same document linked in multiple KBs, parent deny, document deny, wrong tenant/business/workspace, invalid subject and missing scope fixtures. |
| P2-R2 | Expose authenticated ACL management with idempotent mutations, revision updates, revocation and secret-free audit. | Admin/non-admin, duplicate, conflict/expiry/revoke, concurrent update, additive migration and protected rollback. |
| P2-R3 | Apply the same content decision to direct reads and retrieval, with vector prefilter, bounded over-fetch and PostgreSQL recheck before any candidate excerpt is materialized for a consumer. | Document/source/download/preview and keyword/vector/hybrid cases; denied chunks absent from reranker, model and response captures. |
| P2-R4 | Make authoritative revocation effective without waiting for projection updates, track projection lag and revalidate historical inputs. | Revocation during retrieval, failed projection worker, old tool results/citations, summaries and resumed or retried turns; no revoked content on the next model call. |
| P2-R5 | Re-enable the reviewed knowledge query only after the Knowledge authorization adapter and principal propagation are verified. | Tool grants plus existing IAM/policy/Profile and Document ACL; no grant bypass and equal decisions across reviewed entry points. |

### 2.2 Development tasks

| Task | Deliverable and likely code seam | Depends on | Check to close |
|---|---|---|---|
| P2-T01 | Inventory every content-bearing read and replay path, including exports, original source, draft/admin preview, evaluation, search, Service Application and Runtime. Record principal/scope, disposition and test path. Decide AUTH-06 and legacy transition. | Scope approval | Signed decision and path-by-path ownership/allow/disable inventory. |
| P2-T02 | Add a Knowledge-owned ACL store and revision contract through Alembic; add exact subject validators, indexed lookups, lifecycle and audit. Keep the generic Tool grant table separate. | T01 | Schema tests, existing-library migration, idempotency and fail-safe rollback. |
| P2-T03 | Implement a Knowledge evaluator for READ/SEARCH, scoped KB membership, Document effect and path precedence. Resolve before serialization. Add management routes and protect direct reads in `knowledge/routes.py`, `workspace.py` and `platform_routes.py`. | T02 | R1/R2 plus route parity; no listing, citation, preview or download leaks. |
| P2-T04 | Add a bounded authorization prefilter contract. Implement keyword SQL and pgvector first; apply authoritative ACL before external reranking or text hydrate/assembly. Keep raw backend scores and IDs internal. | T03 | Dense denied candidates cannot crowd out all authorized results within configured bounds; no denied excerpt leaves the trusted boundary. |
| P2-T05 | Translate the same scope contract for Milvus, with observable, retryable ACL metadata projection and PostgreSQL recheck. If backend prefilter cannot be validated, disable protected retrieval there. | T04 | Backend parity, stale ACL projection, restart/outage, lag visibility and refresh without re-embedding. |
| P2-T06 | Carry durable source provenance through tool results and history; revalidate before rebuilding model messages. Cover summary-derived content and legacy history without provenance using a conservative omission or rebuild policy. | T03, T04 | Force revocation between turns and after queue/resume; inspect the actual next model request and summary. |
| P2-T07 | Wire `knowledge/tools.py` and application retrieval through the reviewed adapter only after T03–T06. Review exact key/version, allowed principals and readiness separately. | T03–T06 | Isolated end-to-end test covers baseline comparison, cutover, failure, revocation and rollback, plus Phase 0/1 regressions. |

The smallest safe first implementation PR is T02–T03 after T01 is approved. It can ship with protected retrieval and tool exposure closed. T04–T06 can be developed on separate branches after the shared ACL and candidate contracts settle. A partial backend rollout requires an explicit supported-backend gate and no unchecked fallback.

## 3. Architecture Phase 2b — Organization and department

No authoritative membership lifecycle for these ACL subjects was established in the inspected authorization and identity paths. Existing user/role and enterprise SSO integration are starting points, not evidence of synchronized organizational membership.

| Task | Requirement and development work | Verification |
|---|---|---|
| P2B-T01 | Select ownership and an authoritative synchronization source. Specify tenant/external ID mapping, nested department semantics, membership, reporting relationships, deletes and conflict resolution. | Identity owner approves sync and ambiguous-data rules. |
| P2B-T02 | Add membership model and idempotent inbound sync with monotonic revisions and stale-membership behavior. Keep USER/ROLE behavior unchanged. | Reordered input, department move, termination, retries, outage and cross-tenant source IDs. |
| P2B-T03 | Extend Knowledge ACL subjects and live evaluation only after T02 is proven; distinguish department membership from inherited management authority. | Removed/moved membership invalidates subsequent reads and historical replay; stale or unknown identities deny. |

## 4. Phase 3 — Additional resources

Plan independent slices. A UI entry, published configuration or sample query is insufficient evidence that a protected runtime exists.

| Slice | Existing seam and missing dependency | Development tasks | Exit check |
|---|---|---|---|
| P3-SKILL | `skill_library/service.py` and `testing.py` handle library lifecycle/simulation; `service_apps/skills.py` and `runtime.py` handle application release snapshots. Verify the specific global publish-to-runtime path before granting it. | T01 inventory global vs application skill identity; T02 bind immutable published Skill version into trusted runtime; T03 authorize only a reviewed Skill query adapter and its underlying Tool independently. | Simulated and published paths remain distinct; disabled/version-mismatched or non-read Skill fails before execution. |
| P3-METRIC | Existing reporting/observability routes are an inventory input. No controlled Metric Catalog/Query Service was established in the inspected code. | T01 specify metric/owner and allowed dimensions; T02 implement bounded query service with aggregation and minimum group rules; T03 expose only reviewed resource versions. | Reject raw SQL, forbidden filters, small groups and cross-scope queries; test aggregation disclosure and differencing assumptions. |
| P3-APP | `service_apps/routes.py`, `releases.py` and published runtime are server-side seams. Tab identity and endpoint enforcement require an explicit contract. | T01 define stable Application/Tab keys and discovery/read semantics; T02 enforce direct API routes and release binding; T03 filter UI discovery and navigation. | Direct URLs and API calls agree with UI for hidden, disabled, foreign and changed releases. |
| P3-PROFILE | Agent Config publish versions and UI metadata already exist. | T01 derive Assistant/Profile resource view from existing config; T02 bind publish version and validate discovery/use at server entry; T03 test combined grant and existing IAM/Tool checks. | No parallel config store or permission elevation; archived/stale versions and foreign scope deny. |

## 5. Phase 4 — Governance and separately gated writes

| Task | Requirements and development work | Depends on / exit check |
|---|---|---|
| P4-T01 | Add scoped, paginated decision search and audit explanation. Reuse existing management audit and the authorization decision store, with metadata-only responses and retention rules. | Stable reason/record contract; cross-scope search denied and no protected payload in results or exports. |
| P4-T02 | Deliver grant/ACL management UI over authenticated APIs. Add dry-run impact preview, bounded bulk mutation, confirmation, idempotency and audit. | Policy store contracts; preview/commit stale-revision tests and traced partial-failure or atomicity behavior. |
| P4-T03 | Provide read-only comparison using the same evaluator as runtime, with explicit snapshot/revision provenance. Add anomaly indicators for repeated denials, readiness changes and projection failures. | T01 and live decision contract; no handler dispatch from simulation, verify reason parity. |
| P4-T04 | Design time-limited break-glass with explicit approval, minimal scope, alerting, expiry, revocation and independent audit review. | Separate owner approval; runbook and recovery drill before enablement, no implicit bypass. |

Write/approval operations and sandbox credentials require a separate threat model and rollout decision. Future planning must cover approval bound to exact intent and version, suspend/resume, idempotency and reconciliation, and independently scoped, revocable credentials.

## 6. Activation and evidence

Start with a decision review of P2-T01: scope/owner, deferred Collection strategy, legacy rollout, principal policy and first supported vector backend. Once a phase is activated, create its 01–05 and 08 documents and map proposed requirements/tasks to acceptance cases and hard gates. Recheck the integration baseline and migration chain before allocating revisions. Produce 06/07 only from executed evidence. Phase acceptance and production approval remain separate.

The architecture and each phase’s signed 09 requirements-review conclusion govern freeze. Use the [draft shared profile](shared-decision-contract.md) for traceability and the [allocation register](migration-allocation-register.md) to coordinate schema work. AUTH-06, identity source/freshness, per-resource readiness and governance operator decisions remain open. On 2026-12-05 the owner (JackChow) signed all four phase `09` records as "Requirements review passed — development authorized", satisfying the signed-verdict freeze condition and authorizing development kickoff. That conclusion is **not** an acceptance verdict: it does not waive the review findings or the listed decisions, which are carried into development and must be resolved before their respective activation gates. It is not test or acceptance evidence, does not produce `06`/`07`, and does not authorize production activation. AUTH-06, identity source/freshness, per-resource readiness and governance operator inputs remain rollout decisions to be supplied before their respective activation gates.

On 2026-12-06 the owner recorded a **fully passed** Phase 2A acceptance verdict in [07 §12](phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) and excluded evidence- and governance-type review points from the functional acceptance scope: they are not registered as findings and are not considered in later code or function acceptance checks. On 2026-12-11 the owner (JackChow) recorded a **fully passed** Knowledge Phase 2B acceptance verdict in [phase-2b-knowledge-runtime/07-acceptance-report.md](phase-2b-knowledge-runtime/07-acceptance-report.md#owner-acceptance-verdict--knowledge-phase-2b-fully-accepted-2026-12-11) for the synthetic pilot scope; post-merge integration-server deployment verification (C3) and production activation remain separate approvals.
