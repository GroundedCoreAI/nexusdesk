# Knowledge Phase 2B — Verification and partial test report

> Status: Scoped HTTP retrieval verified locally. Runtime, Tool and quickstart acceptance remain open.
> Created: 2026-12-11 (Asia/Shanghai).
> Basis: Integration `4003ac3`, the review checklist supplied in `overall-functional-review.md`, and the original [Phase 2 requirements](../phase-2-knowledge-acl/02-requirements.md), [test plan](../phase-2-knowledge-acl/04-test-plan.md) and [acceptance plan](../phase-2-knowledge-acl/05-acceptance-plan.md).

## Review verification

| Review item | Finding at the integration baseline | Disposition |
|---|---|---|
| §2.1 — Runtime identity, legacy bypass and Tool readiness | Existing tests cover persisted user identity, Worker restore/retry, disabled direct transport, the exact ticket manifest, and required ledger/readiness. The reviewed ticket is the only registered grant resource in this lane. | Keep the Phase 0/1 behavior and add the Knowledge mapping only with the protected runtime contract. |
| §2.2 — HTTP reads, link precedence and directory staleness | Existing PostgreSQL checks cover source, export, previews, multi-KB deny precedence and stale membership. Unsupported Skill/open-platform consumers withhold enrolled content. | Keep those boundaries. Protected Runtime delivery remains open. |
| §2.3 — Skill, Metric, Tab and Profile | The live reviewed Skill dispatch requires both grants. The governed experience test checks discovery and backing read against the same published release. Profile enforce requires Tool enforce; Profile approval does not grant a Tool. Metric data is synthetic under its signed scope. | Production Metric source and disclosure policy are separate release inputs. |
| §2.4 — Governance | PostgreSQL coverage exercises scoped discovery/export, shadow batches, simulation, alert evidence and emergency expiry/review. The browser checks cover Explorer and Bulk through controlled API responses; they do not exercise all modes on a deployed server. | Keep signed Phase 4 scope. Live emergency adapters and broader rollout remain release inputs. |
| §3 GAP-2B-01 — Protected vector retrieval | Two HTTP tests reproduce the baseline 422 for protected pgvector and hybrid retrieval. | Local implementation filters authorized current published chunks before ranking, checks snapshots before embedding, and revalidates permits at disclosure. |
| §3 GAP-2B-02 — Replay | Worker guard refuses protected Runs before launch. No protected source/version provenance or model replay adapter was found. | Open against original FR-4/AC-4. |
| §3 GAP-2B-03 — Knowledge Tool | The exact grant map omits the Knowledge Tool. Its existing contribution calls legacy retrieval and emits query/excerpt trace data on that path. Legacy exclusion prevents this code from disclosing protected material. | Open against original FR-5/AC-5. Keep protected dispatch closed until the independent ACL and pre-model checks are ready. |
| §3 GAP-2B-04 — Quickstart | Bootstrap has examples for other feature families and lacks the authorization scenario set and verification steps. | Open after functional acceptance, then run quickstart and server verification against the deployed SHA. |
| §4 — Settings, migration and documentation | The existing activation defaults are off or scope unset. The integration migration head has advanced to `0097_conversation_channel`. | The retrieval slice uses the existing schema. Allocate a new revision only if durable replay requires a schema change. |

## Local execution evidence

- **P2B-IT-01, HTTP retrieval slice.** `tests/test_knowledge_acl_routes.py::test_protected_pgvector_filters_before_ranking_and_reranking` ran against PostgreSQL 17 with pgvector and controlled model gateway responses. Both cases failed with 422 before implementation and passed afterward. The candidate budget is five, with more than five closer denied vectors. Only the allowed excerpt reached the reranker and HTTP result. Stale snapshots and the unsupported backend made zero additional embedding or reranking calls.
- **Existing authorization regressions.** The authorization suite, Knowledge ACL tests and agent-profile seed binding tests passed 127 cases. The exact published Tab and reviewed Skill integration tests passed two additional cases.
- **Combined settings and live decision evidence.** `tests/test_authorization_phase_3_profiles.py::test_published_profiles_and_runtime_tool_boundary` passed with Tool enforce, Profile enforce, scoped Knowledge ACL and Explorer configured together. Profile admission was allowed, the ungranted Tool did not reach the handler, and an admin could see the two metadata-only decisions through Explorer. The test does not run a protected Knowledge Tool.
- **Browser and static checks.** Two governance Chromium tests passed against controlled API responses. Ruff and the architecture gate passed. A clean database upgraded to the single integration migration head.

## Open acceptance evidence

No stage verdict was recorded. Protected replay and Tool authorization need positive and negative live Worker/model evidence. Quickstart examples and test-server functional validation follow the phase acceptance. No production activation was performed.
