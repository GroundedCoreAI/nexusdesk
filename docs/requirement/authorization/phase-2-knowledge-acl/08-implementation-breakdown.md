# Phase 2 — Knowledge ACL: Implementation breakdown

> Status: **Phase 2A fully accepted by owner JackChow on 2026-12-06.** Phase 2B is a separate subsequent delivery and has not started.
> Revised: 2026-12-06. Requirements review passed; development authorized; Phase 2A acceptance signed in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md), [design](03-technical-design.md), [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

## Dependency-ordered tasks

| Task | Deliverable | Gate | Trace |
|---|---|---|---|
| T0 | Recheck integration code and inventory entry points. Close the phase entry decisions in 03. | [09 requirements-review sign-off](09-requirements-review.md), review passed — development authorized 2026-12-05 (JackChow) | All FR |
| T1 | Build Knowledge-owned rules and evaluator. Integration: knowledge/workspace.py; proposed knowledge/acl.py. | T0 | FR-1, AC-1, P2-IT-01 |
| T2 | Add migration, management API, direct-read guards and entry-point inventory. Integration: knowledge/routes.py; knowledge/workspace.py; customer_service/platform_routes.py. | T1 | FR-2, AC-2, P2-IT-02 |
| T3 | Deliver protected keyword/pgvector, then Milvus parity and projection. Integration: knowledge/retrieval.py; knowledge/vector_store.py; knowledge/vector_backends.py. | Accepted 2A (T1, T2, T6) | FR-3, AC-3, P2-IT-03 |
| T4 | Add provenance, projection retry and protected replay checks. Integration: knowledge/semantic.py; agent_runtime/worker.py; agent_runtime/engine.py. | T3 | FR-4, AC-4, P2-IT-04 |
| T5 | Integrate reviewed tool and end-to-end cutover/rollback. Integration: knowledge/tools.py; integrations/business_tools/platform_tools.py. | T4 | FR-5, AC-5, P2-IT-05 |
| T6 | Implement explicit per-library enrollment and inventory gate; add enumerating contract test. | T2 and approved per-library dispositions | FR-6, AC-6, P2-IT-06 |

## Development baseline (2026-12-05; head state corrected 2026-12-06)

Branch base is integration `db56279`, whose single Alembic head is
`0084_authorization_grants`. The signed [09 record](09-requirements-review.md)
authorizes starting T0. T1 starts with the policy evaluator and synthetic rules.
The `M-KNOWLEDGE-ACL` reservation now covers T2 schema work: the development
working tree adds `0085_knowledge_acl` as its single head, but the revision is
uncommitted and has not been merged into integration. T3–T5 retain the 2A
acceptance dependency. See the [migration allocation register](../migration-allocation-register.md).

T1 tests pin empty policy, path membership, independent KB allows, KB-local
and global document denials, exact scope and action, live role input, expiry,
and canonical USER/ROLE binding keys. T2/T6 must account for routes that lack
a KB parameter and for collections of document metadata, before enrollment
can be made available.

## Implementation completeness status (2026-12-05)

| Task | Status | Evidence / remaining work |
|---|---|---|
| T0 | Gate satisfied for development start | The signed [09 record](09-requirements-review.md) authorizes development. Lane-specific decisions remain open. |
| T1 | Integrated for direct reads | `acl.py`, `acl_repository.py` and `acl_reads.py` evaluate live scoped rules and roles, then write a decision record before content handling. |
| T2 | Partial | `0085_knowledge_acl`, management create/revoke and selected guarded reads have PostgreSQL evidence. Complete the inventory coverage and mode matrix before 2A acceptance. |
| T3 | Awaiting 2A acceptance | Legacy keyword/metadata filtering and pre-dispatch denial on vector or combined retrieval prevent serving the selected protected paths during 2A. Protected retrieval is pending. |
| T4 | Awaiting 2A acceptance | Provenance, projection retry and next-model-request verification are pending. |
| T5 | Awaiting 2A acceptance | Exact Tool mapping and Tool ledger-fault verification are pending. |
| T6 | Partial | The migration creates enrollment state and the synthetic fixtures exercise direct access, disabled retrieval and legacy baseline. Complete approved per-library dispositions, the activation mechanism and the remaining consumer checks. |

The [development and test review](11-development-test-review.md) records the
pre-repair snapshot. See the latest rounds in [06](06-test-report.md) and
[07](07-acceptance-report.md) for current evidence and gate status.

## Implementation completeness re-verification (2026-12-06)

The further modified working tree was re-checked without changing code or
committed tests. The 2026-12-05 rows above are preserved as the prior
snapshot. Current result:

| Area | Status | Evidence / gap |
|---|---|---|
| Migration | Reserved, unmerged | `alembic heads` on a fresh disposable database reports `0085_knowledge_acl (head)`. No candidate commit SHA or CI provenance. |
| Static gates | Pass | `ruff check`, `ruff format --check` (19 files), `scripts/check_architecture.py`, `git diff --check`. |
| Targeted 2A tests | Pass | 8 evaluator/inventory unit tests; 4 PostgreSQL persistence/HTTP tests on a fresh migrated database. |
| Full backend suite | **Regression** | `test_retrieval_thresholds.py::test_thresholds_filter_raw_scores_and_preserve_keyword_channel` fails on the modified tree and passes on pristine `HEAD`. `Retrieval.search` calls `require_legacy_libraries` on a `None` test connection. |
| Selector/aggregate guards | **Gap** | `KnowledgeService.bases`, `KnowledgeCenter.applications`/`overview` and `applications/customer_service/platform_routes.py::bases` have no `LEGACY_LIBRARY` filter. A live probe returned the enrolled library from `GET /api/v1/knowledge-bases`. |
| T1/T2/T6 | Partial | Remaining consumer, enrollment apply, SSO, readiness and shared audit-profile work is open. |
| T3–T5 | Awaiting 2A acceptance | Protected retrieval, replay and Tool composition remain unimplemented. |

**Gate status:** Phase 2A is **fully accepted** by owner JackChow on
2026-12-06. The four runtime findings were closed and verified in
[11 §12](11-development-test-review.md#12-remediation-review-2026-12-06).
Evidence- and governance-type review points were removed from the acceptance
scope by owner decision and are not registered as findings; see
[07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
Phase 2B remains a separate subsequent delivery with its own gate.

## Third remediation update (2026-12-06)

The current candidate merges the legacy predicate into retrieval selection,
guards the reported selectors and aggregates, enforces Admin at both ACL
mutation routes, and binds protected decisions to the content transaction.
The [targeted regression and PostgreSQL evidence](06-test-report.md#13-third-review-remediation-2026-12-06)
supersedes the earlier DTR-17/18/20/21 observations for this candidate.
T6 enrollment/SSO and complete readiness evidence remain open. T3–T5
retain the existing 2A dependency.

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `knowledge/retrieval.py::Retrieval._search` | Reranker receives candidate excerpts | Move ACL prefilter/recheck before text hydration and rerank. | JackChow (proposed document disposition owner; signature pending) |
| R2 | `knowledge/vector_backends.py::MilvusBackend.search` | Filters tenant and KB only | Protected lane stays unavailable until filter parity. | JackChow (proposed document disposition owner; signature pending) |
| R3 | `authorization/ledger.py::DecisionLedger.record` | Tool decisions do not provide Knowledge ACL evidence | Knowledge-owned evaluator emits scoped shared audit contract. | JackChow (proposed document disposition owner; signature pending) |
| R4 | `knowledge/routes.py::detail, source, download, preview, preview_task_result`; `knowledge/workspace.py::list_documents, library, library_chunks`; `knowledge/center.py::diff` | Several reads have no explicit KB path. Other reads return document or chunk metadata in collections. | Do not let a pathless content request bypass an enrolled link. Map these additional reads before enabling enrollment. | Development finding; disposition pending integration evidence |
| R5 | `applications/customer_service/platform_routes.py::search, vector_search, knowledge_pages`; `open_platform/knowledge.py::KnowledgeSync.authorize`; `skill_library/testing.py::SkillTestExecutor._knowledge` | Additional entry points can bypass route-specific Workspace guards. | Withhold enrollment until these consumers apply ACL or block protected targets. Route registrations are recorded in the [inventory](content-entrypoint-inventory.md). | Development finding; disposition pending integration evidence |

Apply approved [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).
