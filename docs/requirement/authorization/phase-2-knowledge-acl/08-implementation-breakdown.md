# Phase 2 — Knowledge ACL: Implementation breakdown

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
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

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `knowledge/retrieval.py::Retrieval._search` | Reranker receives candidate excerpts | Move ACL prefilter/recheck before text hydration and rerank. | JackChow (proposed document disposition owner; signature pending) |
| R2 | `knowledge/vector_backends.py::MilvusBackend.search` | Filters tenant and KB only | Protected lane stays unavailable until filter parity. | JackChow (proposed document disposition owner; signature pending) |
| R3 | `authorization/ledger.py::DecisionLedger.record` | Tool decisions do not provide Knowledge ACL evidence | Knowledge-owned evaluator emits scoped shared audit contract. | JackChow (proposed document disposition owner; signature pending) |

Freeze applies approved [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).
