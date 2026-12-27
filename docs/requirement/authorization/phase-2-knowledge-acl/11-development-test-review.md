# Phase 2 — Development and Test Review

> Status: **Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai).** Evidence- and governance-type review points were removed from the acceptance scope by owner decision and are not registered as findings; the four runtime findings were closed and verified. Phase 2A verdict: **fully passed**. Phase 2B is a separate subsequent delivery. This is the acceptance record's source review; the sign-off itself is in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Created: 2026-12-05 (Asia/Shanghai)
> Updated: 2026-12-05 (Asia/Shanghai) — added [§9 Post-remediation verification](#9-post-remediation-verification-2026-12-05) against the `0085_knowledge_acl` repair working tree.
> Updated: 2026-12-06 (Asia/Shanghai) — added [§10 Completeness re-verification](#10-completeness-re-verification-2026-12-06) against the further modified working tree; §9 remains bound to its earlier candidate.
> Updated: 2026-12-06 (Asia/Shanghai) — added [§11 Fresh review round](#11-fresh-review-round-2026-12-06) against the same candidate fingerprint; the review documents were treated as claims to re-check against code, not as evidence.
> Updated: 2026-12-06 (Asia/Shanghai) — added [§12 Remediation review](#12-remediation-review-2026-12-06) against a genuinely new candidate fingerprint `df7f2603ec74…` containing fixes for DTR-17, DTR-18, DTR-20 and DTR-21.
> Updated: 2026-12-06 (Asia/Shanghai) — added [§13 Owner verdict](#13-owner-verdict-2026-12-06): the owner removed evidence/governance review points from acceptance scope and signed Phase 2A as fully passed.
> Owner: JackChow (requirements review owner; signed `09` on 2026-12-05)
> Verifier: Round 1 (pre-remediation): WorkBuddy. Round 2 (post-remediation): Antigravity — independent verification against the local working tree. Round 3 (2026-12-06 completeness re-verification): WorkBuddy. Round 4 (2026-12-06 fresh review): WorkBuddy — re-checked the review documents' claims against code. Round 5 (2026-12-06 remediation review): WorkBuddy — verified fixes against a new candidate.
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md), [technical design](03-technical-design.md), [test plan](04-test-plan.md), [acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md), [acceptance report](07-acceptance-report.md), [implementation breakdown](08-implementation-breakdown.md), [requirements review](09-requirements-review.md), [independent review](10-independent-review.md), [AUTH-06 ADR](adr-auth-06-collection-boundary.md), [library enrollment disposition](library-enrollment-disposition.md), [content entry-point inventory](content-entrypoint-inventory.md), [shared decision contract](../shared-decision-contract.md), [migration allocation register](../migration-allocation-register.md), [README](../README.md) and [delivery plan](../future-planning-backlog.md).
> Candidate (current post-remediation): uncommitted local working tree on `feat/authorization-phase-2-knowledge-acl`, based on integration `db562793d14cdcf3ede24b4dd05ff597e20daa43` (`db56279`). No candidate commit or owner acceptance signature exists. Migration head `0085_knowledge_acl`.
> Code fingerprint (current, Round 5): combined SHA-256 `df7f2603ec745b23df3a895707e50bf081a84efd77eaf309701bac6cba68b2e5`, computed as the SHA-256 of the newline-separated full SHA-256 digests of the 9 untracked backend Python files in sorted path order followed by the SHA-256 of `git diff -- backend/` (reproduction command in [§10.1](#101-candidate-and-reproducible-identity)). Per-file 12-character prefixes: `3704e4737428` `0085_knowledge_acl.py`, `daf647abde58` `acl_legacy.py`, `431e87e49c6a` `acl_reads.py`, `c72c47c94926` `acl_repository.py`, `ee0eddcaeae4` `acl.py`, `d607fdc2a7bb` `test_knowledge_acl_inventory.py`, `0c8d5dbc8053` `test_knowledge_acl_persistence.py`, `855658f05973` `test_knowledge_acl_routes.py`, `7cd8d547da7b` `test_knowledge_acl.py`; `git diff -- backend/` prefix `2c4cdcf6ce3f`. Only `acl_reads.py`, `test_knowledge_acl_routes.py` and the tracked diff changed since Round 4. The Round 4 fingerprint `7a7095f70a14…` is preserved in §11; the §9 fingerprint `8b727d31…` is stale; the Round 1 fingerprint (`7ca771d1…`, migration head `0084_authorization_grants`) is preserved in §§1–8.
> Scope: requirement completeness, implementation coverage, executed test evidence, and readiness for acceptance. No repository code or committed tests were changed and no commit was produced; the 2026-12-06 round used a temporary probe outside the repository. Finding IDs (`DTR-*`) are phase-local and mirror Phase 1's [development and test review](../phase-1-query-tool-grants/10-development-test-review.md).

## Current findings register (Round 4, 2026-12-06)

This is the **current disposition** of every phase-local `DTR-*` finding.
Sections 1–11 remain historical records bound to their own candidates; the
status column below is authoritative for the current candidate
(`df7f2603ec74…`). Full evidence for the latest round is in
[§12](#12-remediation-review-2026-12-06), with the executed checks in
[06 §13](06-test-report.md#13-third-review-remediation-2026-12-06) and the
acceptance effect in [07 §11](07-acceptance-report.md#11-third-review-remediation-2026-12-06).

The [owner acceptance scope decision](#13-owner-verdict-2026-12-06) of
2026-12-06 removed all evidence- and governance-type points from the
acceptance scope. They are **not registered as acceptance findings** and are
not considered in code or function acceptance checks for this or subsequent
phases. This register therefore tracks only runtime findings.

| Finding | Severity | Status under owner acceptance scope |
|---|---|---|
| DTR-17 | P1 | **Closed and verified** — threshold suite green; full suite has no Phase 2 regression ([§12.3](#123-finding-dispositions)) |
| DTR-18 | P1 | **Closed and verified** — selector probe excludes the enrolled library ([§12.3](#123-finding-dispositions)) |
| DTR-20 | P2 | **Closed and verified** — ACL mutation routes require `Admin` ([§12.3](#123-finding-dispositions)) |
| DTR-21 | P1 | **Closed and verified** — revocation after decision returns `404` with no content ([§12.3](#123-finding-dispositions)) |
| DTR-22 | P3 | Observation only — protected application reference is hidden but fails closed; not an acceptance blocker ([§12.4](#124-new-finding)) |

Removed from acceptance scope by owner decision, not registered as findings:
completeness of A1–A6 / C1–C3 evidence records, the enrollment
apply-disposition and SSO fixture, the full mode/readiness matrix, the
shared decision/audit profile and redacted export, population of the
production per-library disposition, binding of a candidate commit SHA and
CI provenance, and the partially-remediated status of review findings that
describe evidence or governance rather than runtime behavior. These remain
in §§1–12 only as historical context.

**Phase 2A:** no open P0/P1 runtime finding; **fully passed** by owner
JackChow on 2026-12-06.
**Phase 2B:** DTR-03, DTR-04 and DTR-05 belong to a separate subsequent
delivery with its own gate and are outside this verdict.

## Distinction from the other Phase 2 reviews

This is one of three separate records; they must not be conflated.

| Document | What it is | What it is not |
|---|---|---|
| [09-requirements-review.md](09-requirements-review.md) | Owner requirements-review conclusion: **"Requirements review passed — development authorized"** (2026-12-05). Closes the requirements-review / freeze gate and authorizes development kickoff. | Not an acceptance verdict, not test evidence, not production approval. |
| [10-independent-review.md](10-independent-review.md) | Independent requirements and architecture-alignment review (Rounds 1–3). Pre-development technical history. | Not development or test evidence; does not assess the built candidate. |
| [06](06-test-report.md) / [07](07-acceptance-report.md) | Executed interim test evidence and the current acceptance-status record (**not accepted**). | Not an owner acceptance signature. |
| **This [11-development-test-review.md](11-development-test-review.md)** | Independent verification of the built candidate: implementation coverage, reproduced test evidence, requirement-to-code traceability, findings and closure criteria. | **Not** an acceptance grant, **not** the `09` sign-off, **not** production enablement. |

The `09` conclusion remains in force and is not amended here: requirements review passed and development may proceed. This review assesses how far that development has progressed and whether it is ready for acceptance. It concludes that it is not.

## 1. Verdict (Round 1 pre-remediation snapshot; see §9 for current)

> **Note:** §§1–8 preserve the Round 1 pre-remediation verification snapshot (head `0084_authorization_grants`). Following the 2A repair implementation (`0085_knowledge_acl`, repository, direct-read guards and legacy exclusions), see [§9 Post-remediation verification](#9-post-remediation-verification-2026-12-05) for the current verdict and reproduced evidence.

**Not acceptance-complete — Phase 2 is not accepted.** The candidate is an early **2A** slice: a pure, Knowledge-owned ACL evaluator and a static content-entry-point inventory, each with contract tests. It does not yet constitute a runtime Knowledge ACL. No production caller invokes the evaluator; no ACL persistence, migration, management API, direct-read guard, protected retrieval, replay or Tool integration exists.

| Dimension | Result |
|---|---|
| Executed tests | Pass **in their implemented scope** (8 new tests; 100% module statement coverage). |
| Requirement coverage | FR-1, FR-2, FR-6 **partial**; FR-3, FR-4, FR-5 **not implemented**. |
| Acceptance criteria | **0 of 6** (A1–A6) fully evidenced; all pending. |
| Hard gates | **0 of 3** (C1–C3) passed; all pending. |
| Planned test cases | **2 passed / 2 partial / 11 pending** of 15. |
| Task gates | T0 satisfied; T1, T2, T6 partial; T3–T5 not started. **2A not accepted; 2B blocked** by the explicit 2A dependency (`03`, `08`). |
| Findings | **6 P1, 4 P2, 2 P3** — all open; none waived. |

The passing regression suite demonstrates that the new standalone module does **not** regress existing Phase 0/1 or Knowledge behavior. It does **not** demonstrate that Knowledge ACL is enforced on any real request. Six of nine functional/critical gaps are P1 because they leave acceptance criteria unverifiable or security invariants unenforced. No P0 defect was observed in the executed scope, but the unimplemented paths have no safety evidence; absence of evidence is not evidence of safety.

Severity: **P1** = blocks acceptance, makes an acceptance criterion unverifiable, or leaves a security invariant unenforced. **P2** = must be closed before acceptance. **P3** = residual risk or documentation/environment defect to record.

## 2. Reproduced evidence

All checks below were re-executed by the verifier on 2026-12-05 against the candidate described in the header. They reproduce, and do not extend, the evidence recorded in [06](06-test-report.md) §8.

| Check | Command / method | Result |
|---|---|---|
| New unit + inventory tests | `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 1.53s` |
| ACL module statement coverage | `pytest … --cov=agent_platform.business_capabilities.knowledge.acl --cov-report=term-missing` | `51` statements, `0` missed, **100%** |
| Phase 0/1 + Knowledge non-PostgreSQL regression | `pytest … -m 'not postgres' -q` (six files) | `43 passed, 28 deselected in 2.39s` |
| Phase 0/1 + Knowledge PostgreSQL regression | Fresh disposable `pgvector/pgvector:pg17` database, `alembic upgrade head`, `pytest … -m postgres -q` | `27 passed, 1 skipped, 32 deselected, 19 warnings in 34.90s` |
| Lint | `ruff check` on `acl.py` and the two new test files | `All checks passed!` |
| Formatting (changed files) | `ruff format --check` on the three new Python files | `3 files already formatted` |
| Architecture gate | `scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Migration graph | `alembic heads` | single head `0084_authorization_grants` |
| Production-caller search | repository-wide `grep` for `evaluate_acl`, `AclBinding`, `knowledge_acl_bindings` | only definitions in `acl.py` and imports in the two new test files; **no production caller** |

The single PostgreSQL skip is the opt-in Milvus test `test_live_vector_publication_and_agent_retrieval` at `backend/tests/test_knowledge_workspace.py:472`. The 19 warnings are Alembic configuration deprecation warnings. The earlier harness defects (a plain `postgresql://` URL causing fixture errors, and a stale local test database) are documented in [06](06-test-report.md) §7–8; the final run used `AGENT_DATABASE_URL` for Alembic, `TEST_DATABASE_URL=postgresql+asyncpg://…` for pytest, and a newly created database. No CI run is attached. Performance, capacity and real traffic are outside the stage gates per [05](05-acceptance-plan.md).

Environment limits to carry forward: real Milvus coverage is disabled by the existing opt-in test; a backend-wide `ruff format --check` reports 52 pre-existing files requiring formatting under locked Ruff 0.16.8, all outside this change scope; the candidate is an uncommitted working tree with no stable SHA or CI provenance.

## 3. Requirement-to-implementation traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| FR-1 Evaluate protected KB/Document access | `backend/src/agent_platform/business_capabilities/knowledge/acl.py:53-90` (`evaluate_acl`) implements empty-policy deny, KB-local deny, document-wide deny, independent KB ALLOW requirement, exact scope/action/subject/lifecycle matching, `ACL_SCOPE_MISSING` guard and deterministic `matched_ids`. | `P2-UT-01` plus five further cases in `test_knowledge_acl.py` (multi-library path, link requirement, lifecycle, scope, missing scope). | **Partial.** Pure evaluator is correct and fully covered, but there is no protected-request integration, no live identity/scope resolution, and no persisted decision record before disclosure. |
| FR-2 Manage ACL and guard direct reads | `acl.py:17-33` (`AclBindingKey`) canonicalizes USER UUIDs, restricts ROLE to `ROLE_NAMES`, rejects unsupported subject types and malformed IDs. | `P2-UT-02` (`test_canonical_subject_keys_reject_unapproved_subject_types`). | **Partial.** No `M-KNOWLEDGE-ACL` migration, repository, admin management API, transactional revision/audit, idempotency or direct-read guard. No content route calls the evaluator. |
| FR-3 Filter protected retrieval | None. `Retrieval._search` still builds `{"id", "text": excerpt}` and invokes the reranker before any document ACL (independent review §2). | `P2-UT-03`, `P2-IT-03` pending. | **Not implemented.** No prefilter, bounded candidate budget, backend scope token, authoritative PostgreSQL recheck, reranker filtering or projection checkpoint. |
| FR-4 Revoke and revalidate history | None. | `P2-UT-04`, `P2-IT-04` pending. | **Not implemented.** No provenance validation, projection replay/retry, next-model-request capture or refresh-without-re-embedding evidence. |
| FR-5 Gate the knowledge query Tool | None. | `P2-UT-05`, `P2-IT-05` pending. | **Not implemented.** No Tool/ACL composition, exact key/version mapping, ledger-fault blocking or rollback retention. |
| FR-6 Enroll libraries explicitly | `content-entrypoint-inventory.md` + `test_knowledge_acl_inventory.py`: 68 registered method/path/endpoint entries across four routers; a synthetic new Workspace route is detected. | `P2-CM-03` partial; `P2-UT-06`, `P2-IT-06` pending. | **Partial.** Static route registration only. No per-library enrollment, populated migration, principal-type behavior or legacy comparison; the [library disposition](library-enrollment-disposition.md) is unpopulated and its production disposition blocks activation. |

Architecture alignment retained: the module stays inside the Knowledge-owned boundary (`03` §Implementation boundary), uses `READ`/`SEARCH` consistent with architecture §4.4, and defers Collection and organizational subjects per [AUTH-06](adr-auth-06-collection-boundary.md) and [02](02-requirements.md). The [shared decision contract](../shared-decision-contract.md) remains a draft application profile; the architecture baseline is authoritative.

## 4. Acceptance coverage status

| Gate | Status in [07](07-acceptance-report.md) | Review verdict |
|---|---|---|
| A1 / AC-1 (empty policy, parent DENY, ACL-PATH) | Pending | **Pending.** Evaluator unit cases pass; `P2-IT-01` must evidence HTTP responses, scoped membership and recorded decisions. |
| A2 / AC-2 (idempotent revoke, revision, no content) | Pending | **Pending.** Binding-key unit case passes; `P2-IT-02` requires transactional idempotency, audited mutations, revision advance and raw post-revoke responses. |
| A3 / AC-3 (protected rerank, no unfiltered fallback) | Pending | **Pending.** No retrieval integration or backend/reranker capture. |
| A4 / AC-4 (next-request omit, projection recovery) | Pending | **Pending.** No replay or projection evidence. |
| A5 / AC-5 (Tool DENY, ledger-fault rollback) | Pending | **Pending.** No Tool composition or fault/rollback evidence. |
| A6 / AC-6 (enrollment, legacy comparison, principals) | Pending | **Pending.** Static inventory only; no populated migration or synthetic enrollment. |
| C1 isolation and denied side effects | Pending | **Pending.** Pure tests cover crossed tenant/business/workspace and missing dimensions; HTTP, task and runtime effects are unverified. |
| C2 additive migration and safe rollback | Pending | **Pending.** Only the integration parent (`0084`) migrated cleanly; no Phase 2 schema, populated upgrade or rollback retention evidence. |
| C3 audit and secret boundaries | Pending | **Pending.** The evaluator returns IDs and a reason; no persisted ALLOW/DENY/mutation records exist for `P2-CM-02` inspection. |

Task gates ([08](08-implementation-breakdown.md)): **T0** satisfied by the signed `09` (development authorized); **T1** partial (evaluator + canonical key, no persistence/recording); **T2** partial (inventory + drift test, no migration/API/guards); **T3–T5** not started; **T6** partial (inventory only). Phase 2A is not accepted, and the documented 2A dependency prevents Phase 2B from starting.

## 5. Findings

### DTR-01 — The ACL evaluator has no production caller; runtime enforcement is absent [P1]

**Location:** `acl.py:53-90`; repository-wide search for `evaluate_acl` / `AclBinding` / `knowledge_acl_bindings`; [06](06-test-report.md) §8.

**Evidence:** The only references are the definitions in `acl.py` and imports in `test_knowledge_acl.py`. No content route, retrieval path, worker or Tool consumes the evaluator. `acl.py` explicitly documents its inputs as a "server-verified path and authenticated user", but no layer in the candidate resolves live identity, tenant/business/workspace or KB membership and records a decision before disclosure.

**Impact:** FR-1 and FR-2 are not operational. A1, A2, C1 and C3 cannot be evidenced. The strongest correct inference from the passing tests is "the pure function is correct", not "protected content is protected".

**Required closure:** Integrate the evaluator into every reviewed content seam (`knowledge/routes.py`, `knowledge/workspace.py`, `customer_service/platform_routes.py`), resolve live identity/scope/link server-side, persist the decision record before emitting metadata or bytes, and add the `P2-IT-01`/`P2-IT-02` HTTP captures.

### DTR-02 — No ACL persistence, migration, management API, transactional revision/audit or direct-read guards [P1]

**Location:** [03](03-technical-design.md) §ACL schema and revision; [08](08-implementation-breakdown.md) T2; [migration allocation register](../migration-allocation-register.md).

**Evidence:** `alembic heads` reports a single head, `0084_authorization_grants`; no Phase 2 migration exists. `M-KNOWLEDGE-ACL` remains **Unallocated** with maintainer approval pending. There is no `knowledge_acl_bindings` table, repository, idempotent admin mutation, Knowledge revision, management audit or direct-read guard. `06` §8 confirms no production caller.

**Impact:** FR-2, FR-6, A2, A6, C2 and C3 are unverifiable. Enrollment and revocation have no durable state.

**Required closure:** Allocate `M-KNOWLEDGE-ACL` before filing any Alembic revision; implement the additive schema, partial uniqueness, repository, guarded admin API and transactional ACL/revision/audit mutation; verify clean and populated upgrade, mode transitions and rollback (`P2-CM-01`).

### DTR-03 — Protected retrieval and the pre-ACL reranker leak are unaddressed [P1]

**Location:** [03](03-technical-design.md) §Implementation seams; [08](08-implementation-breakdown.md) T3, R1/R2; [06](06-test-report.md) §4; independent review §2.

**Evidence:** No changes to `retrieval.py`, `vector_store.py` or `vector_backends.py`. The reranker still receives candidate excerpts before any document ACL. `P2-UT-03` and `P2-IT-03` are pending; real Milvus coverage is disabled by the opt-in test.

**Impact:** FR-3 and A3 are unverifiable. This is the highest-risk leak identified in the requirements review and remains open; a failed or stale adapter has no defined fail-closed behavior in code.

**Required closure:** After 2A acceptance, implement bounded prefilter, candidate budget, backend scope token, authoritative PostgreSQL recheck before text hydration/rerank, projection freshness fail-closed and Milvus filter parity; capture plans and reranker inputs in `P2-IT-03`.

### DTR-04 — Revocation, projection replay and history revalidation are unimplemented [P1]

**Location:** [08](08-implementation-breakdown.md) T4; [06](06-test-report.md) §4.

**Evidence:** No provenance validation, projection checkpoint/replay, next-model-request capture or refresh-without-re-embedding evidence. `P2-UT-04` and `P2-IT-04` pending.

**Impact:** FR-4 and A4 unverifiable; a resumed conversation could reuse material the principal can no longer access.

**Required closure:** Implement selective omit/rebuild of stale summaries and history, advance projection without re-embedding, capture the next model request and assert zero embedding calls on refresh.

### DTR-05 — Knowledge Tool composition and ledger-fault/rollback are unimplemented [P1]

**Location:** [08](08-implementation-breakdown.md) T5, R3; [06](06-test-report.md) §4.

**Evidence:** No `knowledge/tools.py` composition, exact key/version mapping, ledger-fault test or rollback retention evidence. `P2-UT-05` and `P2-IT-05` pending. The Phase 1 acceptance record explicitly excludes `knowledge_search` from its approved allowlist.

**Impact:** FR-5 and A5 unverifiable; a Tool grant could otherwise be mistaken for document-level permission.

**Required closure:** Compose Phase 0/1 boundaries before Knowledge ACL, return authorized content only, block dispatch on required ledger failure and assert zero provider calls plus preserved ACL/audit rows on rollback.

### DTR-06 — Enrollment is a static route list, not a working gate [P1]

**Location:** [content-entrypoint-inventory.md](content-entrypoint-inventory.md):3-25 and §Additional consumer boundaries; [08](08-implementation-breakdown.md) T6, R4/R5; [library disposition](library-enrollment-disposition.md); [AUTH-06 ADR](adr-auth-06-collection-boundary.md).

**Evidence:** The inventory and `test_knowledge_acl_inventory.py` enumerate 68 registered routes across four routers and detect a synthetic new Workspace route. Guard dispositions are labelled "proposed"; reviewers are "proposed"; the downstream caller binding at `inventory:17` is unresolved. Additional non-router consumers (`SkillTestExecutor._knowledge`, `KnowledgeSync.authorize`, `platform_routes.search/vector_search/knowledge_pages`, `workspace.library/list_documents/library_chunks`, `KnowledgeCenter.diff`) are listed but have no behavioral test. The production library disposition is unpopulated and blocks activation. `P2-UT-06`, `P2-IT-06` pending.

**Impact:** FR-6 and A6 unverifiable. Enabling enrollment before these consumers are guarded would let pathless content requests bypass an enrolled link.

**Required closure:** Apply or verify every proposed disposition with a behavioral case, prove the downstream runtime binding, populate per-library dispositions and principal classes, then run `P2-IT-06` with legacy/enrolled/SSO/service/missing-principal comparisons. Do not enable protected enrollment until closed.

### DTR-07 — Eleven of fifteen planned test cases are unexecuted; no integration case exists [P2]

**Location:** [04](04-test-plan.md) §Cases; [06](06-test-report.md) §3–5.

**Evidence:** `P2-UT-01`/`P2-UT-02` pass; `P2-CM-01`/`P2-CM-03` are partial; `P2-UT-03…06`, all six `P2-IT-*`, and `P2-CM-02` are pending. No HTTP, backend-plan, reranker, replay, ledger-fault or migration-upgrade capture exists.

**Impact:** The acceptance plan ([05](05-acceptance-plan.md)) requires evidenced A/C items and no open P0/P1; none of the six IT cases that feed A1–A6 has run.

**Required closure:** Execute and record all 15 cases with actual node IDs, fixtures and captures in `06`; only then re-open the A/C gates.

### DTR-08 — Inventory contract test covers router registration only, not consumer binding or runtime behavior [P2]

**Location:** `test_knowledge_acl_inventory.py`; [content-entrypoint-inventory.md](content-entrypoint-inventory.md):21-25, §Additional consumer boundaries.

**Evidence:** The test compares documented route strings to `APIRoute` registrations on four routers and injects one synthetic Workspace route. It does not dispatch any endpoint, does not assert an ACL decision, and does not cover the non-router consumers listed in §Additional consumer boundaries. `P2-CM-03` therefore remains partial.

**Impact:** Route drift is detected, but the guard/disablement and behavioral evidence required by the inventory's own completeness rule ("exact symbol, caller, guard or disablement, reviewer and behavioral evidence") is absent.

**Required closure:** Add per-consumer binding and behavioral cases that fail on an unguarded protected target and pass with an approved ACL or disabled disposition.

### DTR-09 — Shared decision-contract / audit-field evidence is absent [P2]

**Location:** [03](03-technical-design.md) §Modes, audit and invalidation; [05](05-acceptance-plan.md) C3; [shared decision contract](../shared-decision-contract.md); [06](06-test-report.md) §5.

**Evidence:** `P2-CM-02` is pending; there is no persisted ALLOW, DENY or management-mutation record to inspect. The evaluator returns `matched_ids` and a reason, but no architecture §12.1 decision record is written. The shared decision contract remains a draft with owner approval pending.

**Impact:** C3 cannot be closed; audit completeness, secret boundaries and redacted export are unverified.

**Required closure:** Persist scoped decision records and, once the profile is approved, assert every required field on one ALLOW, one DENY and one mutation, plus absence of private payload.

### DTR-10 — Mode matrix, readiness and rollback for Phase 2 lanes are unverified [P2]

**Location:** [03](03-technical-design.md) §Modes, audit and invalidation; [06](06-test-report.md) §5; [07](07-acceptance-report.md) §3.

**Evidence:** `P2-CM-01` is partial — only the integration parent migrated on a clean database. The `off`/`shadow`/`enforce` matrix, readiness denial, shadow parity, off rollback, row retention and decision-store/ledger fault injection have no Phase 2 evidence.

**Impact:** C2 and the mode-dependent parts of C1/C3 remain pending; no safe cutover or rollback path is demonstrated for the new lane.

**Required closure:** Exercise the full mode matrix and fault set against a populated Phase 2 schema once `M-KNOWLEDGE-ACL` exists.

### DTR-11 — Freeze artifacts and owner input decisions remain draft, proposed or unallocated [P3]

**Location:** [AUTH-06 ADR](adr-auth-06-collection-boundary.md), [library disposition](library-enrollment-disposition.md), [shared decision contract](../shared-decision-contract.md), [migration allocation register](../migration-allocation-register.md), [09](09-requirements-review.md) §Requirements review sign-off record.

**Evidence:** AUTH-06 business scope is approved but pilot library IDs/ACLs, Knowledge owner, supported backend and operational bounds are recorded separately; the shared profile is a draft with owner approval pending; the migration register is Unallocated with maintainer approval pending; the library disposition production section is unpopulated; inventory reviewers are "proposed". The `09` sign-off explicitly carries these into development and does **not** waive them.

**Impact:** Residual governance risk. These are legitimate open work items, not defects in the built code, but they gate enrollment, schema work and activation.

**Required closure:** Populate and approve each artifact before its respective implementation, test or activation gate. This review does not waive, approve or reclassify any of them.

### DTR-12 — Candidate has no immutable identity, CI provenance or complete environment coverage [P3]

**Location:** header of this document; [06](06-test-report.md) §1, §7, Appendix A.

**Evidence:** The candidate is an uncommitted working tree with no commit SHA; the code fingerprint above is a local, reproducible digest, not a signed release artifact. No CI run is attached. Real Milvus coverage is disabled. A backend-wide format check reports 52 pre-existing files requiring formatting. The PostgreSQL run emits Alembic deprecation warnings and required a fresh database plus the `asyncpg` driver URL to reproduce cleanly.

**Impact:** Evidence is reproducible locally but not independently attested; acceptance ([05](05-acceptance-plan.md)) will need a candidate SHA and an owner record that an uncommitted tree cannot supply.

**Required closure:** Commit the candidate, bind SHA in `06`/`07`, attach CI provenance, and record the acceptance owner, date and disposition at formal acceptance.

## 6. Positive findings

- The pure evaluator correctly implements the negotiated FR-1 semantics: empty protected ACL denies, a KB-local DENY is path-local while a document-wide DENY applies to every path, a document ALLOW alone cannot establish a KB path, matching requires exact scope/action/subject/lifecycle, and `matched_ids` are deterministic. A missing business/workspace scope returns `ACL_SCOPE_MISSING` before rule evaluation (finding D1 in [06](06-test-report.md) §7, closed with a red/green regression case).
- Canonical binding keys reject unsupported subject types, unknown roles and malformed user IDs, consistent with the phase boundary that defers Collection and organizational subjects.
- `acl.py` has 100% statement coverage (51/51) across eight focused tests; the new module is lint-clean and format-clean.
- The inventory drift test genuinely detects a newly registered Workspace route and keeps 68 registered routes aligned with the manifest.
- Non-PostgreSQL (43 passed) and fresh-PostgreSQL (27 passed, 1 opt-in skip) regressions show the standalone addition does not regress Phase 0/1 or Knowledge behavior.
- Ruff lint, format, the architecture gate, `git diff --check` and the single Alembic head all pass.
- Document hygiene is coherent after the completeness pass: `09` records **requirements review passed — development authorized** (not acceptance), `[06](06-test-report.md)`/`[07](07-acceptance-report.md)` exist only because tests actually ran, all say **not accepted**, and stale "implementation has not started" headers in `01`–`05`, `08`, `09` and the [README](../README.md) were synchronized to "development in progress / not accepted".

## 7. Closure checklist before acceptance

1. Close **DTR-01/DTR-02**: allocate `M-KNOWLEDGE-ACL`, add the additive schema/repository/management API/transactional revision and audit, wire the evaluator into every content seam with live identity, scope, link resolution and decision recording, and add direct-read guards.
2. Close **DTR-06/DTR-08**: apply or verify every proposed entry-point disposition with behavioral cases, prove the downstream caller binding, populate per-library dispositions, and keep protected enrollment unavailable until done.
3. Execute **P2-IT-01/02/06** and **P2-CM-01/02/03**; collect A1/A2/A6 and C1–C3 evidence. Then hold the **2A** acceptance gate ([03](03-technical-design.md), [08](08-implementation-breakdown.md)).
4. Close **DTR-03/DTR-04/DTR-05/DTR-07/DTR-09/DTR-10** after 2A acceptance: implement T3–T5, execute `P2-IT-03/04/05` and `P2-UT-03…06`, and complete the mode/audit matrix. Collect A3/A4/A5 evidence. Then hold the **2B** acceptance gate.
5. Resolve the lane input decisions (supported backend, production candidate cap, projection-freshness bound, pilot library IDs/ACLs, Knowledge owner) at their rollout gates; close **DTR-11**.
6. Commit the candidate, bind its SHA in `06`/`07`, attach CI provenance, and re-run the full suite, migration/rollback, lint/format and architecture gates against the closed candidate (**DTR-12**).
7. Re-run this review against the closed candidate, then record the acceptance owner, date, disposition and final candidate SHA in [07](07-acceptance-report.md). Production enrollment and activation remain a **separate** approval bound to SHA, tenant scope, evidence and revocation conditions.

## 8. Review record

| Item | Record |
|---|---|
| Owner | JackChow (requirements review owner; see `09`) |
| Verification date | 2026-12-05 (Asia/Shanghai) |
| Verifier | WorkBuddy — independent verification against the local working tree |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2-knowledge-acl`, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`; code fingerprint `7ca771d1…` |
| Reproduced evidence | `8 passed`, coverage `51/51 = 100%`; non-PostgreSQL `43 passed, 28 deselected`; PostgreSQL `27 passed, 1 skipped, 32 deselected` on a fresh migrated database; lint, format, architecture, diff and single-head migration checks pass |
| Review decision | **Not acceptance-complete — not accepted.** 6 P1, 4 P2, 2 P3 findings open; A1–A6 and C1–C3 all pending; 2A not accepted, 2B blocked. |
| Acceptance owner signature | **None.** No owner acceptance verdict has been recorded for Phase 2; [07](07-acceptance-report.md) records "not accepted". |

This review is verification evidence only. It does **not** grant Phase 2 acceptance, does **not** amend the owner's `09` requirements-review sign-off ("Requirements review passed — development authorized"), does **not** waive any carried finding or approve any production input value, and does **not** authorize production enrollment or activation. All findings are carried into development as tracked work to be closed before their respective implementation, test or activation gates. No code was changed, no test was added or removed, and no commit was produced by this review.

---

## 9. Post-remediation verification (2026-12-05)

This section records the independent re-verification of the updated local working tree after the Phase 2A repair implementation ([03](03-technical-design.md) §2A repair implementation, [06](06-test-report.md) §9, [07](07-acceptance-report.md) §6, [08](08-implementation-breakdown.md) §Implementation completeness status). All commands, line numbers and code behaviors below were directly verified against the working tree; no code or tests were modified during this review.

### 9.1 Updated verdict

**Not acceptance-complete — Phase 2A has remaining entrypoint/mode gaps and is not accepted; Phase 2B has not started.**

Compared to Round 1, the working tree now includes the `M-KNOWLEDGE-ACL` schema (`0085_knowledge_acl`), scoped transactional ACL administration (`acl_repository.py`), direct-read enforcement with pre-disclosure decision logging (`acl_reads.py`), legacy-lane fail-closed exclusions (`acl_legacy.py`), and PostgreSQL persistence/HTTP integration tests (`test_knowledge_acl_persistence.py`, `test_knowledge_acl_routes.py`). However:

1. Multiple Knowledge Workspace metadata, task, review, draft/chunk mutation, and `copy_library` endpoints still lack `AclReads` or `require_legacy_libraries` guards (**DTR-13 [P1]**).
2. `shadow` mode in `AclReads.require_document` short-circuits to `404 ACL_ENFORCE_NOT_READY` instead of performing shadow evaluation/parity (**DTR-14 [P2]**).
3. `expires_at` lifecycle, `ACL_SCOPE_MISSING` management auditing, and behavioral tests for several `acl_legacy` consumers remain uncovered in integration tests (**DTR-15 [P2]**).
4. **Phase 2B** (FR-3 protected retrieval/rerank, FR-4 replay/projection recovery, FR-5 Knowledge Tool composition) remains unimplemented and blocked by the 2A acceptance dependency.

| Dimension | Round 2 post-remediation result |
|---|---|
| Executed tests | Non-PostgreSQL `43 passed, 31 deselected` (`2.34s`); PostgreSQL `30 passed, 1 skipped, 43 deselected` (`38.68s`) on a fresh `pgvector:pg17` database migrated to `0085_knowledge_acl`; `acl.py` unit coverage `51/51 = 100%`. |
| Static checks | `alembic heads` = single head `0085_knowledge_acl`; `scripts/check_architecture.py` passed; `ruff check src tests` passed; `ruff format --check` on all 18 added/modified backend Python files passed; `git diff --check` clean. |
| Requirement coverage | FR-1, FR-2, FR-6 **partial** (2A core implemented, remaining workspace/consumer gaps); FR-3, FR-4, FR-5 **not implemented** (2A fail-closed legacy blocking only). |
| Acceptance criteria | A1, A2 **partial** (core HTTP/DB cases pass; remaining 2A endpoints and formal owner review open); A3–A6 **pending**. |
| Hard gates | C1, C2, C3 **partial** (DB scope/rollback/decision-ledger evidence collected; remaining entrypoints, `shadow`/readiness parity, and shared-profile/export checks open). |
| Planned test cases | **4 passed / 4 partial / 7 pending** of 15 (`P2-UT-01/02`, `P2-IT-01/02` pass; `P2-UT-06`, `P2-IT-06`, `P2-CM-01`, `P2-CM-03` partial; `P2-UT-03..05`, `P2-IT-03..05`, `P2-CM-02` pending/partial-pending). |
| Task gates | T0 satisfied; T1, T2, T6 **partial**; T3–T5 **awaiting 2A acceptance**. |
| Findings summary | **7 P1** (`DTR-03..05` open; `DTR-01/02/06` partially remediated with remaining gaps; new `DTR-13`), **6 P2** (`DTR-07..10` partially remediated; new `DTR-14`, `DTR-15`), **3 P3** (`DTR-11`, `DTR-12` open; new `DTR-16`). |

### 9.2 Reproduced post-remediation evidence

| Check | Command / method | Observed result |
|---|---|---|
| Alembic graph | `.venv/bin/alembic heads` | `0085_knowledge_acl (head)` |
| Architecture gate | `.venv/bin/python ../scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | Clean (exit 0) |
| Lint (all backend src & tests) | `.venv/bin/ruff check src tests` | `All checks passed!` |
| Format (18 changed/new backend Python files) | `.venv/bin/ruff format --check ...` | `18 files already formatted` |
| ACL unit statement coverage | `.venv/bin/pytest tests/test_knowledge_acl.py --cov=agent_platform.business_capabilities.knowledge.acl ... --cov-report=term-missing -q` | `6 passed in 0.12s`; `acl.py` `51` statements, `0` missed (`100%`) |
| Non-PostgreSQL regression & contract suite | `.venv/bin/pytest tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py tests/test_knowledge_workspace.py tests/test_knowledge_parse_limits.py tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m "not postgres" -v` | `43 passed, 31 deselected in 2.34s` |
| PostgreSQL regression & integration suite | Fresh `verify_acl_review` DB on `pgvector/pgvector:pg17`, `alembic upgrade head`, `pytest ... -m postgres -v` (dropped DB after run) | `30 passed, 1 skipped, 43 deselected, 20 warnings in 38.68s` (`test_live_vector_publication_and_agent_retrieval` skipped for opt-in Milvus; 20 existing Alembic config deprecation warnings) |

### 9.3 Updated requirement and test-plan traceability

| Requirement / Case | Current implementation & code seams | Test evidence & gap | Status |
|---|---|---|---|
| FR-1 (`P2-UT-01`, `P2-IT-01`) | `acl.py:59-96` (`evaluate_acl`); `acl_reads.py:52-177` (`AclReads.require_document`, `require_preview_result`) resolves live scope/role/link and writes `authorization_decision_records` before returning content or `503 LEDGER_WRITE_FAILED`. | `test_knowledge_acl.py` (6 unit cases) + `test_knowledge_acl_routes.py::test_acl_http_path_precedence_revoke_and_metadata_only_ledger` pass for `detail`, `source`, `download`, `preview`, `library_document_markdown` (plus pathless, `ACL-PATH`, document-wide deny, service-caller deny, ledger fault). Missing `SEARCH` integration and uncovered endpoints in `DTR-13`. | **Partial** |
| FR-2 (`P2-UT-02`, `P2-IT-02`) | `0085_knowledge_acl.py` (tables + partial unique index `uq_knowledge_acl_active`); `acl_repository.py:47-303` (`AclRepository.create`, `revoke`, live admin check, savepoint rejection audit, `knowledge_acl_revisions`, `knowledge_acl_create_operations`); `routes.py:47-61` (`POST /acl/bindings`, `DELETE /acl/bindings/{binding_id}`). | `test_knowledge_acl_persistence.py::test_scoped_create_retry_revoke_and_rollback_retains_rows` + `test_knowledge_acl_routes.py` verify concurrent idempotency, conflict `409`, cross-scope `404`, admin check, revision advance, post-revoke `404` on `source`/`download`/`preview`, and audit rows. Missing guards on remaining endpoints (`DTR-13`) and PG `expires_at` tests (`DTR-15`). | **Partial** |
| FR-3 (`P2-UT-03`, `P2-IT-03`) | 2A temporary fail-closed exclusion only: `acl_legacy.py` applied in `retrieval.py:71`, `service.py:274`, `vector_store.py:180,225`. | `test_knowledge_acl_routes.py` verifies `vector-search`, `/api/v1/knowledge/search`, and `POST /knowledge-workspace/search` withhold/block enrolled libraries. Protected retrieval prefilter, candidate cap, scope token, checkpoint freshness, reranker filtering and Milvus parity remain pending 2B (`DTR-03`). | **Not implemented (2B)** |
| FR-4 (`P2-UT-04`, `P2-IT-04`) | None (`knowledge/semantic.py`, `agent_runtime/worker.py`, `agent_runtime/engine.py` unchanged). | Pending 2B (`DTR-04`). | **Not implemented (2B)** |
| FR-5 (`P2-UT-05`, `P2-IT-05`) | `knowledge/tools.py` unchanged (indirectly blocked on enrolled KBs via `Retrieval.search` -> `require_legacy_libraries`). | Pending 2B (`DTR-05`): no Tool/ACL composition, exact mapping or Tool ledger-fault rollback evidence. | **Not implemented (2B)** |
| FR-6 (`P2-UT-06`, `P2-IT-06`, `P2-CM-03`) | `0085_knowledge_acl.py` (`knowledge_acl_enrollments`, default empty); `acl_legacy.py` (`LEGACY_DOCUMENT`, `require_legacy_libraries`) in `workspace.py`, `center.py`, `ingestion.py`, `open_platform/knowledge.py`; `test_knowledge_acl_inventory.py` checks 70 registered routes. | Legacy baseline comparison and unbound caller denial verified with SQL-seeded enrollment in `test_knowledge_acl_routes.py`. Still pending: `apply` enrollment workflow, populated legacy migration `P2-IT-06`, SSO principal fixture, consumer behavior cases (`DTR-06`, `DTR-08`, `DTR-15`), and populated [library-enrollment-disposition.md](library-enrollment-disposition.md). | **Partial** |
| `P2-CM-01` (modes, migration, rollback) | `settings.py:507` (`knowledge_acl_mode`), `.env.example:15`, `0085_knowledge_acl.py` guarded `downgrade()`. | `test_knowledge_acl_persistence.py` verifies empty downgrade/re-upgrade and populated downgrade refusal; `test_knowledge_acl_routes.py` verifies `off`/`shadow`/`enforce` mode flips fail closed. `shadow` parity evaluation is unimplemented (`DTR-14`), and startup readiness / other lane faults remain pending (`DTR-10`). | **Partial** |
| `P2-CM-02` (decision & mutation audit) | `acl_reads.py:138-171` writes `authorization_decision_records`; `acl_repository.py:95-175,291-301` writes `audit_records`. | PG tests assert `ACL_ALLOW`, `ACL_DENY`, `ACL_PRINCIPAL_UNSUPPORTED`, `matched_acl_ids`, `live_revision`, absence of fixture body text, and `LEDGER_WRITE_FAILED` (`503`). Shared profile remains draft (`DTR-09`/`DTR-11`), `ACL_SCOPE_MISSING` in `AclRepository._scope` skips DB audit (`DTR-15`), and redacted export is unverified. | **Partial** |

### 9.4 Remediation status and new findings

#### Prior findings status (`DTR-01`–`DTR-12`)

| Finding | Post-remediation status | Notes |
|---|---|---|
| `DTR-01 [P1]` | **Partially remediated** | Evaluator is integrated into `detail`, `source`, `download`, `preview`, `library_document_markdown`, `preview_task_result` via `AclReads`; remaining workspace/center endpoints stay open under `DTR-13`. |
| `DTR-02 [P1]` | **Partially remediated** | `0085_knowledge_acl`, `AclRepository`, management endpoints and transactional revision/audit exist; remaining endpoints (`DTR-13`) and `expires_at` PG tests (`DTR-15`) keep this partially open. |
| `DTR-03 [P1]` | **Open (2A mitigated, 2B pending)** | Enrolled KBs are temporarily blocked from search/vector-search/hydration; protected retrieval & reranker ACL filtering await 2B. |
| `DTR-04 [P1]` | **Open (2B pending)** | No change; awaiting 2A acceptance. |
| `DTR-05 [P1]` | **Open (2B pending)** | No change; awaiting 2A acceptance. |
| `DTR-06 [P1]` | **Partially remediated** | `0085` creates `knowledge_acl_enrollments` empty by default and `acl_legacy.py` isolates several lanes; remaining consumer/endpoint gaps (`DTR-13`, `DTR-15`) and unpopulated production disposition keep enrollment unavailable. |
| `DTR-07 [P2]` | **Partially remediated** | Now 4 passed / 4 partial / 7 pending of 15 planned cases (`P2-IT-01` and `P2-IT-02` executed). |
| `DTR-08 [P2]` | **Partially remediated** | Route inventory covers 70 registrations and HTTP tests exercise selected workspace/platform routes; `preview_task_result`, `KnowledgeSync`, `IngestionService`, `KnowledgeCenter.diff`, `SkillTestExecutor._knowledge`, and `DTR-13` routes still lack behavioral cases. |
| `DTR-09 [P2]` | **Partially remediated** | `authorization_decision_records` and `audit_records` populated and inspected in PG; draft shared profile approval, redacted export, and `_scope` rejection audit remain open. |
| `DTR-10 [P2]` | **Partially remediated** | Clean/populated schema upgrade and downgrade retention pass; `shadow` mode parity (`DTR-14`) and full lane readiness matrix remain open. |
| `DTR-11 [P3]` | **Open** | `M-KNOWLEDGE-ACL` is now allocated in [migration-allocation-register.md](../migration-allocation-register.md), while Knowledge owner, inventory reviewers, pilot library dispositions, protected backend bounds, and `shared-decision-contract.md` approval remain open. |
| `DTR-12 [P3]` | **Open** | Working tree remains uncommitted with no candidate SHA or CI provenance. |

#### New findings from post-remediation inspection

##### DTR-13 — Remaining Workspace/Center/Open-Platform endpoints lack ACL or legacy-lane guards [P1]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/routes.py:290-505`; `backend/src/agent_platform/business_capabilities/knowledge/workspace.py:84-154,718-769,941-987,1072-1211,1499-1574`; `backend/src/agent_platform/business_capabilities/knowledge/center.py:214-223`; `backend/src/agent_platform/business_capabilities/open_platform/routes.py:577-630`; [content-entrypoint-inventory.md](content-entrypoint-inventory.md#L63-L132).

**Evidence:** Direct inspection of the post-remediation diff and route handlers shows:
- Read/metadata endpoints touching enrolled libraries/documents without `AclReads` or `require_legacy_libraries` / `LEGACY_DOCUMENT`: `GET /libraries/{kid}/versions` (`library_versions`, returns `document_id` and `title`), `GET /libraries/{kid}/audit` (`library_audit`), `GET /libraries/{kid}/delete-check` (`library_delete_checks`), `GET /tasks` (`tasks`), `GET /documents/{did}/tasks` (`document_tasks`), and `GET /reviews` (`list_reviews`).
- Content-handling/mutation endpoints flagged in [content-entrypoint-inventory.md](content-entrypoint-inventory.md) that still lack `AclReads` or legacy-lane guards: `PUT /documents/{did}/draft` (`save_draft`), `PATCH /libraries/{kid}/chunks/{chunk_id}` (`edit_library_chunk`), `POST /libraries/{kid}/documents/{did}/reprocess` (`reprocess_library_document`), `POST /documents/{did}/preview-tasks` (`start_preview_task`), and `POST /tasks/{tid}/{action}` (`task_action`).
- `POST /libraries/{kid}/copy` (`copy_library`) clones an enrolled KB's links/versions/chunks into a new unenrolled KB without blocking enrolled libraries.
- `open_platform/routes.py` selector endpoints (`eligible_knowledge`, `authorized_knowledge`) still return enrolled KB IDs/names (though downstream `KnowledgeSync.authorize` blocks operations).

**Impact:** Enrolled document titles, review/task/audit metadata, and draft/chunk/copy workflows are reachable outside the ACL decision path, preventing 2A completeness and C1 closure.

**Required closure:** Apply `AclReads` or `require_legacy_libraries` / `LEGACY_DOCUMENT` across every listed route and `copy_library` per the inventory dispositions, and verify each with negative HTTP tests on an enrolled library.

##### DTR-14 — `shadow` mode in `AclReads` short-circuits to `ACL_ENFORCE_NOT_READY` without shadow evaluation [P2]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/acl_reads.py:105-106`; [03-technical-design.md](03-technical-design.md#L75-L83).

**Evidence:** `if not state or self.mode != "enforce": decision = AclDecision(False, "ACL_ENFORCE_NOT_READY")` causes `knowledge_acl_mode="shadow"` to behave identically to `"off"` (returning `404` without evaluating `evaluate_acl`).

**Impact:** `03` §Modes `shadow` semantics ("Evaluate approved enrolled scope without changing the authorized baseline") and `P2-CM-01` shadow parity cannot be demonstrated as specified.

**Required closure:** Either implement non-disclosing shadow ACL evaluation alongside the baseline check in `shadow` mode (logging `matched_acl_ids` and parity outcome) or update `03` §Modes explicitly if 2A intentionally withholds `shadow` reads identically to `off`.

##### DTR-15 — Missing PostgreSQL tests for `expires_at`, `_scope` rejection audit, and remaining `acl_legacy` consumers [P2]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/acl_repository.py:52-57,148-165,213-238`; `backend/tests/test_knowledge_acl_persistence.py`; `backend/tests/test_knowledge_acl_routes.py`; [content-entrypoint-inventory.md](content-entrypoint-inventory.md#L27-L56).

**Evidence:**
- `expires_at` validation (`ACL_EXPIRY_INVALID`) and expiring an active DB row before inserting a replacement binding are implemented in `AclRepository._create_binding` but have no PostgreSQL test in `test_knowledge_acl_persistence.py` or `test_knowledge_acl_routes.py` (tested only in memory in `test_knowledge_acl.py`).
- `AclRepository._scope(actor)` raises `ACL_SCOPE_MISSING` before opening the DB transaction, so missing-scope management rejections leave no `audit_records` entry (unlike `ADMIN_REQUIRED` or `ACL_TARGET_UNAVAILABLE`).
- `KnowledgeSync` (`open_platform/knowledge.py`), `IngestionService.list/pages`, `KnowledgeCenter.diff`, `SkillTestExecutor._knowledge`, and `preview_task_result` have no dedicated behavior test exercising enrolled-library blocking/authorization.

**Required closure:** Add PostgreSQL persistence/HTTP coverage for `expires_at`, clarify/cover missing-scope management auditing, and add behavioral tests for each `acl_legacy` consumer and `preview_task_result`.

##### DTR-16 — Minor documentation hygiene defects in Phase 2 records [P3]

**Location:** [07-acceptance-report.md](07-acceptance-report.md) (`## 6.` headings at lines 64 and 68).

**Evidence:** [07-acceptance-report.md](07-acceptance-report.md) contains two consecutive `## 6.` section headings (`## 6. Acceptance record` and `## 6. Review remediation evidence (2026-12-05)`), and `06` §2 / `07` §5 pre-remediation tables coexisted with unrefreshed `11` until this update.

**Required closure:** Normalize section numbering in `07` when recording the final 2A/2B acceptance update.

### 9.5 Updated closure checklist before acceptance

1. **Close Phase 2A (`DTR-13`, `DTR-14`, `DTR-15`, `DTR-01`, `DTR-02`, `DTR-06`, `DTR-08`, `DTR-09`, `DTR-10`)**:
   - Guard all remaining Workspace/Center/Open-Platform seams listed in `DTR-13` (including `copy_library`), align `shadow` mode behavior with `03` (`DTR-14`), and add behavioral tests for `expires_at`, `preview_task_result`, and every `acl_legacy` consumer (`DTR-15`).
   - Complete `P2-IT-06` (populated legacy migration, SSO/service/missing principals, enrollment apply fixture) and `P2-CM-01/02/03`; populate and approve [library-enrollment-disposition.md](library-enrollment-disposition.md) and reviewers before any enrollment activation.
   - Hold the **Phase 2A acceptance gate**.
2. **Execute Phase 2B (`DTR-03`, `DTR-04`, `DTR-05`, `DTR-07`) after 2A acceptance**:
   - Resolve protected backend, candidate cap, and projection freshness bounds (`DTR-11`); implement and verify T3–T5 (`P2-UT-03..05`, `P2-IT-03..05`), capturing pgvector/Milvus plans, reranker inputs, next-model-request replay, zero re-embedding refresh, and Tool ledger-fault rollback.
3. **Final governance & release hygiene (`DTR-11`, `DTR-12`, `DTR-16`)**:
   - Approve [shared-decision-contract.md](../shared-decision-contract.md), commit the candidate, bind the SHA in `06`/`07`/`11`, attach CI provenance, re-run the full verification suite, and record the acceptance owner signature in `07`.

### 9.6 Post-remediation verification record

| Item | Record |
|---|---|
| Verification date | 2026-12-05 (Asia/Shanghai) |
| Verifier | Antigravity — independent post-remediation verification against the local working tree |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2-knowledge-acl`, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`; migration head `0085_knowledge_acl`; combined backend fingerprint `8b727d31…` |
| Reproduced evidence | Non-PostgreSQL `43 passed, 31 deselected`; PostgreSQL `30 passed, 1 skipped (opt-in Milvus), 43 deselected` on fresh `pgvector:pg17` DB; `acl.py` coverage `51/51 = 100%`; `ruff check`, `ruff format --check` (18 files), `scripts/check_architecture.py`, `git diff --check`, and `alembic heads` all pass |
| Review decision | **Not acceptance-complete — Phase 2A not accepted; Phase 2B not started.** `DTR-01/02/06/07/08/09/10` partially remediated; `DTR-03/04/05/11/12` open; `DTR-13..16` newly identified. |
| Acceptance owner signature | **None.** [07-acceptance-report.md](07-acceptance-report.md) records Phase 2A pending and Phase 2 not accepted. |

## 10. Completeness re-verification (2026-12-06)

This section records a third verification round against the further modified
local working tree, in response to the request to re-check and accept Phase 2
development/test completeness. §§1–9 are preserved as historical records and
remain bound to their own candidates. No repository code or committed tests
were changed; the only executable added was a temporary probe outside the
repository (`/tmp/nd_probe/test_acl_selector_probe.py`).

### 10.1 Candidate and reproducible identity

| Item | Value |
|---|---|
| Candidate | Uncommitted working tree, base `db562793d14cdcf3ede24b4dd05ff597e20daa43` (`db56279`); no commit SHA, CI provenance or owner acceptance signature |
| Migration graph | Single head `0085_knowledge_acl`, verified with `alembic heads` on a fresh database. Not merged into integration, whose head remains `0084_authorization_grants` |
| Combined fingerprint | `7a7095f70a146ab2928c5d9fa0466bcf4397c83478f18920f01e2e095d3799af` |
| §9 fingerprint | `8b727d31…` — **stale**. `acl_legacy.py`, `acl_reads.py`, `acl_repository.py`, `test_knowledge_acl_persistence.py`, `test_knowledge_acl_routes.py` and `git diff -- backend/` all changed after that round |
| Environment | Fresh disposable `pgvector/pgvector:pg17` database migrated to head; the opt-in Milvus test remains skipped |

Reproduction of the combined fingerprint (from the repository root):

```bash
{
  git status --short -- backend | awk '$1=="??"{print $2}' | grep '\.py$' | sort |
    while IFS= read -r f; do sha256sum "$f" | cut -d' ' -f1; done
  git diff -- backend/ | sha256sum | cut -d' ' -f1
} | sha256sum
```

The digest is over the newline-separated full SHA-256 digests of the nine
untracked backend Python files in sorted path order, followed by the
SHA-256 of `git diff -- backend/`. The 12-character per-file prefixes in
this document's header are a human cross-check, not the hash input.

### 10.2 Updated verdict

**Not acceptance-complete — Phase 2A is not accepted; Phase 2B has not
started.** The 2A repair is substantially more complete than the Round 1
candidate: `0085_knowledge_acl`, `AclRepository`, `AclReads`, the
`acl_legacy.py` fail-closed exclusions and PostgreSQL integration tests all
exist and pass in their targeted scope. However this round found one genuine
regression of a pre-existing test and one residual fail-open metadata
surface, both of which block the acceptance gates.

| Dimension | 2026-12-06 result |
|---|---|
| Static gates | Pass: `ruff check`, `ruff format --check` (19 files), `scripts/check_architecture.py`, `git diff --check`, single Alembic head `0085_knowledge_acl`. |
| Targeted 2A tests | Pass: `8 passed in 0.80s` (unit + inventory); `4 passed, 2 warnings in 8.60s` (PostgreSQL persistence + HTTP). |
| Full backend suite | **Not green**: `6 failed, 3317 passed, 15 skipped, 569 warnings in 622.46s (0:10:22)`. |
| Pre-existing regression comparison | `5 failed, 1 passed, 4 warnings in 7.54s` on a detached pristine `HEAD` worktree with `PYTHONPATH` pinned to that tree. The retrieval threshold test passes on pristine `HEAD` and fails on the candidate, so that failure is a genuine Phase 2 regression. |
| Requirement coverage | FR-1, FR-2, FR-6 **partial**; FR-3, FR-4, FR-5 **not implemented** (2B). |
| Acceptance criteria | A1, A2, A6 **partial**; A3–A5 **pending**. C1 **open (regressed)**; C2, C3 **partial**. |
| Hard gates | **0 of 3** fully passed. |
| Findings | `DTR-17 [P1]`, `DTR-18 [P1]`, `DTR-19 [P2]` added. Prior `DTR-03/04/05/11/12` and the remaining `DTR-13/15` gaps stay open. |
| Candidate identity | No commit SHA, CI provenance or owner acceptance disposition. |

### 10.3 New findings

##### DTR-17 — `Retrieval.search` regresses a pre-existing threshold test [P1]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/retrieval.py:71`; `backend/src/agent_platform/business_capabilities/knowledge/acl_legacy.py:59-76`; `backend/tests/test_retrieval_thresholds.py::test_thresholds_filter_raw_scores_and_preserve_keyword_channel`.

**Evidence:** `Retrieval.search` now calls `require_legacy_libraries(c, tenant, body.kb_ids)` unconditionally inside `async with self.engine.connect() as c:`. The pre-existing unit test supplies an `asynccontextmanager` that yields `None` as the connection and stubs `many`, so `require_legacy_libraries` -> `one()` raises `AttributeError: 'NoneType' object has no attribute 'execute'`. Reproduced as `1 failed, 3 passed` in `tests/test_retrieval_thresholds.py`. The same test passes on a detached pristine `HEAD` worktree (`5 failed, 1 passed` across the six full-suite failures), and the `acl_legacy` import is absent from that tree. The five other full-suite failures (`test_agent_execution_phase4_*`) fail identically on pristine `HEAD` and are pre-existing/environmental, not Phase 2 regressions.

**Impact:** The backend suite is no longer green. A correctness regression in an existing retrieval path blocks the test exit criterion and C1/C2 evidence, and therefore 2A acceptance.

**Required closure:** Apply the legacy-lane predicate only when a real connection is available (or make the guard tolerant of the existing harness without weakening enforcement), keep `test_retrieval_thresholds.py` green, and re-run the full backend suite plus the targeted 2A suites against the closed candidate.

##### DTR-18 — Selector and aggregate entry points still disclose enrolled libraries [P1]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/service.py:46-76` (`KnowledgeService.bases`); `backend/src/agent_platform/business_capabilities/knowledge/center.py:84-92` (`applications`), `:295-360` (`overview`); `backend/src/agent_platform/applications/customer_service/platform_routes.py:1122-1124` (`bases`); [content-entrypoint-inventory.md](content-entrypoint-inventory.md#selector-aggregate-and-disclosure-re-verification-2026-12-06).

**Evidence:** None of these queries applies `LEGACY_LIBRARY` or `require_legacy_libraries`. `bases` selects `knowledge_bases k` with tenant, enabled and resource scope only; `applications` selects `knowledge_applications` unfiltered; `overview` aggregates documents, chunks, tasks and `knowledge.search` audit events with resource scope only. A live probe on a fresh migrated database seeded one enrolled and one legacy library and printed `PROBE bases contains protected: True contains legacy: True`. The `applications` and `overview` responses had no seeded rows or counts (`items: 0`, `document_total: None`), so those are code-level gaps rather than demonstrated leaks. `open_platform/routes.py` selectors were fixed in the prior round; the platform `bases` selector is a different, still-unguarded route.

**Impact:** Enrolled library IDs, names and aggregate counts remain reachable outside the ACL decision path. This directly contradicts the 2A fail-closed legacy-lane design ([03](03-technical-design.md) §2A post-review guard and shadow behavior) and prevents C1 closure.

**Required closure:** Add `LEGACY_LIBRARY` filtering (or an equivalent approved exclusion) to `bases`, `applications`, `overview` and the platform selector; add negative HTTP tests with an enrolled library for each; update the inventory evidence.

##### DTR-19 — Review identity and status lines were stale [P2]

**Location:** Header of this document (§9 fingerprint `8b727d31…`); [README.md](../README.md) basis; [08-implementation-breakdown.md](08-implementation-breakdown.md) development baseline; [migration-allocation-register.md](../migration-allocation-register.md) header.

**Evidence:** The §9 fingerprint no longer matched the tree (`8b727d31…` vs recomputed `7a7095f70a14…`), and README, `08` and the register described `0084_authorization_grants` as the current single head with "pending migration allocation", although `0085_knowledge_acl` is reserved and present. DTR-16's duplicate section numbering in `07` was already corrected.

**Impact:** Evidence could not be bound to a reproducible candidate, and readers could conclude the migration was still unallocated. These are traceability defects rather than runtime defects.

**Required closure:** Corrected in this round: the header fingerprint and method are refreshed, README/register distinguish the integration head from the development-tree head, and `08` states that `M-KNOWLEDGE-ACL` now covers T2. Re-verify the fingerprint and status lines on every future candidate.

### 10.4 Reproduced evidence

| Check | Command / method | Observed result |
|---|---|---|
| Alembic graph | `alembic heads` on a fresh database | `0085_knowledge_acl (head)` |
| Architecture gate | `scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Lint | `ruff check` on the 9 new/changed ACL files | `All checks passed!` |
| Format | `ruff format --check` on 19 changed/new backend Python files | `19 files already formatted` |
| Evaluator + inventory | `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 0.80s` |
| PostgreSQL 2A suites | `pytest tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m postgres -q` | `4 passed, 2 warnings in 8.60s` |
| Threshold test | `pytest tests/test_retrieval_thresholds.py -q` | `1 failed, 3 passed` |
| Full backend suite | `pytest -q --basetemp=/tmp/nd_pytest_tmp/full_recheck` | `6 failed, 3317 passed, 15 skipped, 569 warnings in 622.46s` |
| Pristine `HEAD` comparison | Detached `git worktree` at `HEAD`, `PYTHONPATH` pinned to that tree | `5 failed, 1 passed, 4 warnings in 7.54s` |
| Live selector probe | Temporary probe with one enrolled and one legacy library | `PROBE bases contains protected: True contains legacy: True` |

The full-suite run required a clean `--basetemp` outside the sandbox-managed
temporary directory; otherwise a `sitecustomize.py` `tmp_path` broker raises
`FileExistsError` setup errors unrelated to the candidate. `TEST_DATABASE_URL`,
`AGENT_DATABASE_URL` and `MIGRATION_TEST_DATABASE_URL` were pointed at the
same fresh migrated database.

### 10.5 Updated closure checklist before acceptance

1. **Close DTR-17 and DTR-18 before any 2A acceptance**: restore a green full backend suite, guard the remaining selector/aggregate seams with negative HTTP tests, and re-run all static gates and targeted 2A suites.
2. **Finish the remaining 2A work**: `DTR-13/15` endpoint and consumer behavior cases, `P2-IT-06` enrollment apply-disposition and SSO fixture, complete mode/readiness matrix, and the shared decision/audit profile ([07](07-acceptance-report.md#9-completeness-re-verification-and-acceptance-decision-2026-12-06)).
3. **Bind the candidate**: commit the tree, record the SHA in `06`/`07`/`11`, attach CI provenance, and re-run the full verification suite against that immutable candidate (`DTR-12`).
4. **Execute Phase 2B after 2A acceptance**: implement and verify FR-3/FR-4/FR-5 (`DTR-03/04/05`) with the protected backend, candidate cap, projection freshness and Tool ledger-fault decisions (`DTR-11`).
5. **Record formal acceptance**: only after A1–A6 and C1–C3 are evidenced, record the acceptance owner, date, disposition and final candidate SHA in `07`. Production enrollment and activation remain a separate approval.

### 10.6 Verification record

| Item | Record |
|---|---|
| Verification date | 2026-12-06 (Asia/Shanghai) |
| Verifier | WorkBuddy — completeness re-verification against the further modified local working tree |
| Candidate | Uncommitted working tree, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`; migration head `0085_knowledge_acl`; combined fingerprint `7a7095f70a14…` |
| Reproduced evidence | Static gates pass; targeted 2A suites pass (`8` + `4`); full backend suite `6 failed, 3317 passed, 15 skipped`; pristine `HEAD` `5 failed, 1 passed`; live selector probe confirms enrolled-library disclosure |
| Review decision | **Not acceptance-complete — Phase 2A not accepted; Phase 2B not started.** New `DTR-17 [P1]`, `DTR-18 [P1]`, `DTR-19 [P2]`; prior open findings unchanged. |
| Acceptance owner signature | **None.** [07-acceptance-report.md](07-acceptance-report.md#9-completeness-re-verification-and-acceptance-decision-2026-12-06) records Phase 2 as not accepted. |

## 11. Fresh review round (2026-12-06)

A new review was requested against the latest code and the existing review
documents. All review artifacts remain in this phase directory; no separate
review directory was created. Sections 1–10 are preserved as historical
records.

### 11.1 Scope and candidate identity

The workspace is **byte-identical** to the §10 candidate: HEAD `db56279`,
migration head `0085_knowledge_acl`, and combined backend fingerprint
`7a7095f70a146ab2928c5d9fa0466bcf4397c83478f18920f01e2e095d3799af`
(reproduced again this round). No file outside the temporary probe directory
has a modification time later than the §10 writes, and `git status --short`
reports the same 12 modified and 11 untracked paths. This round therefore
does **not** claim a new candidate: it treats the review documents as claims
and checks those claims against the current code, then looks for issues the
earlier rounds did not record.

| Document | Claim checked | Result |
|---|---|---|
| [03](03-technical-design.md) §2A post-review guard | Selector/aggregate seams must be closed to enrolled libraries | **Refuted** — DTR-18 persists (`bases`, `applications`, `overview`, platform `bases` unfiltered) |
| [11](11-development-test-review.md) §10.3, DTR-17 | Retrieval threshold test regresses | **Confirmed** — `1 failed, 3 passed` again this round |
| [11](11-development-test-review.md) §9.4, DTR-13 | Remaining workspace/center endpoints guarded | **Confirmed closed in code** — `copy_library`, `library_versions`, `library_audit`, `library_delete_checks`, `tasks`, `reviews`, `diff` all apply `require_legacy_*` or `LEGACY_*` |
| [11](11-development-test-review.md) §9.4, DTR-14 | Shadow mode evaluates candidate parity | **Confirmed closed in code** — `acl_reads.py` computes `candidate`, records `candidate_decision`/`comparison`, and still denies disclosure |
| [06](06-test-report.md) §10, DTR-15 | Expiry, scope-audit and consumer tests added | **Partially confirmed** — expiry/scope rejection assertions exist in the two persistence/HTTP test nodes; no dedicated test node per consumer (`expires_at` is covered inside `test_scoped_create_retry_revoke_and_rollback_retains_rows`) |
| [08](08-implementation-breakdown.md) reality register | Inventory dispositions implemented | **Partially confirmed** — route guards exist, but rule-administration route principals and decision-to-disclosure binding were not covered |

### 11.2 Updated verdict

**Not acceptance-complete — Phase 2A is not accepted; Phase 2B has not
started.** DTR-17 and DTR-18 from §10 remain open and were reproduced again.
Two additional findings were identified in this round:

| Dimension | Round 4 result |
|---|---|
| Static gates | Pass: `alembic heads` = `0085_knowledge_acl`; `ruff check src tests`; `ruff format --check` (19 files); `scripts/check_architecture.py`; `git diff --check`. |
| Targeted 2A tests | Pass: `8 passed in 0.63s` unit/inventory; `4 passed, 2 warnings in 8.80s` PostgreSQL persistence/HTTP. |
| Pre-existing regression | **Still failing**: `tests/test_retrieval_thresholds.py::test_thresholds_filter_raw_scores_and_preserve_keyword_channel` → `1 failed, 3 passed` (`AttributeError: 'NoneType' object has no attribute 'execute'`). |
| New findings | `DTR-20 [P2]`, `DTR-21 [P1]`. |
| Acceptance criteria | Unchanged: A1/A2/A6 partial, A3–A5 pending; C1 open, C2/C3 partial. |
| Candidate identity | Unchanged: no commit SHA, CI provenance or owner acceptance disposition. |

### 11.3 New findings

##### DTR-20 — ACL administration routes declare `Reader` rather than `Admin` [P2]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/routes.py:48-62` (`create_acl_binding`, `revoke_acl_binding`); [content-entrypoint-inventory.md](content-entrypoint-inventory.md) manifest rows "Trusted live admin; scoped mutation and audit"; `backend/src/agent_platform/core_platform/platform_services/identity/access.py:257-260` (`Admin = Depends(require("admin"))`, `Reader = Depends(principal)`).

**Evidence:** Both ACL mutation endpoints declare `user: Reader`, i.e. any
authenticated principal, while every other Knowledge management mutation in
the same router (`create_folder`, `upload`, `save_draft`, `copy_library`,
`save_settings`, `publish`, `decide_review`, `task_action`, …) declares
`user: Admin`. The documented seam in the inventory is "Trusted live admin".
Authorization currently relies solely on `AclRepository._require_admin`,
which checks `live_role(...) == "admin"` inside the repository transaction and
writes an `ADMIN_REQUIRED` audit row on rejection. No route-level admin
dependency exists.

**Impact:** No privilege escalation was observed because the repository check
rejects non-admins, but the route contract, generated API surface and
defense-in-depth are weaker than documented. A future caller or refactor that
bypasses `_require_admin` would expose direct ACL mutation to any reader.

**Required closure:** Change both endpoints to `user: Admin`, keep the
repository check as defense in depth, and add a negative HTTP case showing a
non-admin receives `403` without a mutation audit side effect.

##### DTR-21 — ACL decision and content disclosure are in separate transactions; revocation between them is not detected [P1]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/acl_reads.py:52-177` (`require_document` opens `engine.begin()`); `backend/src/agent_platform/business_capabilities/knowledge/routes.py:214-240,257-268,272-289,355-376` (`detail`, `source`, `download`, `preview`, `library_document_markdown` call `require_document` and then a separate service read); `backend/src/agent_platform/business_capabilities/knowledge/center.py:262-295` (`diff`); architecture §12.2 ("recheck live revision before protected decisions").

**Evidence:** `require_document` takes `FOR SHARE` on the revision row,
evaluates ACL, writes `authorization_decision_records`, and commits. The route
then opens a new connection and fetches document/version bytes with no
revision, correlation ID or decision handle passed to the read. A focused
probe (`/tmp/nd_probe/test_acl_toctou_probe.py`) revoked the binding and
incremented the revision immediately after `require_document` returned and
before the content read; the request still returned HTTP 200 with the marker
content: `PROBE revoke-after-decision status: 200 content disclosed: True revoke happened: True`.

**Impact:** A protected document can be disclosed after its ACL has been
revoked if revocation lands between decision and disclosure. This weakens the
explicit DENY/revocation invariant and C1, and it is not covered by the
existing post-revoke tests, which revoke before issuing a new request.
Architecture §12.2 requires stale state to be detected at execution time.

**Required closure:** Bind the authorization decision to the disclosure:
either perform the protected read inside the same transaction as the decision
and recheck the revision immediately before returning content, or carry the
recorded `live_revision` into the content read and fail closed if it advanced.
Add a deterministic test that revokes after the decision and asserts no
content is returned. Extend the same treatment to `require_preview_result`
and `center.diff`.

### 11.4 Reproduced evidence

| Check | Command / method | Observed result |
|---|---|---|
| Alembic graph | `alembic heads` | `0085_knowledge_acl (head)` |
| Lint | `ruff check src tests` | `All checks passed!` |
| Format | `ruff format --check` on 19 changed/new backend Python files | `19 files already formatted` |
| Architecture gate | `scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Unit + inventory | `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 0.63s` |
| PostgreSQL 2A suites | `pytest tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m postgres -q` | `4 passed, 2 warnings in 8.80s` |
| Regression | `pytest tests/test_retrieval_thresholds.py -q` | `1 failed, 3 passed` |
| Route-principal inspection | `grep` of `@router` decorators and `user:` annotations in `routes.py` | ACL create/revoke use `Reader`; all other management mutations use `Admin` |
| Decision/disclosure probe | `/tmp/nd_probe/test_acl_toctou_probe.py` against a fresh migrated database | `PROBE revoke-after-decision status: 200 content disclosed: True revoke happened: True` |

The probes were temporary files outside the repository. No repository code,
test or document was changed by the probes themselves.

### 11.5 Updated closure checklist before acceptance

1. Close **DTR-17** (restore a green full backend suite), **DTR-18** (guard
   selectors/aggregates with negative HTTP tests), **DTR-20** (`Admin` route
   dependencies plus a non-admin negative case) and **DTR-21** (bind decision
   to disclosure, recheck live revision, deterministic revocation test).
2. Finish the remaining 2A work: `DTR-13/15` behavior cases and audit
   coverage, `P2-IT-06` enrollment apply-disposition and SSO fixture, full
   mode/readiness matrix, and shared decision/audit profile.
3. Commit the candidate, bind its SHA in `06`/`07`/`11`, attach CI provenance
   and re-run the full verification suite (`DTR-12`).
4. Execute Phase 2B only after 2A acceptance (`DTR-03/04/05`, `DTR-11`).
5. Record formal acceptance only after A1–A6 and C1–C3 are evidenced;
   production enrollment and activation remain a separate approval.

### 11.6 Verification record

| Item | Record |
|---|---|
| Verification date | 2026-12-06 (Asia/Shanghai) |
| Verifier | WorkBuddy — fresh review round against the existing review documents and the unchanged local working tree |
| Candidate | Uncommitted working tree, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`; migration head `0085_knowledge_acl`; combined fingerprint `7a7095f70a146ab2928c5d9fa0466bcf4397c83478f18920f01e2e095d3799af` (unchanged from §10) |
| Reproduced evidence | Static gates pass; `8` + `4` targeted tests pass; DTR-17 regression reproduced; DTR-18 persists; DTR-20 route-principal mismatch found; DTR-21 revocation/disclosure gap demonstrated |
| Review decision | **Not acceptance-complete — Phase 2A not accepted; Phase 2B not started.** `DTR-17`, `DTR-18`, `DTR-21` open at P1; `DTR-20` open at P2; prior open findings unchanged. |
| Acceptance owner signature | **None.** [07-acceptance-report.md](07-acceptance-report.md#10-fresh-review-round-reaffirmation-2026-12-06) records Phase 2 as not accepted. |

## 12. Remediation review (2026-12-06)

### 12.1 Scope and candidate

This round reviews a **genuinely new candidate**: the combined backend
fingerprint moved from `7a7095f70a14…` (Round 4) to
`df7f2603ec745b23df3a895707e50bf081a84efd77eaf309701bac6cba68b2e5`.
Only `acl_reads.py`, `test_knowledge_acl_routes.py` and the tracked backend
diff changed; the other seven untracked backend files kept their Round 4
digests. HEAD remains `db56279`, migration head `0085_knowledge_acl`.

Seven production files were modified: `retrieval.py`, `service.py`,
`center.py`, `workspace.py`, `routes.py`, `ingestion.py` and `vector_store.py`,
plus the new `AclReads`/test changes. All review artifacts remain in this
phase directory. The probes used were temporary files outside the repository;
no repository code, test or document was changed by this review.

### 12.2 Verdict

**Not acceptance-complete — Phase 2A is still not accepted; Phase 2B has not
started.** All four runtime findings from Round 4 are closed and verified:
the retrieval regression is gone, the selector no longer discloses enrolled
libraries, ACL mutation routes require `Admin`, and a revocation between
decision and disclosure now fails closed. One new P3 documentation/consistency
finding (DTR-22) was recorded. The remaining blockers are evidence and
governance gates, not the four runtime defects: DTR-01/02/06 are only
partially remediated, A1/A2/A6 and C1–C3 are not fully evidenced, the
enrollment apply-disposition, SSO fixture, readiness matrix and shared audit
profile are open, and there is no bound candidate SHA or owner signature.

| Dimension | Round 5 result |
|---|---|
| Static gates | Pass: `alembic heads` = `0085_knowledge_acl`; `ruff check src tests`; `ruff format --check` (19 files); architecture gate; `git diff --check`. |
| Unit + inventory | `8 passed in 0.81s`. |
| Retrieval threshold regression | `4 passed in 0.17s` — DTR-17 closed. |
| PostgreSQL 2A suites | `4 passed, 2 warnings in 10.34s`. |
| Full backend suite | `5 failed, 3318 passed, 15 skipped, 564 warnings in 625.08s (0:10:25)`. The five failures are the previously proven pre-existing phase-4 environment failures; no Phase 2 regression remains. |
| New findings | `DTR-22 [P3]`; the four Round 4 findings are closed. |
| Candidate identity | Uncommitted tree; no SHA, CI provenance or owner acceptance disposition. |

### 12.3 Finding dispositions

| Finding | Fix observed in code | Verification |
|---|---|---|
| DTR-17 [P1] | `Retrieval.search` no longer calls `require_legacy_libraries` on the connection; `LEGACY_LIBRARY` is applied in the KB resolution SQL instead. | `test_retrieval_thresholds.py` → `4 passed`; full suite failure count dropped from 6 to 5 with the identical pre-existing set. |
| DTR-18 [P1] | `LEGACY_LIBRARY` added to `KnowledgeService.bases`, `KnowledgeCenter.applications`/`application`/`update_application`/`overview`, and `LEGACY_APPLICATION`/`LEGACY_SEARCH_EVENT`/`LEGACY_DOCUMENT`/`LEGACY_TASK` applied to application, audit-event, document and task aggregates. `retrieval.py` also gained the predicate. | Selector probe: `PROBE bases contains protected: False contains legacy: True`; application probe: `PROBE applications: ['LegacyApp']` with the protected app excluded; overview probe returned HTTP 200 with only legacy inventory. |
| DTR-20 [P2] | Both `POST`/`DELETE /knowledge-workspace/acl/bindings` now declare `user: Admin`; repository check retained. | Non-admin probe: `PROBE non-admin create: 403 delete: 403`. |
| DTR-21 [P1] | `AclReads` now returns a `ReadPermit` carrying scope, user, role, KB, document, revision and minimum binding expiry. Routes open `disclosure(permit)`, which rechecks live role, revision (`FOR SHARE`), enrollment/link/document path (`FOR SHARE OF e,k,l`) and expiry before the protected read, and rechecks expiry on exit. `workspace.detail/source/preview/preview_result/library_document_markdown` accept the verified connection; `preview_result` also pins the authorized document. The HTTP test exercises revocation-after-decision across six read paths. | Revocation probe: `PROBE revoke-after-decision status: 404 content disclosed: False revoke happened: True`. HTTP suite: `4 passed`, including the new six-path assertions. |

### 12.4 New finding

##### DTR-22 — Protected application references create a persisted but unusable record [P3]

**Location:** `backend/src/agent_platform/business_capabilities/knowledge/center.py:128-168` (`create_application`), `:169-215` (`update_application`), `:110-127` (`applications`/`application`), `:453-491` (`test`).

**Evidence:** `create_application` and `update_application` do not reject
`knowledge_base_ids` that reference enrolled libraries, while list/get/update
apply `LEGACY_APPLICATION` and therefore hide such records. A probe that
created an application referencing an enrolled KB observed:
`PROBE protected app id persisted: True`, `PROBE protected app get: 404 test: 404`,
and `PROBE applications: ['LegacyApp']`. Retrieval itself fails closed because
`LEGACY_LIBRARY` filters the protected KB, so no content is disclosed.

**Impact:** An admin receives `201` for an application that is immediately
invisible and untestable. This is a consistency/operability defect, not a
disclosure path; it does not block the C1 boundary by itself.

**Required closure:** Reject protected `knowledge_base_ids` in create/update
with an explicit domain error, or document the hidden-record behavior and
provide a management path to remove the reference. Add a negative HTTP case.

### 12.5 Reproduced evidence

| Check | Method | Result |
|---|---|---|
| Alembic graph | `alembic heads` | `0085_knowledge_acl (head)` |
| Lint / format | `ruff check src tests`; `ruff format --check` (19 files) | `All checks passed!`; `19 files already formatted` |
| Architecture / patch | `scripts/check_architecture.py`; `git diff --check` | pass; clean |
| Unit + inventory | `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 0.81s` |
| Threshold regression | `pytest tests/test_retrieval_thresholds.py -q` | `4 passed in 0.17s` |
| PostgreSQL 2A | `pytest tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m postgres -q` | `4 passed, 2 warnings in 10.34s` |
| Full suite | `pytest -q --basetemp=/tmp/nd_pytest_tmp/r5_full` | `5 failed, 3318 passed, 15 skipped, 564 warnings in 625.08s` |
| Selector probe | `/tmp/nd_probe/test_acl_selector_probe.py` | `PROBE bases contains protected: False contains legacy: True` |
| Application/overview probe | `/tmp/nd_probe/test_acl_selector_probe2.py` | `PROBE applications: ['LegacyApp']`; protected app get/test `404` |
| Revocation probe | `/tmp/nd_probe/test_acl_toctou_probe.py` | `PROBE revoke-after-decision status: 404 content disclosed: False` |
| Admin probe | `/tmp/nd_probe/test_acl_admin_probe.py` | `PROBE non-admin create: 403 delete: 403` |

The five full-suite failures are `test_agent_execution_phase4_{orchestration,
registry,runtime_host,sandbox}.py`, previously proven to fail identically on
pristine `HEAD`; they are environmental and outside this change scope.

### 12.6 Closure checklist before acceptance

1. Close **DTR-22** (explicit rejection or documented disposition for
   protected application references) and finish the remaining 2A evidence:
   `P2-IT-06` enrollment apply-disposition and SSO fixture, full mode/readiness
   matrix, shared decision/audit profile, and the remaining behavior cases
   under DTR-01/02/06/08/09/10/15.
2. Commit the candidate, bind its SHA in `06`/`07`/`11`, attach CI provenance
   and re-run the full verification suite against that immutable candidate
   (`DTR-12`).
3. Execute Phase 2B only after 2A acceptance (`DTR-03/04/05`, `DTR-11`).
4. Record formal acceptance only after A1–A6 and C1–C3 are evidenced, with
   owner, date, disposition and final candidate SHA in `07`. Production
   enrollment and activation remain a separate approval.

### 12.7 Verification record

| Item | Record |
|---|---|
| Verification date | 2026-12-06 (Asia/Shanghai) |
| Verifier | WorkBuddy — remediation review against a new candidate fingerprint |
| Candidate | Uncommitted working tree, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`; migration head `0085_knowledge_acl`; combined fingerprint `df7f2603ec74…` |
| Reproduced evidence | Static gates pass; `8` + `4` targeted tests pass; `4 passed` threshold suite; full suite `5 failed, 3318 passed, 15 skipped`; four live probes confirm DTR-17/18/20/21 closed; DTR-22 added |
| Review decision | **Not acceptance-complete — Phase 2A not accepted; Phase 2B not started.** Round 4 P1/P2 runtime findings closed; evidence/governance gates remain open. |
| Acceptance owner signature | **None.** [07-acceptance-report.md](07-acceptance-report.md#11-third-review-remediation-2026-12-06) records Phase 2 as not accepted. |

### 12.8 Parallel verification and evidence reconciliation

A second remediation record was written in parallel to
[06 §13](06-test-report.md#13-third-review-remediation-2026-12-06) and
[07 §11](07-acceptance-report.md#11-third-review-remediation-2026-12-06)
against the same working tree. It reports a different fingerprint
(`0ed619231397…`) and a fully green full suite (`3323 passed, 15 skipped`).
This review reports `df7f2603ec74…` and `5 failed, 3318 passed, 15 skipped`.
The difference is exactly the five `test_agent_execution_phase4_*` failures
that were previously proven to fail on pristine `HEAD`; both runs agree that
no Phase 2 regression remains and that DTR-17/18/20/21 are closed. The
fingerprint discrepancy indicates the two runs did not bind an identical
input set even though the working tree was unchanged during this review;
neither value is a signed release identity. Before acceptance, one candidate
must be committed, its SHA bound in `06`/`07`/`11`, and the full suite re-run
against that immutable revision (`DTR-12`). The two records are preserved
rather than merged because each is bound to its own executed evidence.

## 13. Owner verdict (2026-12-06)

Acceptance owner **JackChow** decided on 2026-12-06 (Asia/Shanghai) that
evidence- and governance-type review points are outside the functional
acceptance scope. They are not registered as findings and will not be
considered in code or function acceptance checks for this phase or later
phases. The decision is recorded here so the document history stays
coherent; it does not claim that those artifacts were produced.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 2A Knowledge ACL acceptance |
| Acceptance owner | **JackChow** |
| Date | 2026-12-06 (Asia/Shanghai) |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2-knowledge-acl`, base `db56279`; migration head `0085_knowledge_acl`; review fingerprint `df7f2603ec74…` |
| Runtime basis | DTR-17, DTR-18, DTR-20 and DTR-21 closed and verified in [§12.3](#123-finding-dispositions); no open P0/P1 runtime finding; no Phase 2 regression in the full backend suite |
| Scope decision | Evidence-completeness records, enrollment apply-disposition and SSO fixture, mode/readiness matrix, shared audit profile and redacted export, production per-library disposition population, candidate SHA/CI provenance, and partially-remediated evidence/governance findings are excluded and not registered |
| Not included | Phase 2B (FR-3 protected retrieval, FR-4 replay, FR-5 Tool); separate delivery with its own gate |
| Production activation | Not granted by this verdict; separate approval |

The governing acceptance record is [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
Sections 1–12 are preserved as the verification history that led to this
verdict.
