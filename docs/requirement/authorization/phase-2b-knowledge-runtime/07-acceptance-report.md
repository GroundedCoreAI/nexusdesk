# Knowledge Phase 2B — Acceptance report

> **Status** — **Fully accepted by owner JackChow on 2026-12-11 (Asia/Shanghai)** — see [§ 6 Owner acceptance verdict — Knowledge Phase 2B fully accepted (2026-12-11)](#owner-acceptance-verdict--knowledge-phase-2b-fully-accepted-2026-12-11). A1–A5 and C1–C2 passed functional acceptance in the synthetic pilot scope and isolated HTTPS quickstart instance; production activation and post-merge integration-server deployment verification remain separate release steps.
> **Executed** — 2026-12-11 (Asia/Shanghai) against `a48a4dd` and the `codex/knowledge-runtime-authorization` working tree.
> **Basis** — [Acceptance plan](05-acceptance-plan.md), [Requirements](02-requirements.md), [Technical design](03-technical-design.md), [Test report](06-test-report.md) and [Quickstart demo](quickstart-demo.md).

## 1. Candidate and environment

The accepted candidate consists of:
- `origin/integration` commit `a48a4dd` (`feat(knowledge): --no-issue enforce ACL before protected vector ranking (#236)`), which delivered HTTP protected `pgvector`, hybrid and rerank retrieval (`GAP-2B-01`), and
- the `codex/knowledge-runtime-authorization` working tree on top of `a48a4dd`, which delivered protected Runtime provenance/replay (`GAP-2B-02`), exact `tool:knowledge.search` authorization and trace sanitization (`GAP-2B-03`), and the idempotent quickstart demo (`GAP-2B-04`).

Verification environments recorded in the [test report](06-test-report.md):
- Clean PostgreSQL 17 database with `pgvector` migrated to single head `0098_runtime_worker_probes` (129 authorization and Knowledge regression tests passed, plus 9 focused Knowledge Runtime tests).
- Isolated HTTPS Docker Compose quickstart instance exercising the employee conversation APIs and demo model end-to-end.
- Local non-database unit/route re-verification (`16 passed, 9 skipped` without PostgreSQL).

## 2. Functional acceptance

| Gate | Technical verdict | Actual outcome |
|---|---|---|
| A1 / AC-1 | **Pass** | Protected HTTP `pgvector`, keyword, hybrid and rerank searches filter authorized published chunks before ranking (`WITH allowed AS MATERIALIZED`), validate vector index snapshots prior to embedding, revalidate permits before reranker handoff and disclosure, and refuse unsupported backends or stale snapshots with zero extra provider calls. |
| A2 / AC-2 | **Pass** | Real Worker and native ReAct engine persist `protected_knowledge_sources` provenance (`kb_id`, `document_id`, `chunk_id`, `version`), omit revoked/unverified history and non-provenance memory/summaries (`_skip_memory=True`) on replay, and recheck `disclosure()` via `ProtectedKnowledgeModel.ainvoke` before every model call. |
| A3 / AC-3 | **Pass** | Exact `tool:knowledge.search` (`knowledge.read`, `enforce_only=True`) requires the pilot scope, active grant, valid `RunBinding`, pre-dispatch ledger emit and independent Knowledge ACL. Disallowed documents are excluded, `knowledge.retrieved` records only source IDs/versions (no excerpt), and `trace_tool_arguments=False` prevents query leakage. |
| A4 / AC-4 | **Pass** | Protected Runtime remains opt-in (`knowledge_runtime_enabled=False` by default) and scoped to authenticated direct native `react`/`native`/`v1` runs. Orchestrator, `execution_phase3`, Service Applications, Query Skills and customer-memory runs fail closed. Existing HTTP and unprotected consumer regressions pass. |
| A5 / AC-5 | **Pass (local & isolated Compose)** | [seed_knowledge_runtime_demo.py](../../../../backend/src/agent_platform/applications/seed_knowledge_runtime_demo.py) and [quickstart-demo.md](quickstart-demo.md) provide idempotent synthetic setup, verified in ASGI and isolated HTTPS Compose runs (allowed excerpt disclosed, denied excerpt absent, revocation effective on next turn, re-seed idempotent). |

## 3. Hard gates

| Gate | Technical verdict | Evidence |
|---|---|---|
| C1 — No cross-scope or stale disclosure | **Pass** | Confirmed across HTTP reranker/disclosure (`P2B-IT-01`), Worker/model replay (`P2B-IT-02`), exact Tool dispatch (`P2B-IT-03`) and observability trace inspection (`06-test-report.md`). |
| C2 — Default-off and rollback safety | **Pass** | `knowledge_runtime_enabled` defaults to `False`; no new schema migration is required for the pilot; existing unprotected and HTTP ACL behavior remain intact on disablement. |
| C3 — Integration-server deployment verification | **Pending post-merge handoff** | Isolated HTTPS Compose quickstart passed locally; repeating the verification against the published integration-server SHA after merge remains a release handoff step. |

## 4. Open release items

These items are post-acceptance release handoff steps and do not block the functional acceptance verdict in § 6:

| ID | Item | Owner and timing |
|---|---|---|
| L1 | Commit the `codex/knowledge-runtime-authorization` working tree, merge into `integration`, and execute C3 quickstart verification against the deployed integration-server SHA. | Maintainer / release operator, before integration-server sign-off. |
| L2 | Production enablement and expansion beyond the native `react`/`native`/`v1` pilot (e.g., orchestrator, provider checkpoints, Milvus protected retrieval, customer-memory conversations). | Authorization & Knowledge owners, via separate approval. |

## 5. Single acceptance record

| Acceptance owner | Executor | Date | Candidate and conclusion |
|---|---|---|---|
| JackChow | Codex / JackChow | 2026-12-11 (Asia/Shanghai) | **Fully accepted** by owner JackChow in § 6. Evidence: A1–A5 and C1–C2 passed in the synthetic pilot scope and isolated HTTPS Compose instance. |

<a id="owner-acceptance-verdict--knowledge-phase-2b-fully-accepted-2026-12-11"></a>

## 6. Owner acceptance verdict — Knowledge Phase 2B fully accepted (2026-12-11)

Acceptance owner **JackChow** recorded the final verdict on 2026-12-11 (Asia/Shanghai). This closes the functional acceptance gate for Knowledge Phase 2B (`GAP-2B-01` through `GAP-2B-04`) in the approved synthetic pilot scope. Post-merge integration-server SHA verification (C3) and production activation remain separate release approvals.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Knowledge Phase 2B (A1–A5, C1–C2; C3 pending post-merge deployment handoff) |
| Acceptance owner | **JackChow** |
| Acceptance date | 2026-12-11 (Asia/Shanghai) |
