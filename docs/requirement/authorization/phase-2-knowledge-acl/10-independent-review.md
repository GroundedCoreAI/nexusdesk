# Phase 2 — Knowledge ACL: Independent Review

| Item | Value |
|---|---|
| Review target | [Phase 2 requirements suite](01-business-goals.md) — `01`, `02`, `03`, `04`, `05`, `08`, `09` |
| Review type | Independent requirements and architecture-alignment review |
| Review date | 2026-12-05 (Asia/Shanghai) |
| Reviewer | WorkBuddy (independent review); requirements-review sign-off recorded 2026-12-05 in `09` |
| Baseline | [Authorization architecture V2.0](../../../architecture/authorization/authorization-architecture.md), [quick reference](../../../architecture/authorization/authorization-architecture.en.md), [architecture review](../../../architecture/authorization/authorization-architecture-review.md), [delivery plan](../future-planning-backlog.md), [roadmap README](../README.md) |
| Code baseline | `origin/integration` at `c2adbd3` (#208); migration head `0084_authorization_grants`; local HEAD `39a2413` |
| Scope | Requirement quality, traceability, and deviation from the approved architecture / delivery plan. No code was changed and no tests were executed. |

> This document is an independent review of the phase suite. It is not test, development, or acceptance evidence, and does not replace [`09-requirements-review.md`](09-requirements-review.md) (the owner's requirements-review and disposition record) or the future `06`/`07` reports.
>
> **Independent review status (Round 3, 2026-12-05):** Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze. See [§10](#10-round-3-verification-2026-12-05-post-rv2-remediation) for the post-RV2 dispositions and new findings. Sections 1–8 are the preserved Round 1 record and §9 the Round 2 record; both are superseded as the current status by §10.
>
> **Requirements review decision (2026-12-05, recorded after this independent review):** **Requirements review passed — development authorized**, requirements review owner JackChow. The owner's decision in [`09` Requirements review sign-off record](09-requirements-review.md#requirements-review-sign-off-record-2026-12-05) closes the requirements-review / freeze gate and authorizes development to start; the independent "still not ready for implementation freeze" recommendation is resolved for that gate only, and its findings are carried into development rather than waived. Sections 1–10 are preserved unchanged as technical history; this sign-off is not an acceptance verdict, not test or acceptance evidence, and does not authorize production activation.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Eight P1 findings and five P2/P3 findings must be closed first.

The suite correctly identifies the real retrieval risk (candidate excerpts are sent to the reranker before any document ACL exists), stays within the Knowledge-owned document-content boundary, and keeps the Tool grant subordinate to the document decision. However, it is generated from a shared template: functional requirements are prose paragraphs, unit/integration/acceptance cases are placeholders or verbatim copies of AC text, and the technical design contains no schema, identifier grammar, mode matrix, or migration number. Most importantly, it treats the open AUTH-06 Collection decision as settled while its own `09` agenda still lists it as a decision to record, and it hard-codes path-specific inheritance semantics that conflict with the architecture's safe default in §9.4. The backlog's explicit "Knowledge-owned ACL store, keep the generic Tool grant table separate" and the 2A/2B acceptance gate are not carried into the suite.

Severity: **P1** = blocks implementation freeze, makes an acceptance criterion unverifiable, or weakens a security invariant. **P2** = must be closed before acceptance. **P3** = residual risk or documentation defect to record.

## 2. Confirmed alignments

- `01:9` / `03:9` state "Knowledge Center owns Document ACL" — consistent with architecture §9.1, §5.2 ("Knowledge Center owns document metadata and ACL"), ADR-023, and delivery plan §2.1.
- `01:27` / `03:11` "Use KB as request boundary and Document as content decision point" — consistent with delivery plan §2.1's recommended AUTH-06 decision, and with architecture §9.2 option 3 (defer Collection grants and authorize at KB/Document level).
- `02:25` (FR-3) prefilter → bounded over-fetch → PostgreSQL recheck before the reranker/model, and "A failed adapter never falls back to unfiltered search" — consistent with architecture §9.5 steps 1–5 and the "do not expose that backend until a safe adapter exists" rule, and with delivery plan P2-T04/T05. **Code check:** `knowledge/retrieval.py:144-165` builds `{"id": ..., "text": h["excerpt"]}` and invokes the reranker, so the leak the suite targets is real and correctly located.
- `02:31` (FR-4) revocation effective on the authoritative DB before the next read, asynchronous projection update, provenance through tool results/history/summaries, conservative handling of legacy content — consistent with architecture §9.5 steps 6–7, §10.3, and delivery plan P2-T06.
- `02:37` / `02:51` (FR-5, AC-5) "Tool grant cannot override Document deny" and "Require Phase 0/1 identity, policy and grant checks plus Knowledge content authorization" — consistent with architecture §4.2 cumulative layers, §4.4 ("knowledge_search grants no document-level permission"), and the Phase 1 acceptance record, which explicitly excludes `knowledge_search` from the approved allowlist.
- `01:29` / `08:24` exclude Collection, organizational subjects, unreviewed runtime Tools and write delegation — consistent with architecture §2.2, §14 Phase 2, and ADR-022.
- `02:25` "Start with pgvector; gate Milvus until parity and metadata projection are proven" — consistent with the verified current state (`knowledge/vector_backends.py:168-170` filters Milvus on `tenant_id` and `kb_id` only) and architecture §9.5's backend gate.
- Status headers in all seven documents state that implementation and verification have not started; `06`/`07` are correctly absent. The cited `c2adbd3` exists on `origin/integration` and the migration head `0084_authorization_grants` is confirmed in `backend/migrations/versions/`.

## 3. Findings

### P2-RV-01 — FR contracts, UT cases, IT cases and A gates are template placeholders [P1]

**Location:** `02-requirements.md:11-37`, `:47-51`; `04-test-plan.md:15-24`; `05-acceptance-plan.md:15-19`.

**Evidence:** All five FRs are single prose paragraphs with no trigger, named input fields, output/state change, denial reason code, or failure/ledger row. All five user stories use the same "As a X owner, I need to ... (Gn)" pattern. All five UT rows are the identical sentence "Run the `<X>` evaluator with a valid scoped input, then repeat with an unknown or crossed resource/principal and assert fail-closed behavior." All five IT rows and all five A gates are verbatim copies of the AC rows.

**Impact:** This is the exact defect raised as P0-RV-01/P0-RV-02 and P1-RV-01 for Phase 0/1 and recorded as closed in those phases' reviews (Phase 0 `09` §5: "No FR/UT/IT/A row is a verbatim copy of another row's expected value"; Phase 0 `09` §7: "concrete FR contracts and reason codes, executable UT/IT/CM/A cases"). The four new suites regress to the pre-fix template. `06-test-report.md` cannot record function-under-test, input tuples, fixture state, node IDs, or measurable assertions from this plan.

**Required change:** Rewrite each FR with concrete trigger event, named trusted input fields, output and denial reason code, and failure/ledger behavior. Rewrite UT rows with the function under test and exact assertion; IT rows with HTTP/worker steps and PostgreSQL state; A rows with a distinct pass judgement. Keep the trace columns.

**Verification:** No UT/IT/A row is a verbatim copy of an AC expected value; each row has at least one concrete input and one observable assertion.

### P2-RV-02 — AUTH-06 is treated as settled while `09` still records it as an open decision; FR-1 pre-empts the inheritance ADR [P1]

**Location:** `01-business-goals.md:13`, `:27`; `03-technical-design.md:11`, `:35`; `08-implementation-breakdown.md:22`; `02-requirements.md:13` (FR-1), `:47` (AC-1); `09-requirements-review.md:9`, `:13`.

**Evidence:** `01`/`03`/`08` state "Defer Collection and folder inheritance pending AUTH-06" as a settled scope boundary, and FR-1 already defines "Document-wide DENY applies across all links. A KB-path DENY blocks that path. An independently allowed path is evaluated separately; links never create authority." But `09:9` says "AUTH-06: approve deferring Collection/folder grants or revise the inheritance design" and `09:13` lists "Review KB path decisions and document-wide deny" as an unchecked item. The architecture review still records **AUTH-06 as Open**, and architecture §9.2.1 says "Do not create Collection grants ... Record the selected mapping and migration behavior in an ADR before enabling Collection-level enforcement." Architecture §9.4 says "Define inheritance only after Collection semantics are settled" and sets the safe default "explicit DENY at any applicable level wins; child-level ALLOW cannot override an explicit parent DENY; parent authorization establishes the maximum boundary for descendants." Delivery plan §2.1 explicitly leaves unresolved "how path-specific denials interact with independently authorized paths" and requires "Record the approved rule in an ADR before implementation."

**Impact:** A security-critical inheritance rule is asserted in requirements and acceptance criteria without the required owner decision or ADR. "An independently allowed path is evaluated separately" can permit a document to be reachable via KB A while a deny exists on KB B, which conflicts with §9.4's "explicit DENY at any applicable level wins" if KB is treated as a parent level. Two implementations could satisfy the text with different security behavior.

**Required change:** Mark AUTH-06 as an open entry decision in `01`/`03`/`08`, not a settled boundary. Move the path/deny semantics into a named ADR with the Knowledge owner's decision, explicitly reconciling it with §9.4's safe default. Then re-derive FR-1 and AC-1 from the approved ADR.

**Verification:** The ADR exists and is referenced by `01`, `02`, `03`, `04`, `05`, `08` and `09`; AC-1 asserts the approved rule, not an assumed one.

### P2-RV-03 — Knowledge-owned ACL store contract is lost; "separate KB and Document ACL bindings" is ambiguous [P1]

**Location:** `03-technical-design.md:27`, `:31`; `02-requirements.md:19` (FR-2); `08-implementation-breakdown.md:13` (T2).

**Evidence:** `03:31` says "Use separate KB and Document ACL bindings keyed by tenant/business/workspace, resource, subject, and action/effect" but never states that this is a **Knowledge-owned ACL store**, never says it is kept out of `resource_grants`, and never defines the record shape required by architecture §9.3 (document ID, subject type/ID, effect, READ/SEARCH actions, lifecycle status, created/updated actor and timestamps, tenant/business scope, active uniqueness, subject validation). `03:27` is generic PostgreSQL boilerplate identical in all four new phases. Delivery plan P2-T02 is explicit: "Add a Knowledge-owned ACL store and revision contract through Alembic ... Keep the generic Tool grant table separate." Architecture §5.2 says "Do not register every Document individually by default", and §9.1 says "Do not create a second document ACL store in the Authorization module."

**Impact:** An implementer could add document rows to `resource_grants` (which is wrong on two counts: ownership and scale), or create a second ACL source of truth. The current `0084_authorization_grants.py:30-35` also hard-codes `CHECK (resource_type = 'TOOL')`, `CHECK (action = 'INVOKE')` and `CHECK (subject_type IN ('USER','ROLE'))`, so any reuse of that table would require an unplanned schema migration.

**Required change:** State explicitly that the ACL store is owned by Knowledge Center, list the §9.3 minimum fields, define the active-uniqueness and subject-validation rules, define the revision/audit contract, and state that the generic Tool grant table is not used for documents. Name the Alembic revision chain after rechecking head `0084_authorization_grants`.

**Verification:** `03` contains a concrete ACL record definition and a migration plan; a schema test proves duplicate active bindings and unsupported subjects are rejected.

### P2-RV-04 — Legacy enrollment, initial ACL seeding, unprotected-library disposition and principal policy have no requirement, case or artifact [P1]

**Location:** `01-business-goals.md:13`, `:27`; `09-requirements-review.md:9`; `02-requirements.md` (all FRs); `04-test-plan.md:15-26`; `05-acceptance-plan.md:15-25`; `08-implementation-breakdown.md:11` (T0).

**Evidence:** `01:27` says "Existing unprotected libraries need explicit enrollment; unknown principals cannot access a protected library", and `09:9` says "Decide legacy ACL seeding and service/channel principal handling". Delivery plan §2.1 requires choosing "which existing libraries enter protected mode, how initial ACLs are proposed and reviewed, and which service/channel principals can participate", with "An empty policy does not silently grant access" and "Existing unprotected libraries require a separate, explicit disposition." Yet no FR covers enrollment, no AC covers it, no IT/CM case covers it, and `08` T0 does not name an artifact. P2-IT-02 only covers duplicate create, non-admin mutation and revoked-user fetches.

**Impact:** The highest-risk migration step — deciding which libraries become protected and seeding their initial ACLs — is an untested entry decision. A silent default could either expose all existing libraries or lock out all readers. The "service/channel principal" question also intersects architecture §4.3/§7.1, which require the authenticated user principal and prohibit substituting a `runtime:<run_id>` actor.

**Required change:** Add an FR and AC for protected-mode enrollment with explicit per-library disposition, seeded/reviewed initial ACLs, an empty-policy deny, and a defined principal policy that conforms to §4.3/§7.1. Add IT/CM cases with populated legacy fixtures and a named disposition artifact.

**Verification:** Enrollment acceptance cites a named artifact and a case proving an unenrolled/unprotected library cannot silently gain or lose access.

### P2-RV-05 — Entry-point inventory is a task description, not a named artifact (regression of Phase 0 RV-03) [P1]

**Location:** `08-implementation-breakdown.md:11` (T0), `:13` (T2); `04-test-plan.md:28`; `03-technical-design.md:37`.

**Evidence:** T0 says "Recheck integration code and inventory entry points", T2 says "Add ... entry-point inventory". No artifact name, no columns, no owner, no disposition rule, no enumerating contract test. Phase 0 `09` §8 required "exact `module:function` evidence, a named implementation reviewer and a final disposition (08 §2)" and an "enumerating contract check". Delivery plan P2-T01 requires a "path-by-path ownership/allow/disable inventory" covering "exports, original source, draft/admin preview, evaluation, search, Service Application and Runtime", plus runtime history, rolling summaries and message rebuilding.

**Impact:** Architecture §14 Phase 2's exit criterion "unauthorized documents never reach the model" cannot be proven or re-checked when code changes; a new content-bearing route can bypass the ACL.

**Required change:** Add a named inventory artifact with columns (entry point, exact `module:function`, caller authentication, ACL hook, disposition, evidence reference, reviewer) and a contract test that enumerates it and fails on an unguarded reachable path. List the backlog's named paths explicitly.

**Verification:** The inventory is reviewed and the enumerating contract test passes on the target SHA; adding an unguarded path fails the test.

### P2-RV-06 — No `off | shadow | enforce` mode matrix, no shadow parity, no cutover criteria [P1]

**Location:** `02-requirements.md:41` (cross-cutting); `03-technical-design.md:27`; `04-test-plan.md:25` (CM-01); `05-acceptance-plan.md:24` (C2).

**Evidence:** `02:41` says "Rollout controls are server-owned. Review exact knobs and defaults before implementation; new protected paths stay closed until explicitly enabled" — a placeholder, not a contract. Architecture §6.3 requires `off`, `shadow`, `enforce`, with shadow comparing decisions against the existing path and recording differences; §14 Phase 1 exit criteria and the Phase 1 review verdict require converting shadow and rollback criteria into testable acceptance cases. CM-01 only checks flag rollback and migration upgrade/downgrade; there is no shadow-decision comparison case, no mismatch taxonomy, and no cutover gate for document ACL decisions.

**Impact:** Two implementations can satisfy "new protected paths stay closed" with different security behavior; there is no evidence path for a safe cutover to enforcement.

**Required change:** Add a decision table covering `off`/`shadow`/`enforce` against L0–L3 and failure cases (missing principal, missing scope, ACL lookup failure, ledger failure). Add a shadow-parity case and an explicit cutover gate; state one authoritative rejection point for premature enforcement.

**Verification:** AC/IT/CM reference the matrix rows and assert one outcome per row; a shadow mismatch case is recorded with its disposition.

### P2-RV-07 — Architecture exit criterion "projection lag is bounded and observable" is only half-covered [P1]

**Location:** `02-requirements.md:25` (FR-3), `:31` (FR-4), `:49` (AC-3), `:50` (AC-4); `04-test-plan.md:20`, `:22`; `05-acceptance-plan.md:27`.

**Evidence:** Architecture §14 Phase 2 exit criteria: "unauthorized documents never reach the model; revocation takes effect in PostgreSQL immediately; **vector projection lag is bounded and observable**." Architecture §9.5 also requires "Define a compact scope key/filter contract per vector backend and **test query plans and recall**" and "If a backend cannot enforce the required pre-filter, do not expose that backend". AC-4 requires only "stale projection is observable" — no bound. `05:27` excludes "Performance, capacity, real traffic and CI provenance" from acceptance gates, which is consistent with repository lifecycle rules but leaves the "bounded" half of the architecture exit criterion with no FR, NFR, or case. There is no Milvus backend-parity case, no query-plan case, and no explicit bounded over-fetch constant. Delivery plan P2-T05 requires "Backend parity, stale ACL projection, restart/outage, lag visibility and refresh without re-embedding".

**Impact:** A phase could be accepted with unbounded projection lag, meaning revoked content could keep being served from a stale vector index while PostgreSQL is already correct.

**Required change:** Define an explicit, owner-approved lag bound (or a fail-closed rule: expose protected retrieval on a backend only while its projection is within the bound), add a case that asserts the bound and refresh-without-re-embedding, and add a Milvus parity/plan case. Keep performance evidence outside acceptance gates but record the bound as a correctness invariant.

**Verification:** FR-3/FR-4 and AC-3/AC-4 assert a bound; CM/IT cases cover stale projection, adapter failure and backend parity.

### P2-RV-08 — Decision-record and audit assertions are incomplete [P1]

**Location:** `02-requirements.md:41` (cross-cutting); `04-test-plan.md:26` (CM-02); `05-acceptance-plan.md:25` (C3).

**Evidence:** CM-02 checks only "Scope, reason, correlation and timestamp must be present; secrets and protected payloads are absent." Architecture §12.1 requires a decision record to include principal, tenant/business/workspace, assistant, conversation/run, resource, action, ALLOW/DENY, reason code, **matched grant IDs**, policy/config version, latency and cache-hit status. Phase 0 RV-06 required exactly these fields to be asserted. **Code check:** `0083_authorization_bindings.py:16-25` creates `authorization_decision_records` with only `id`, `correlation_id`, `tenant_id`, `decision` (JSONB), `created_at`; `authorization/ledger.py:35-50` writes `matched_grant_ids: []` as a hard-coded empty list and omits latency, cache-hit, assistant and conversation/run. No new phase document acknowledges this gap.

**Impact:** A decision record missing matched grant IDs or policy version would not be detected by C3; the audit trail cannot explain a document deny.

**Required change:** Define the required decision-record fields for document decisions in FR-3/FR-4, name the storage (existing decision ledger vs. Knowledge Center audit path, per §12.1), and assert every required field in CM-02 including the current `matched_grant_ids: []` gap.

**Verification:** A sampled decision row contains every §12.1 field without secrets or protected content.

### P2-RV-09 — Default-deny invariant is not stated in the FRs [P2]

**Location:** `02-requirements.md:13` (FR-1), `:41` (cross-cutting).

**Evidence:** Architecture §4.3 step 6: "Require at least one applicable ALLOW. No match means DENY." Delivery plan §2.1: "An empty policy does not silently grant access." FR-1 says only "Reject unsupported subjects and missing scope"; the cross-cutting section says "failure-closed behavior are mandatory" generically. No FR states "no applicable ALLOW means DENY" for a protected KB/Document.

**Required change:** Add an explicit default-deny clause and an AC/IT case for an empty ACL on a protected library.

**Verification:** A protected document with no matching binding is denied with a named reason code.

### P2-RV-10 — `08` reality register duplicates `01` verbatim; no code evidence or adjudication [P2]

**Location:** `08-implementation-breakdown.md:20-24` (R1–R3) vs `01-business-goals.md:9`, `:27`, `:29`.

**Evidence:** R1, R2 and R3 are exact copies of `01`'s Current problem, Scope boundary and Exclusions. The requirement-lifecycle skill defines `08`'s R-n section as a "document-vs-reality inconsistency list and adjudication" (quoted from the skill's Chinese source, translated here). Phase 0 RV-03 closure required exact `module:function` evidence, a named reviewer and a final disposition. None exists here.

**Required change:** Convert R1–R3 into actual reality-register rows: verified code path, observed behavior, discrepancy with the draft, adjudication and reviewer.

**Verification:** Each R row cites an exact `module:function` and a named disposition.

### P2-RV-11 — Traceability is structural but not content-bearing; T0 gate is circular [P2]

**Location:** `04-test-plan.md:25-26` (CM rows); `05-acceptance-plan.md:23-25`; `08-implementation-breakdown.md:11` (T0).

**Evidence:** CM-01 traces to "03 rollback" and CM-02 to "02 cross-cutting" only — no FR/AC link. UT rows trace only to FR. T0's gate is "Requirements review", but `09` has no verdict ("Pending owner review"), so T0 cannot close. The requirement-lifecycle skill requires every ID to be traceable and each test case to carry both an expected-outcome and a trace column; `04` merges input and expected outcome into one column.

**Required change:** Link CM cases to FR/AC, add explicit expected-outcome columns, and replace the circular T0 gate with a named review verdict artifact.

**Verification:** Every case row has FR/AC trace and a separate expected outcome; T0 cites the review record.

### P2-RV-12 — Baseline and documentation-consistency defects [P2]

**Location:** `../README.md:4`, `:22-26`, `:30`; `../future-planning-backlog.md:4-5`; `01-business-goals.md:5`; `09-requirements-review.md:1`, `:3`.

**Evidence:** The README still cites "checkout `e2683e7`" and "Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow" while it was edited on 2026-12-05 to add four pending-review phases; the new suites and the delivery plan cite `origin/integration` at `c2adbd3` with head `0084_authorization_grants`. The README roadmap column "Dependency / directory" lost the dependency text for phases 2–4 (old rows recorded "Knowledge ownership and Collection decision", etc.) and now contains only links to `02-requirements.md`. The README "Review guidance" section still describes only Phase 0/1 review order, although the roadmap now marks phases 2/2b/3/4 as pending review. `09` is titled "Phase 2 Knowledge Acl — Requirements review agenda" (mis-capitalized slug, no numbered convention) and its status is "Pending owner review. No verdict or approval has been recorded", while the README says "Phase-specific findings and closure criteria are tracked in each phase's `09-requirements-review.md`".

**Required change:** Refresh README metadata and basis, restore dependency information, add review guidance for phases 2–4, and align `09` title/status with the Phase 0/1 convention once the owner review is recorded.

**Verification:** README roadmap, review guidance and all four `09` files agree on status, basis and dependency.

### P2-RV-13 — `03` sign-off and code seams are generic [P3]

**Location:** `03-technical-design.md:15`, `:19-23`, `:35`.

**Evidence:** "Required design sign-off" is a verbatim copy of `01`'s entry conditions; it omits the phase-specific decisions the delivery plan requires (AUTH-06 ADR, first supported vector backend, legacy rollout, principal policy). Seams are short paths: `customer_service/platform_routes.py` actually resolves to `applications/customer_service/platform_routes.py`, while `business_capabilities/customer_service/service_apps/` also exists; no exact `module:function` is given. `proposed knowledge/acl.py` is correctly marked proposed but has no creation decision.

**Required change:** List the four sign-off decisions explicitly and give exact resolved paths for each seam.

**Verification:** A reviewer can locate every seam without guessing the package prefix.

## 4. Deviation analysis

| ID | Baseline requirement | Suite statement | Assessment |
|---|---|---|---|
| D-01 | Architecture §9.2.1 / architecture review AUTH-06: Collection mapping is an **explicit open decision**; record in an ADR before enforcement | `01:27` / `03:11` / `08:22` state deferral as settled; FR-1 defines path inheritance | **Deviation** — open decision closed without owner approval or ADR |
| D-02 | Architecture §9.4: explicit DENY at any applicable level wins; child ALLOW cannot override parent DENY | `02:13` "An independently allowed path is evaluated separately"; AC-1 allows path A while path B is denied | **Deviation risk** — path-specific semantics may override an applicable deny |
| D-03 | Architecture §9.1 / §5.2 / ADR-023 / delivery plan P2-T02: Knowledge-owned ACL store, separate from `resource_grants` | `03:31` ambiguous "separate KB and Document ACL bindings" | **Deviation** — ownership and separation not stated |
| D-04 | Architecture §9.3: minimum ACL record fields, active uniqueness, subject validation | Absent from `03` | **Gap** |
| D-05 | Architecture §4.3 / ADR-022: reject ORGANIZATION/DEPARTMENT at the API boundary | FR-1 "Reject unsupported subjects" only | **Partial deviation** — no explicit subject list or API rejection case |
| D-06 | Architecture §6.3: `off`/`shadow`/`enforce` with shadow comparison | Generic "review exact knobs and defaults" | **Deviation** |
| D-07 | Architecture §12.1 / §15, Phase 0 RV-06: full decision-record field set | CM-02 checks four fields | **Deviation** |
| D-08 | Architecture §14 Phase 2: projection lag **bounded and observable** | AC-4 observable only; `05:27` excludes performance | **Partial deviation** — "bounded" half missing |
| D-09 | Architecture §9.5: compact per-backend filter contract, test query plans and recall, disable unsafe backend | FR-3 gates Milvus, but no plan/recall/parity case | **Partial deviation** |
| D-10 | Delivery plan §1/§2.2: internal packages **2A** and **2B**, with "2A accepted" as the gate for 2B | Suite is a single phase with 5 FRs and no 2A/2B split or intermediate acceptance gate | **Deviation** — sequencing gate lost |
| D-11 | Delivery plan §2.1: service/channel principal decision vs architecture §4.3/§7.1 authenticated user principal | Deferred to entry condition with no FR | **Open conflict** — must be resolved before freeze |
| D-12 | Requirement-lifecycle skill: `03` must land on concrete file paths **and migration number** | `03:27` "Recheck the Alembic head and allocate a new revision only for confirmed schema changes"; head `0084` not named | **Deviation** |

## 5. Systemic findings shared by all four new phases

These are recorded once here and referenced by the other three reviews. They are not re-argued in full there.

| ID | Severity | Summary |
|---|---|---|
| CP-RV-01 | P1 | Each `09-requirements-review.md` is an unchecked **agenda** ("Pending owner review. No verdict or approval has been recorded"), not a review with verdict, findings, closure criteria and sign-off as in Phase 0/1. README claims phase-specific findings are tracked in `09`; none are. |
| CP-RV-02 | P1 | FRs are prose paragraphs without trigger/input/output/failure rows or denial reason codes; user stories share one template sentence (regression of Phase 0 RV-01 / Phase 1 RV-01). |
| CP-RV-03 | P1 | UT rows are identical placeholders within and across all four phases; IT rows and A gates are verbatim copies of AC rows (regression of Phase 0 RV-02 / Phase 1 RV-01). |
| CP-RV-04 | P1 | `03` technical designs share identical boilerplate with no concrete file paths, migration number, schema, identifier grammar or mode matrix; requirement-lifecycle skill requires concrete paths and migration numbers. |
| CP-RV-05 | P1 | No `off`/`shadow`/`enforce` matrix, shadow parity comparison or cutover criteria (architecture §6.3). |
| CP-RV-06 | P1 | CM-02 asserts only four audit fields; architecture §12.1 requires matched grant IDs, policy version, latency, cache-hit, assistant, conversation/run. Verified: `ledger.py` hard-codes `matched_grant_ids: []`. |
| CP-RV-07 | P2 | `08` R1–R3 duplicate `01` verbatim; no doc-vs-reality adjudication, `module:function` evidence or named reviewer (Phase 0 RV-03 closure). |
| CP-RV-08 | P2 | Baseline/metadata inconsistency: suites and backlog cite `c2adbd3`/`0084_authorization_grants`; README cites `e2683e7` with stale 2026-12-04 revision/review dates; roadmap "Dependency / directory" column lost dependency text; README review guidance covers only Phase 0/1. |
| CP-RV-09 | P2 | `03` "Required design sign-off" is a verbatim copy of `01` entry conditions; no phase-specific sign-off items. |
| CP-RV-10 | P3 | Grammar defects: "As a identity owner", "As a application owner", "As a audit operator", "As a incident administrator"; `09` titles use auto-generated slugs ("Knowledge Acl", "Phase 2B Organization Department") rather than the numbered convention. |

## 6. Remediation order

1. **D-01/D-02 and P2-RV-02**: obtain the AUTH-06 decision and write the ADR before FR-1/AC-1 are finalized; reconcile with §9.4.
2. **P2-RV-03**: define the Knowledge-owned ACL store contract and its separation from `resource_grants`.
3. **CP-RV-02/03 and P2-RV-01**: rewrite FR contracts, then derive UT/IT/A cases from them.
4. **P2-RV-04 / P2-RV-05**: produce the legacy-enrollment decision and the named entry-point inventory artifact with its contract test.
5. **P2-RV-06 / CP-RV-05**: add the mode matrix, shadow parity and cutover gate.
6. **P2-RV-07 / P2-RV-08**: add the projection-lag bound, backend parity/plan cases and the full decision-record assertion.
7. **P2-RV-09 to P2-RV-13 / CP-RV-07 to CP-RV-10**: default-deny clause, reality register, traceability, README/09 consistency, sign-off and seam precision.
8. Record the owner verdict in `09` (the agenda itself says "Update this record after review").

## 7. Re-review checklist

- [ ] AUTH-06 ADR exists and is referenced by `01`–`05`, `08`, `09`; path/deny semantics match §9.4.
- [ ] ACL store ownership, record fields, active uniqueness, subject validation and migration number are in `03`.
- [ ] No FR/UT/IT/A row is a verbatim copy of another row's expected value; each has a concrete input and assertion.
- [ ] Legacy enrollment, principal policy and unprotected-library disposition have FR/AC/IT/CM coverage and a named artifact.
- [ ] Named entry-point inventory with exact `module:function`, reviewer, disposition and enumerating contract test.
- [ ] Mode matrix, shadow parity case and cutover gate exist; rollback retains ACL and audit data.
- [ ] Projection-lag bound, Milvus parity, query-plan/recall and refresh-without-re-embedding cases exist.
- [ ] CM-02 asserts all §12.1 decision-record fields; the `matched_grant_ids: []` gap is dispositioned.
- [ ] Default deny is explicit; CM cases trace to FR/AC; T0 gate cites a recorded verdict.
- [ ] README basis/date/roadmap dependencies/review guidance and `09` title/status are aligned.

## 8. Status note

Round 1 (sections 1–8) did not change the phase suite. After remediation, [`09-requirements-review.md`](09-requirements-review.md) now records an independent "not ready for implementation freeze" verdict, a finding-by-finding disposition table and an owner signature block that is still pending. Test and acceptance results belong in `06` and `07` after execution. Stage acceptance does not authorize production activation. Section 9 records the Round 2 verification of the revised suite.

## 9. Round 2 verification (2026-12-05, post-remediation)

> **Scope.** Re-review of the revised `01`–`05`, `08`, `09`, the three new supporting artifacts ([AUTH-06 ADR draft](adr-auth-06-collection-boundary.md), [per-library enrollment disposition](library-enrollment-disposition.md), [content entry-point inventory](content-entrypoint-inventory.md)), the [shared decision contract](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 are the unchanged Round 1 record; this section records dispositions only. No code was changed and no tests were executed. Verified baseline is still `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`.

### 9.1 Round 2 verdict

**Materially improved; still not ready for implementation freeze.** Six of thirteen Round 1 findings are closed and seven are partially closed; none is open or regressed. All twelve deviation entries (D-01…D-12) are dispositioned, including the previously blocking AUTH-06 premature closure (D-01/D-02), the missing Knowledge-owned ACL store (D-03/D-04), the lost 2A/2B gate (D-10) and the service/channel principal conflict (D-11). The suite now has structured FR contracts, executable UT/IT/CM cases, distinct A gates, a concrete `0085_knowledge_acl` schema, an evidence-based reality register and named freeze artifacts.

Freeze remains blocked for three reasons, all now declared by the suite itself: (1) the AUTH-06 ADR and per-library dispositions are draft templates with pending owner signatures; (2) the `09` owner verdict, implementation SHA and named reviewer are still "Pending"; (3) five new cross-phase findings (RV2-01…RV2-05) were introduced by the remediation. The suite is honest about this: at the time of re-review every `09` row was marked "Draft updated; owner verification pending", and no approval-requiring finding is marked closed. The `09` rows have since been updated to carry the Round 2 verification statuses recorded in §9.2; the owner signature block remains unsigned.

### 9.2 Finding disposition

Status legend: **Closed** — the Round 1 verification criterion is met; **Partially closed** — substantive remediation with a named residual; **Open** — no material change; **Regressed** — the defect reappeared or a new contradiction was introduced.

| Finding | Round 2 status | Verification evidence |
|---|---|---|
| P2-RV-01 | Partially closed | `02:10-68` FRs now carry Trigger / Trusted inputs / Output and state / Denial and audit / Trace; `04:16-30` UT/IT/CM rows have concrete fixtures and assertions; `05:16-21` A gates are distinct pass criteria. Residual: all six AC rows (`02:87-92`) and US rows (`02:72-77`) verbatim-copy the FR "Output and state" cell — RV2-03. |
| P2-RV-02 | Closed (owner decision correctly still open) | AUTH-06 is open in `01:29`, `02:16`, `03:12/34`, `08:12`, `09:10`; the [ADR draft](adr-auth-06-collection-boundary.md) recommends deferral, states the §9.4 safe invariant and leaves multi-link deny precedence undecided; FR-1/AC-1 now defer to "the reviewed ADR"; `04:17` says "Cross-link precedence stays ADR-dependent"; `05:16` gates the cross-link rule on owner approval. AC-1 is not executable until the ADR verdict, and the suite says so. |
| P2-RV-03 | Closed | `03:28` — "Knowledge owns `knowledge_acl_bindings`", the §9.3 field set, partial ACTIVE uniqueness, subject validation, "Keep Document and KB decisions out of the generic `resource_grants`", migration `0085_knowledge_acl`. |
| P2-RV-04 | Closed (artifact remains a template) | FR-6/AC-6/G6; [library disposition](library-enrollment-disposition.md) defines columns, empty-ACL deny, the service/channel/runtime pseudoprincipal policy and two synthetic fixture rows; `04:26-27` UT-06/IT-06; `08:18` T6. Production enrollment still requires populating and approving the artifact, as the artifact itself states. |
| P2-RV-05 | Partially closed | [content inventory](content-entrypoint-inventory.md) has named columns, exact `module:function` symbols (verified against the code), dispositions, evidence refs and the enumerating `test_knowledge_content_entrypoint_inventory`; `04:30` CM-03 fails on a synthetic unguarded endpoint. Residual: one row (`:17`) says "Discover exact entry symbols … Pending inventory" and all Reviewer cells are "Pending" — RV2-05. |
| P2-RV-06 | Partially closed | The [shared decision contract](../shared-decision-contract.md) defines `off`/`shadow`/`enforce`, readiness, a five-value parity taxonomy and cutover blocking; `03:38` applies it; `04:28` CM-01 tests each mode. Residual: the contract is a "Proposed / Draft" with no owner approval (RV2-04) and `02:81` still contains the old "Review exact knobs and defaults" placeholder (RV2-05). |
| P2-RV-07 | Closed | `03:30` — "fail closed when backend checkpoint is behind the required ACL revision (zero tolerated revision lag for serving)", bounded retries, queue-lag observability, an owner-approved candidate cap before freeze, fixtures test a cap of 20; pgvector filter-before-ranking, Milvus authorized-recall comparison or disablement; PostgreSQL recheck mandatory; refresh without re-embedding. `04:20-23` UT-03/IT-03/IT-04. |
| P2-RV-08 | Closed | The shared contract lists every §12.1 field plus mode, correlation and revisions, forbids empty-ID padding and declares existing ledger rows "legacy schema; backfill only known values"; `04:29` CM-02 validates every field with actual matched IDs. |
| P2-RV-09 | Closed | FR-1 "No applicable ALLOW denies", FR-6 "Protected empty ACL denies", ADR safe invariant, `04:16` UT-01 empty protected ACL → `ACL_DENY`. |
| P2-RV-10 | Partially closed | `08:22-26` R1–R3 now have verified `module:function` seams, observed behavior, adjudication and a reviewer column; all cited symbols were checked against the code. Residual: the reviewer is "WorkBuddy baseline; owner disposition pending", not a named owner as Phase 0 RV-03 required (RV2-05). |
| P2-RV-11 | Partially closed | Every `04` case row has FR/AC trace; CM rows also trace to `03 modes`/`03 audit`; `05` A gates cite IT cases; `08:12` T0 gate is now "[09 signed freeze verdict](09-requirements-review.md), pending". Residual: the verdict is unsigned, so T0 cannot close. |
| P2-RV-12 | Partially closed | README basis/dates refreshed (`c2adbd3`, `0084_authorization_grants`, Revised 2026-12-05), roadmap dependency column restored, phase 2–4 review guidance added in a new section; `09` title follows the numbered convention. Residual: README "Review guidance" still covers only Phase 0/1, README roadmap says "pending review" while `09` records a verdict, and the four `09` signature rows are "Pending". |
| P2-RV-13 | Partially closed | `03:32-34` lists phase-specific decisions (AUTH-06, deny precedence, enrollment/principal, backend/budget/freshness, 2A/2B) instead of copying `01`; proposed modules are marked. Residual: `03:20-24` seams are still short package paths, not exact resolved paths — the exact paths live only in the content inventory. |

### 9.3 Deviation status

| D-ID | Round 1 assessment | Round 2 status |
|---|---|---|
| D-01 | Deviation — open decision closed without approval | Closed — AUTH-06 explicitly open; ADR draft requires owner signature before enforcement |
| D-02 | Deviation risk — path-specific semantics may override an applicable deny | Closed — ADR states "applicable DENY wins", "lack of an applicable ALLOW denies" and defers multi-link precedence; FR-1/AC-1 defer to the ADR |
| D-03 | Deviation — ACL store ownership/separation not stated | Closed — `03:28` Knowledge-owned `knowledge_acl_bindings`, explicitly out of `resource_grants` |
| D-04 | Gap — §9.3 minimum fields | Closed — `03:28` fields, ACTIVE partial uniqueness, subject validation, lifecycle/actor/timestamps |
| D-05 | Partial deviation — no subject list or API rejection case | Closed — `ACL_SUBJECT_INVALID`, `04:18` UT-02 rejects `ORGANIZATION` while only USER/ROLE are supported |
| D-06 | Deviation — no mode matrix | Closed — shared decision contract + `04:28` CM-01 (RV2-04 caveat) |
| D-07 | Deviation — decision-record field set | Closed — shared contract full field set + `04:29` CM-02 + legacy disposition |
| D-08 | Partial deviation — "bounded" half missing | Closed — `03:30` zero tolerated revision lag, observable queue lag, `04:21/23` IT-03/IT-04 |
| D-09 | Partial deviation — no plan/recall/parity case | Closed — `03:30` pgvector filter-before-ranking, Milvus recall comparison or disabled; `04:21` IT-03 captures plans |
| D-10 | Deviation — 2A/2B sequencing gate lost | Closed — `03:34` "2A … requires separate acceptance before 2B"; `08:15` T3 gate "Accepted 2A (T1, T2, T6)" |
| D-11 | Open conflict — service/channel principal | Closed — FR-6 "Only trusted bound USER principals qualify by default proposal"; disposition artifact denies service/channel/unbound/runtime-only pseudoprincipals without a separate approved server identity contract |
| D-12 | Deviation — no migration number | Closed — `03:28` names `0085_knowledge_acl` (but see RV2-01) |

### 9.4 New cross-phase findings (RV2)

These are recorded once here and referenced by the Phase 2b, 3 and 4 reviews.

| ID | Severity | Finding and evidence | Required change |
|---|---|---|---|
| RV2-01 | P2 | Four phases independently claim Alembic revision `0085` from the same head `0084_authorization_grants`: `0085_knowledge_acl` (`03:28` here), `0085_organization_memberships` (2b `03:26`), `0085_authorization_resource_types` (3 `03:29`), `0085_decision_scope_index` (4 `03:27`). Each adds an "if first to land" hedge, but no coordinated chain or owner allocation exists; backlog §6 says only "recheck … before allocating revisions". | Replace the guessed numbers with one shared, owner-maintained migration allocation register; each `03` cites the register. |
| RV2-02 | P2 | The "Modes, audit and invalidation" paragraph is byte-identical in all four `03`s (verified), including "read-only simulation" and "**neither dispatches a Tool**". Phase 2 `enforce` explicitly includes the knowledge query Tool (FR-5/AC-5/G5) and Phase 3 FR-1 dispatches an underlying Tool for the Skill query adapter, so the sentence contradicts both. | Keep the general matrix in the shared contract; give each `03` a per-lane `off`/`shadow`/`enforce` → FR mapping and remove the Phase-4-specific clause from Phases 2/2b/3. |
| RV2-03 | P2 | All 17 AC rows (6+3+4+4) and their US rows across the four `02` files are verbatim copies of the corresponding FR "Output and state" cell (automated string comparison). AC-1 "Return a path-scoped decision from the reviewed ADR" is a restatement, not an observable pass criterion. The `05` A gates are distinct, so acceptance execution is unaffected, but the requirements-level trace is still a mirror. | Make each AC one observable assertion with a named fixture and expected value; make US a user-visible outcome in user terms. |
| RV2-04 | P2 | [shared-decision-contract.md](../shared-decision-contract.md) is header-labelled "Proposed / Draft, 2026-12-05" with no owner, approval date or status field and sits outside the numbered lifecycle, yet four `03`s depend on it for modes, audit and cache rules and backlog §6 says it "govern[s] freeze"; the four `09` files do not reference it. | Promote it to an owner-approved shared baseline (or cite architecture §§6.3/12.1/12.2 directly), add owner/date/status, and reference it from `02`/`04`/`05`/`09` of each phase. |
| RV2-05 | P3 | Residual template artifacts: the `02` cross-cutting paragraph is byte-identical in all four phases and still says "Review exact knobs and defaults before implementation"; each `03` "Current code and proposed boundary" duplicates `01`'s Current problem and Scope boundary verbatim; `content-entrypoint-inventory.md:17` has an unresolved seam and all Reviewer cells "Pending"; `library-enrollment-disposition.md` contains only synthetic fixture rows; all four `08` reality registers name "WorkBuddy baseline; owner disposition pending" as reviewer. | Replace the placeholder with the shared-contract reference, differentiate `03` openings, complete the inventory row and reviewers, and name a human owner for each R-row disposition. |

### 9.5 Re-review checklist (Round 2)

- [x] AUTH-06 ADR draft exists and is referenced by `01`–`05`/`08`/`09`; deferral is open and the §9.4 safe invariant is stated.
- [x] ACL store ownership, record fields, active uniqueness, subject validation and migration number are in `03`.
- [x] No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and assertion.
- [x] Legacy enrollment, principal policy and unprotected-library disposition have FR/AC/IT/CM coverage and a named artifact.
- [ ] The named entry-point inventory is complete (one unresolved seam; reviewers pending).
- [x] Mode matrix, shadow parity and cutover gate exist (shared decision contract + CM-01).
- [x] Projection-lag bound, Milvus parity, query-plan/recall and refresh-without-re-embedding cases exist.
- [x] CM-02 asserts the full §12.1 field set; the `matched_grant_ids: []` gap is dispositioned as legacy.
- [x] Default deny is explicit; CM cases trace to FR/AC.
- [ ] T0 cites a recorded, signed verdict; README "Review guidance" covers phases 2–4 and status wording agrees with `09`.
- [ ] Owner verdict, integration SHA and named reviewer are recorded in `09`.
- [ ] RV2-01…RV2-05 are closed.

### 9.6 Remaining owner decisions before freeze

1. AUTH-06: approve or replace the Collection/deferral and multi-link deny-precedence proposal, then re-derive FR-1/AC-1 and the `04:17` fixture.
2. Populate and approve the per-library disposition artifact, including the supported principal classes.
3. Approve the production candidate cap and projection-freshness bound (fixture value 20/60s are not production values).
4. Record the owner verdict, reviewer, date and implementation SHA in `09`; sign the three named freeze artifacts.
5. Approve the shared decision contract and close RV2-01…RV2-05.

## 10. Round 3 verification (2026-12-05, post-RV2 remediation)

> **Scope.** Re-review of the second remediation: the revised `01`–`05`, `08`, `09`, the new [migration allocation register](../migration-allocation-register.md), the revised [shared decision profile](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 (Round 1) and §9 (Round 2) are preserved unchanged. No code was changed and no tests were executed. Verified baseline remains `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Architecture §4.4 action table and every cited `module:function` symbol were checked against the codebase.

### 10.1 Round 3 verdict

**Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.** Six of the eight Round 2 / phase-specific findings are closed and two are partially closed; none regressed. The suite now has lane-specific mode tables, per-lane migration work keys, observable AC fixtures and named (though still proposed) reviewers. Four new cross-phase findings RV3-01…RV3-04 are recorded below. Freeze remains blocked by the unsigned `09` verdict, the draft AUTH-06 ADR and unpopulated enrollment/inventory artifacts, and the unapproved shared decision profile.

### 10.2 Round 2 finding disposition

Status legend: **Closed** — the Round 2 verification criterion is now met; **Partially closed** — substantive remediation with a named residual; **Open** / **Regressed** — no material change or a reintroduced defect.

| Finding | Round 3 status | Verification evidence |
|---|---|---|
| RV2-01 | Closed | All four `03`s now cite work keys `M-KNOWLEDGE-ACL`, `M-ORG-IDENTITY`, `M-RESOURCE-TYPES` and `M-DECISION-INDEX` from the new [migration allocation register](../migration-allocation-register.md), each with a "Migration allocation" section stating "Proposed identifiers are work keys and cannot be used as Alembic revision IDs". `0085` occurs zero times in any `03`. The register is explicitly "Unallocated; maintainer approval pending" and defines the allocate-before-file procedure (refresh integration, verify `alembic heads`, record unique revision/parent/branch/date). |
| RV2-02 | Closed | "Modes, audit and invalidation" is now a per-lane `off`/`shadow`/`enforce` table in each `03`; the four paragraphs are byte-different (1019 / 837 / 962 / 898 chars). Phase 2 has KB/Document, retrieval/replay and Knowledge Tool lanes; Phase 2b directory and Knowledge-subject lanes; Phase 3 Skill, Metric/App-Tab and Profile lanes; Phase 4 explorer, bulk and emergency lanes. The Phase-4-specific "neither dispatches a Tool" clause is gone. |
| RV2-03 | Closed | 0 of 17 AC rows now match the corresponding FR "Output and state" cell; ACs are named fixtures with expected values (ACL-EMPTY, ACL-RANK, ACL-REVOKE, SKILL-VERSION, METRIC-DIFF, TAB-RELEASE, PROFILE-TOOL and equivalents). US rows are user-visible outcomes. All 17 `05` A gates are also distinct from AC text (verbatim-copy count 0). |
| RV2-04 | Partially closed | The [shared decision profile](../shared-decision-contract.md) remains "Draft application profile; owner approval pending" with "Proposed document owner: JackChow, to confirm. Approval date: pending", but now declares "Architecture is authoritative"; backlog §6 says "Use the draft shared profile for traceability" instead of letting a draft govern freeze; all four `02`/`04`/`05`/`09` reference it as "draft evidence guidance under the architecture baseline". Owner and approval date remain open — see RV3-02. |
| RV2-05 | Partially closed | The `02` cross-cutting placeholder ("Review exact knobs and defaults") is replaced by a shared-contract reference, though the resulting paragraph is still byte-identical in all four phases (RV3-04). [Content entry-point inventory](../phase-2-knowledge-acl/content-entrypoint-inventory.md) names "JackChow (proposed reviewer)" on all nine rows; all four `08` reality registers name "JackChow (proposed document disposition owner; signature pending)"; the [library disposition](../phase-2-knowledge-acl/library-enrollment-disposition.md) names a proposed production inventory owner. Residual: `content-entrypoint-inventory.md:17` still says "downstream caller binding must be proved", and every reviewer is "proposed / signature pending" rather than an approved owner. |
| (phase-specific) | — | This phase had no phase-specific Round 2 finding; all five RV2 items above are dispositioned here. |

### 10.3 New findings in Round 3 (RV3)

These are recorded once here and referenced by the Phase 2b, 3 and 4 reviews. RV3-01 and RV3-02 are P2; RV3-03 and RV3-04 are P3.

| ID | Severity | Finding and evidence | Required change |
|---|---|---|---|
| RV3-01 | P2 | The `09` Round 2 records were retrospectively rewritten and now conflict with the preserved §9 history. Phase 3 `09:22` (P3-RV-04) now says "Round 2 draft now matches architecture §4.4", while the same file's "Round 2 verification results" still records "P3-RV2-01 [P1] — 03:27 defines INVOKE/READ while architecture §4.4 mandates USE/QUERY/ACCESS" and "D-05 not closed", and §9.2 of [the independent review](10-independent-review.md) records the contradiction. Phase 2b `09:26` changes the P2B-RV-08 evidence from `0085_organization_memberships` to `M-ORG-IDENTITY`, and Phase 4 `09:21` changes P4-RV-03 from `0085_decision_scope_index` to `M-DECISION-INDEX`, while §9.2 of each independent review still uses the `0085` names. The added "Round 2 remediation follow-up" states "This update does not amend the independent review", but the status rows were amended. | Keep Round 2 status rows as the historical record (or mark them "amended 2026-12-05, Round 3" with a link to §10); put all remediation outcomes only in the follow-up / Round 3 section. Correct the Phase 3 P3-RV-04 wording so it does not assert that the Round 2 draft matched §4.4. |
| RV3-02 | P2 | Status wording in shared documents no longer matches the reviewed artifacts. `future-planning-backlog.md` §6 says "each phase's **signed 09 verdict** govern[s] freeze", but all four `09` Owner/Verdict/Date/SHA rows and all four `08` T0 gates are still "Pending". [README](../README.md) still states that the Round 2 verdict is the *current* verdict, its "Review guidance" still covers Phase 0/1 only, and its roadmap says "pending review" four times while the `09`s already record a verdict. These are the unclosed residuals of P2-RV-12 / P3-RV-09 / P4-RV-11. | Change backlog to "owner-signed 09 verdict (pending)"; point README to §10 as the current verdict, extend "Review guidance" to phases 2–4 and align the roadmap status wording with the recorded verdicts. |
| RV3-03 | P3 | Two non-resolved seams survive. Phase 3 `03:19-20` still lists `platform_services/observability (inventory)` and `frontend navigation and API clients` as integration seams (repeated in its `08` T2/T3), the residual of P3-RV-10. Phase 2b `03:20` labels `knowledge/acl.py` as "(Phase 2 dependency)" while Phase 2 `03:18` labels the same module "proposed knowledge/acl.py" — the two phases disagree on whether it exists. | Label the Phase 3 seams explicitly as inventory-only / non-enforcement consumers or give resolved module paths; align the `knowledge/acl.py` wording to "proposed, Phase 2 future dependency" in both phases. |
| RV3-04 | P3 | The first five rows of "Round 2 remediation follow-up" are byte-identical in all four `09`s (only the final phase-specific row differs), and the `02` cross-cutting paragraph is byte-identical in all four phases. These are shared references rather than duplicated requirements, so the risk is low, but the pattern is the same template boilerplate as CP-RV-01. | Keep one canonical shared statement and add at least one phase-specific evidence line to each `09` follow-up table. |

### 10.4 Re-review checklist (Round 3)

- [x] No `03` claims an Alembic revision ID; all four use work keys from the shared allocation register, which is explicitly unallocated pending maintainer approval.
- [x] Each `03` has a distinct per-lane `off`/`shadow`/`enforce` table; the shared "Modes" boilerplate is gone.
- [x] ACs and A gates are observable named fixtures; no verbatim copy of FR output text remains.
- [x] The shared decision profile is explicitly subordinated to the architecture and is referenced by `02`/`04`/`05`/`09` as draft guidance.
- [x] Inventory and reality-register reviewers are named, though still "proposed / signature pending".
- [ ] `content-entrypoint-inventory.md:17` downstream caller binding is resolved and reviewers approved.
- [ ] AUTH-06 ADR, per-library disposition and production candidate/freshness bounds are approved and populated.
- [ ] `09` owner verdict, reviewer, date and implementation SHA are recorded; T0 cites a signed verdict.
- [ ] RV3-01…RV3-04 are closed and README "Review guidance" covers phases 2–4.

### 10.5 Remaining owner decisions before freeze

1. Approve or replace the AUTH-06 Collection/deferral and multi-link deny-precedence ADR, then re-derive FR-1/AC-1 and `04:17`.
2. Populate and approve the per-library enrollment disposition and complete the content entry-point inventory (including reviewer approval).
3. Approve production candidate cap, projection-freshness bound and the supported backend.
4. Decide whether to approve the shared decision profile or formally keep it as a draft under the architecture baseline; record the owner and date either way.
5. Record the owner verdict, reviewer, date and implementation SHA in `09`; sign the three named freeze artifacts; close RV3-01…RV3-04.
