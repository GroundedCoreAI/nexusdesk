# Phase 3 — Additional Resource Types: Independent Review

| Item | Value |
|---|---|
| Review target | [Phase 3 requirements suite](01-business-goals.md) — `01`, `02`, `03`, `04`, `05`, `08`, `09` |
| Review type | Independent requirements and architecture-alignment review |
| Review date | 2026-12-05 (Asia/Shanghai) |
| Reviewer | WorkBuddy (independent review); requirements-review sign-off recorded 2026-12-05 in `09` |
| Baseline | [Authorization architecture V2.0](../../../architecture/authorization/authorization-architecture.md), [architecture review](../../../architecture/authorization/authorization-architecture-review.md), [delivery plan](../future-planning-backlog.md), [roadmap README](../README.md) |
| Code baseline | `origin/integration` at `c2adbd3` (#208); migration head `0084_authorization_grants`; local HEAD `39a2413` |
| Scope | Requirement quality, traceability, and deviation from the approved architecture / delivery plan. No code was changed and no tests were executed. |

> This document is an independent review of the phase suite. It is not test, development, or acceptance evidence, and does not replace [`09-requirements-review.md`](09-requirements-review.md) (the owner's requirements-review and disposition record) or the future `06`/`07` reports. Systemic findings CP-RV-01…CP-RV-10 shared by all four new phases are recorded in [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).
>
> **Independent review status (Round 3, 2026-12-05):** Round 2 findings substantially closed, including the P1 architecture deviation; ready for owner review, still not ready for implementation freeze. See [§10](#10-round-3-verification-2026-12-05-post-rv2-remediation) for the post-RV2 dispositions and new findings. Sections 1–8 are the preserved Round 1 record and §9 the Round 2 record; both are superseded as the current status by §10.
>
> **Requirements review decision (2026-12-05, recorded after this independent review):** **Requirements review passed — development authorized**, requirements review owner JackChow. The owner's decision in [`09` Requirements review sign-off record](09-requirements-review.md#requirements-review-sign-off-record-2026-12-05) closes the requirements-review / freeze gate and authorizes development to start; the independent "still not ready for implementation freeze" recommendation is resolved for that gate only, and its findings are carried into development rather than waived. Sections 1–10 are preserved unchanged as technical history; this sign-off is not an acceptance verdict, not test or acceptance evidence, and does not authorize production activation.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Eight P1 findings and five P2/P3 findings must be closed first.

This suite has the strongest acceptance scenarios of the four new phases (retired Skill version, complementary metric queries, hidden tab via copied URL, archived publish version). It also correctly refuses to treat a UI entry or published configuration as evidence of a protected runtime. However, it contains a direct scope contradiction: the delivery plan says "Retain the existing query-only boundary while building later phases", while G1/FR-1/03 explicitly plan **Skill execution** authorization. It also assumes the L2 grant store can carry four new resource types without ever defining their immutable keys, actions or registration contract — and the actual `resource_grants` table hard-codes `resource_type = 'TOOL'` and `action = 'INVOKE'`. Finally, four "independent slices" share one acceptance plan and one future `06`/`07`, so "approve and ship each slice separately" cannot be represented.

Severity: **P1** = blocks implementation freeze, makes an acceptance criterion unverifiable, or weakens a security invariant. **P2** = must be closed before acceptance. **P3** = residual risk or documentation defect to record.

## 2. Confirmed alignments

- `01:9` "Skill Library publication and application release snapshots exist, but neither proves a specific global execution path" — consistent with architecture §3 ("Global Skill library is not loaded by the runtime", "Tab is frontend-only", "No Metric Catalog or dedicated Metric Query Service") and with delivery plan §4 ("A UI entry, published configuration or sample query is insufficient evidence that a protected runtime exists").
- `02:13` (FR-1) "Distinguish global Skill from application release Skill; bind immutable published version and require authorization for both Skill and underlying Tool" — consistent with architecture §4.2 cumulative layers and delivery plan P3-SKILL T01–T03.
- `02:19` (FR-2) authoritative Metric Catalog and controlled query service, allowlisted dimensions and measures, minimum aggregation group, reviewed disclosure controls, reject arbitrary SQL — consistent with architecture §14 Phase 3 ("include dimension allowlists and minimum aggregation group size to reduce inference risk") and delivery plan P3-METRIC T02–T03.
- `02:25` (FR-3) "Define server-side stable Application/Tab identity, visibility, release and read scope. Check route and backing API independently of UI navigation" — consistent with architecture §3/§14 ("after server-side Tab/resource identity and API enforcement exist") and delivery plan P3-APP T01–T03.
- `02:31` (FR-4) "Derive versioned resource views from existing Agent Config and UI metadata. Validate discovery and runtime use without weakening existing policy, Tool grants or scope" — consistent with architecture §14 Phase 3 ("thin view over Agent Config publish versions and UI metadata; do not create a parallel configuration system") and §2.2 non-goal.
- `01:28` excludes "Generic execution, raw SQL, approval/write grants and a parallel Assistant configuration store" — consistent with architecture §2.2 and §14 Future (writes/approvals require a separate security review).
- `02:41-44` AC-1..AC-4 are concrete negative cases (zero provider calls, complementary queries and foreign tenant IDs, copied URL/API, archived/foreign publish version) — better than the verbatim template rows in the other phases, although they are still copied verbatim into IT/A rows.
- Status headers state implementation and verification have not started; `06`/`07` are correctly absent. Cited `c2adbd3` exists on `origin/integration`.

## 3. Findings

### P3-RV-01 — FR contracts, UT cases, IT cases and A gates are template placeholders [P1]

**Location:** `02-requirements.md:11-31`, `:41-44`; `04-test-plan.md:15-22`; `05-acceptance-plan.md:15-18`.

**Evidence:** All four FRs are single prose paragraphs without trigger/input/output/failure rows or denial reason codes; all four UT rows are the identical "Run the `<X>` evaluator with a valid scoped input, then repeat with an unknown or crossed resource/principal and assert fail-closed behavior"; all four IT rows and all four A gates are verbatim copies of AC rows (CP-RV-02/CP-RV-03). Note that AC-2's "fixtures include complementary queries" is a genuinely useful security case, but P3-IT-02 and A2 merely restate it — no complementary-query tuple, aggregation result or differencing assertion is defined.

**Impact:** `06` cannot record node IDs, input tuples or measurable outcomes; the differencing/inference control in AC-2 is not executable.

**Required change:** Rewrite FRs as contracts; derive UT/IT/A rows with concrete inputs, fixture state and assertions, preserving the good negative cases.

**Verification:** No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and observable assertion.

### P3-RV-02 — Skill execution contradicts the retained query-only boundary [P1]

**Location:** `01-business-goals.md:19` (G1), `:26`; `02-requirements.md:13` (FR-1), `:41` (AC-1); `03-technical-design.md:11`, `:30`; `../future-planning-backlog.md` §1; `../README.md` Principles.

**Evidence:** G1 says "authorize reviewed published **Skill execution**"; FR-1 says "require authorization for both Skill and underlying Tool"; `03:30` says "Resolve a Skill release ... server-side before computing scope and applicable grants"; `08:12` T1 says "wire the reviewed Skill, release and Tool boundaries". But `01:26` simultaneously says "query-only reviewed allowlist version per slice", the delivery plan §1 says "**Retain the existing query-only boundary while building later phases**", architecture §1 says the first slice "excludes all write, **execution**, approval, and document-level content permissions", and architecture §14 Future reserves execution-related capabilities for "Only after a separate security review". The earlier backlog version (removed in the 2026-12-05 revision) contained an explicit entry gate "query-only boundary reconsidered explicitly if needed" for Phase 3; the new backlog deleted that gate and replaced it with "Retain ... while building later phases" while still specifying Skill invocation in §4 P3-SKILL T03.

**Impact:** The phase both assumes and denies an execution grant. Without an owner decision, an implementer cannot tell whether `USE` on a Skill is in scope for this roadmap or requires the separate security review reserved for writes/approvals. This is a scope-level deviation, not a wording nit.

**Required change:** Obtain an explicit owner decision (recorded as an ADR or a signed scope note) on whether Phase 3 includes Skill execution authorization; if yes, state how it relates to architecture §14 Future and why no separate security review is needed; if no, rewrite G1/FR-1/AC-1 and `03` to a query-only reviewed adapter. Reconcile the delivery plan §1 sentence with §4.

**Verification:** `01`, `02`, `03`, `04`, `05`, `08`, `09` and the delivery plan agree on one boundary, with the decision referenced.

### P3-RV-03 — Four independent slices share one acceptance plan and one future `06`/`07` [P1]

**Location:** `01-business-goals.md:13`, `:26`; `04-test-plan.md`; `05-acceptance-plan.md`; `08-implementation-breakdown.md:12-15`; `../future-planning-backlog.md` §1, §4.

**Evidence:** `01:26` "Approve and ship each slice separately after inventory"; delivery plan §1 "Independent slices | 3 — Additional resource types | Each resource has an authoritative identity, a real runtime and a reviewed query adapter | **Independently accept and enable each resource**"; §4 "Plan independent slices". Architecture §14 Phase 3 "Enable each resource only after its runtime and enforcement contract exists". Yet the suite has a single `04` test plan, a single `05` acceptance plan with A1–A4 in one pass judgement, and (per README) a single `06`/`07` per phase. `08` T1–T4 are gated on "T0 and separate slice readiness" but there is no per-slice readiness artifact or per-slice acceptance record.

**Impact:** "Ship each slice separately" cannot be evidenced. Either all four slices are accepted together (violating the independent gate) or the phase produces undocumented partial acceptance. A Metric slice with an unproven disclosure service could be accepted on the strength of the Skill slice's evidence.

**Required change:** Define per-slice readiness artifacts (identity, runtime, reviewed adapter) and a per-slice acceptance record — either partitioned `06`/`07` sections with explicit per-slice verdicts, or one sub-document per slice. State that A1–A4 are independent gates, not one combined pass.

**Verification:** Each slice has its own evidenced gate and recorded verdict; the phase `07` lists four independent dispositions.

### P3-RV-04 — No resource identity, action or registration contract; `resource_grants` CHECK constraints block all four slices [P1]

**Location:** `01-business-goals.md:13`, `:26`; `03-technical-design.md:30`, `:36`; `02-requirements.md` (all FRs); `09-requirements-review.md:13`.

**Evidence:** `03:30` says "Use exact namespace keys and immutable published versions" and `:36` says "Freeze identifier grammar ... before coding", but the suite never defines the `resource_type` values, immutable key grammar, or the mapping from each slice to the architecture's actions in §4.4 (`USE` for Skill, `QUERY` for Metric, `ACCESS` for Application/Tab). Architecture §5.1 requires "Resource IDs are immutable, business-readable machine identifiers ... For non-Tool resources, use a similarly stable, module-owned business key", and §5.1.1 requires "The mapping must be centralized and explicit. A grant is invalid if its resource key does not resolve to exactly one active ... entry. Add a contract check for every active grant." §5.2 prohibits a standalone Resource Registry and says a materialized projection is optional. **Code check:** `0084_authorization_grants.py:30-35` hard-codes `CHECK (subject_type IN ('USER','ROLE'))`, `CHECK (resource_type = 'TOOL')` and `CHECK (action = 'INVOKE')`, and `:51-59` builds the unique index with `resource_version`. None of the four FRs, `03` or `08` mentions extending these constraints or the resolver.

**Impact:** As drafted, no Skill/Metric/Application/Tab/Profile grant can be inserted at all. An implementer would have to invent both the key grammar and the schema change — the exact failure mode architecture §5.1.1 exists to prevent.

**Required change:** Define per-slice `resource_type`, immutable key grammar, action, version binding and exact-resolution contract; name the Alembic revision that relaxes the three CHECK constraints and extends the unique index; add a contract check that every active grant resolves to one active resource; state the §5.2 registration approach (adapters/views, no standalone registry).

**Verification:** `03` contains the mapping table; a schema/contract test proves a grant with an unresolvable or disabled resource is denied.

### P3-RV-05 — Simulation/live separation and legacy bypass closure have no case [P1]

**Location:** `02-requirements.md:13` (FR-1), `:41` (AC-1); `03-technical-design.md:19`; `04-test-plan.md:15-16`; `08-implementation-breakdown.md:12` (T1).

**Evidence:** FR-1 says "Simulation never inherits live authority", and delivery plan P3-SKILL requires "Simulated and published paths remain distinct; disabled/version-mismatched or non-read Skill fails before execution". Architecture §7.3 requires closing bypasses including "**Skill tests**, and any direct ToolGateway caller" and a "contract test that enumerates execution entry points and proves policy + ledger coverage". But `03:19` lists `skill_library/testing.py` as a seam without a disposition, no IT/CM case covers the simulation path, and AC-1's "zero provider calls" is about a retired version, not about simulation reaching the live runtime. **Code check:** `business_capabilities/skill_library/testing.py` implements a test executor with a `_query` path; the suite does not inventory it.

**Impact:** A Skill test/simulation path could reach the live Tool gateway without an L0–L2 decision, reproducing the Phase 0 bypass defect that was closed with an enumerating contract test.

**Required change:** Add a named entry-point inventory covering simulation, global publish-to-runtime, application release and direct gateway paths; add an IT case proving simulation produces no live provider call and no grant/ledger bypass; add the enumerating contract test.

**Verification:** The inventory is reviewed and the contract test fails if a reachable path lacks policy/ledger evidence.

### P3-RV-06 — "Authorize use of published Agent Config" reads as a new grant source, conflicting with §4.2/§4.4 [P1]

**Location:** `01-business-goals.md:22` (G4); `02-requirements.md:31` (FR-4), `:44` (AC-4); `03-technical-design.md:30`.

**Evidence:** Architecture §4.2 states plainly: "The following are **restrictions, not sources of additional authority**: Agent Config / Assistant Profile capability allowlist ... No assistant, session, worker, runtime provider, memory item, model output, or tool output can expand the user's permissions." §4.4: "Discovery is derived from an actionable permission and the current Assistant/Agent Config allowlist ... An explicit discover-only grant may be added later only for a demonstrated use case." §14 Phase 3: "Assistant/Profile: model as a **thin view** over Agent Config publish versions and UI metadata; do not create a parallel configuration system." G4/FR-4 say "authorize use of published Agent Config" and "Derive versioned resource views" without stating that Profile is a restriction/view and cannot grant or widen authority. Given P3-RV-04 (undefined `resource_type`/action), a reader could implement Profile as a new L2 grant resource.

**Impact:** Risk of a parallel authority source or a discover-only grant, both explicitly constrained by §4.2/§4.4/§2.2.

**Required change:** State explicitly that the Assistant/Profile slice is a version-binding/discovery view over Agent Config, not an L2 grant source; define how `ACCESS`-like discovery is derived from actionable permissions; keep AC-4's "allowed Profile cannot make an ungranted Tool callable".

**Verification:** FR-4 and `03` contain the restriction statement; AC-4 asserts no permission elevation.

### P3-RV-07 — Metric disclosure controls are not quantified; differencing assumptions are untested [P1]

**Location:** `02-requirements.md:19` (FR-2), `:42` (AC-2); `04-test-plan.md:18`; `05-acceptance-plan.md:16`.

**Evidence:** FR-2 requires "minimum aggregation group, and reviewed disclosure controls" but defines no minimum group size, no dimension allowlist artifact, no measure allowlist and no owner approval. Architecture §14 Phase 3 says "include dimension allowlists and minimum aggregation group size to reduce inference risk"; delivery plan P3-METRIC requires "aggregation and minimum group rules" and "test aggregation disclosure and **differencing assumptions**". AC-2 mentions "complementary queries" but P3-IT-02/A2 restate it with no query tuples or expected aggregate values. Compare Phase 0 RV-09, which required an owner-approved constant or a controlled fixture value with no asserted production default.

**Impact:** A small-group or differencing disclosure control cannot be tested or reviewed; the constant would be invented by an implementer.

**Required change:** Define the minimum group size and dimension/measure allowlists as a named, owner-reviewed artifact; add IT cases with concrete complementary query tuples, expected aggregates and a small-group rejection.

**Verification:** AC-2/IT-02 cite the artifact and assert exact aggregate/disclosure outcomes.

### P3-RV-08 — No mode matrix, decision-record assertions or cache invalidation for new resource types [P1]

**Location:** `02-requirements.md:35` (cross-cutting); `03-technical-design.md:27`; `04-test-plan.md:23-24` (CM); `05-acceptance-plan.md:21-23` (C1–C3).

**Evidence:** Cross-cutting is generic boilerplate (CP-RV-05). Architecture §6.3 requires `off`/`shadow`/`enforce` with shadow comparison; §12.2 requires cache keys including resource/action/scope hash/policy version and invalidation on resource lifecycle changes; §12.1 requires the full decision-record field set. CM-02 checks only four fields (CP-RV-06). None of the four slices defines how a disabled/retired/published-version change invalidates decisions — particularly relevant to AC-1 "Retired Skill version ... zero provider calls" and AC-3 "revoked, stale and foreign releases".

**Required change:** Add the mode matrix, per-slice shadow parity, cache-invalidation/version rules for published versions and releases, and the full §12.1 assertion in CM-02.

**Verification:** IT cases prove a retired version or stale release is denied on the next decision after the version bump.

### P3-RV-09 — `09` is an unchecked agenda; README and baseline metadata are inconsistent [P2]

**Location:** `09-requirements-review.md:1`, `:3`, `:13-16`; `../README.md:4`, `:22-26`, `:30`; `../future-planning-backlog.md:4-5`.

**Evidence:** `09` is titled "Phase 3 Additional Resources — Requirements review agenda", status "Pending owner review. No verdict or approval has been recorded", with four unchecked boxes (CP-RV-01). README cites `e2683e7` and stale 2026-12-04 dates while suites/backlog cite `c2adbd3`/`0084_authorization_grants`; the roadmap "Dependency / directory" column lost dependency text; README review guidance covers only Phase 0/1 (CP-RV-08). T0 in `08` is gated on "Requirements review", which has no verdict.

**Required change:** Record the owner verdict in `09`, refresh README basis/dates/dependencies/guidance, and replace the circular T0 gate.

**Verification:** `09` has a signed verdict; README and all four suites agree on baseline.

### P3-RV-10 — Reality register and code seams lack evidence and precision [P2]

**Location:** `08-implementation-breakdown.md:19-23` (R1–R3); `03-technical-design.md:15`, `:19-22`.

**Evidence:** R1–R3 are verbatim copies of `01:9`, `:26`, `:28` (CP-RV-07). Seams are short paths whose real locations differ: `service_apps/runtime.py`, `routes.py`, `releases.py`, `skills.py` resolve under `business_capabilities/customer_service/service_apps/`; `skill_library/service.py` and `testing.py` under `business_capabilities/skill_library/`; `platform_services/observability` under `core_platform/platform_services/`. "frontend navigation and API clients" is listed as an integration seam even though FR-3 requires route/API checks independent of UI. "proposed Metric Catalog and Query Service" is correctly marked proposed but has no creation decision.

**Required change:** Convert R1–R3 to adjudications with exact `module:function`; give resolved paths; separate backend enforcement seams from frontend presentation.

**Verification:** Every seam resolves to an exact path; UI entries are marked as consumers, not enforcement points.

### P3-RV-11 — `03` sign-off is a copy of `01`, and `09` contradicts the drafted slices [P2]

**Location:** `03-technical-design.md:34`; `09-requirements-review.md:9`; `01-business-goals.md:13`.

**Evidence:** `03:34` "Required design sign-off" is a verbatim copy of `01:13` (CP-RV-09). `09:9` says "Require a working global Skill load path, reviewed metric disclosure limits, or stable App/Tab identity **before drafting the corresponding enablement decision**" — but all four slices already have drafted FRs, ACs, test cases, acceptance gates and tasks. Delivery plan §4 likewise says "A UI entry ... is insufficient evidence that a protected runtime exists", and §6 says "Start with a decision review ... Once a phase is activated, create its 01–05 and 08 documents".

**Impact:** The suite was written before the per-slice readiness decisions it says must precede drafting, so all four slices may be built on unproven runtimes.

**Required change:** Record a per-slice readiness decision (identity, runtime, reviewed adapter) and reference it from `03`/`08`; mark any slice lacking evidence as not activated rather than drafting its enablement cases.

**Verification:** Each activated slice cites its readiness artifact; inactive slices are explicitly deferred.

### P3-RV-12 — Server-side Tab/Application resource contract is required but not defined [P2]

**Location:** `02-requirements.md:25` (FR-3), `:43` (AC-3); `03-technical-design.md:21`.

**Evidence:** Architecture §3: "Tab is frontend-only ... Do not grant Tab resources until a server-side resource contract exists"; §14: "after server-side Tab/resource identity and API enforcement exist". FR-3 says "Define server-side stable Application/Tab identity, visibility, release and read scope" — correct as an intention, but no artifact defines the contract, and `03:21` lists `frontend navigation and API clients` as a seam. AC-3's "copied URL/API" case is appropriate but has no named route list or release fixture.

**Required change:** Add a named server-side Tab/Application identity and route contract with a release-binding rule and an enumerated route inventory.

**Verification:** AC-3/IT-03 cite the route list and assert direct URL/API parity with UI for hidden, disabled, foreign and changed releases.

### P3-RV-13 — Grammar defect [P3]

**Location:** `02-requirements.md:23` ("As a application owner").

**Evidence:** "As a application owner" is ungrammatical; `09` title uses an auto-generated slug rather than the numbered convention (CP-RV-10).

**Required change:** Correct the article and align the `09` title with the Phase 0/1 convention.

**Verification:** All user stories and titles follow the accepted convention.

## 4. Deviation analysis

| ID | Baseline requirement | Suite statement | Assessment |
|---|---|---|---|
| D-01 | Architecture §1/§14, delivery plan §1: retain the query-only boundary; execution requires a separate decision | G1/FR-1/`03:30` plan Skill **execution** authorization; `01:26` simultaneously says query-only | **Deviation** — direct internal contradiction, no owner decision |
| D-02 | Architecture §14 Phase 3 / delivery plan §1/§4: enable each resource independently after runtime + enforcement contract | Single `04`/`05`/future `06`/`07`; A1–A4 one pass judgement | **Deviation** — independent acceptance gate lost |
| D-03 | Architecture §5.1/§5.1.1: immutable module-owned keys, centralized explicit mapping, contract check per active grant | `03:30` "exact namespace keys" with no grammar, actions or mapping | **Deviation** |
| D-04 | `0084_authorization_grants.py:30-35` CHECK `resource_type='TOOL'`, `action='INVOKE'`, `subject_type IN ('USER','ROLE')` | No schema change described | **Gap** — slices not implementable as drafted |
| D-05 | Architecture §4.4 action table: `USE`, `QUERY`, `ACCESS` | No action names in FRs or `03` | **Deviation** |
| D-06 | Architecture §5.2: no standalone Resource Registry; optional materialized projection | `03:30` "Resolve ... candidate server-side" with no registration approach | **Gap** |
| D-07 | Architecture §7.3: close Skill-test/direct-gateway bypasses with an enumerating contract test | FR-1 "Simulation never inherits live authority" with no case | **Deviation** |
| D-08 | Architecture §4.2/§4.4/§14: Profile is a restriction / thin view, not an authority source | G4/FR-4 "authorize use of published Agent Config" | **Deviation risk** — must state restriction explicitly |
| D-09 | Architecture §14 / delivery plan P3-METRIC: dimension allowlists, minimum group size, differencing assumptions | "reviewed disclosure controls" with no constant or artifact | **Deviation** |
| D-10 | Architecture §6.3 / §12.1 / §12.2: mode matrix, decision-record fields, cache invalidation | Generic cross-cutting; CM-02 four fields | **Deviation** (CP-RV-05/06) |
| D-11 | Delivery plan §6 / `09:9`: per-slice readiness decision before drafting enablement | All four slices fully drafted | **Deviation** — sequencing inverted |
| D-12 | Requirement-lifecycle skill / Phase 0/1 accepted reviews: concrete FR contracts and executable cases | Prose FRs, identical UT placeholders, verbatim IT/A copies | **Regression** (CP-RV-02/03) |

## 5. Systemic findings

CP-RV-01 through CP-RV-10 apply to this suite in full; see [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). Phase-specific additions: the `09` agenda's "Review Independent readiness and exact resource identity for each slice" identifies the two most important open decisions in this phase, but neither is resolved in `01`–`05` or `08`.

## 6. Remediation order

1. **P3-RV-02 / D-01**: obtain the owner decision on the query-only boundary and reconcile the delivery plan.
2. **P3-RV-04 / P3-RV-06 / P3-RV-12**: define per-slice resource identity, actions, mapping, CHECK-constraint migration and the Profile restriction statement.
3. **P3-RV-03 / P3-RV-11**: define per-slice readiness artifacts and independent acceptance records; defer unproven slices.
4. **P3-RV-01 / CP-RV-02/03**: rewrite FR contracts and derive executable UT/IT/A cases.
5. **P3-RV-05 / P3-RV-07**: simulation/live separation with an enumerating contract test; quantified metric disclosure artifact and differencing cases.
6. **P3-RV-08**: mode matrix, full decision-record assertion and version/cache invalidation.
7. **P3-RV-09 / P3-RV-10 / P3-RV-13**: `09` verdict, README consistency, reality register, seam precision, grammar.
8. Record the integration revision used for implementation in `09`.

## 7. Re-review checklist

- [ ] One owner-approved boundary decision covers Skill execution vs query-only, referenced by all documents and the delivery plan.
- [ ] Per-slice `resource_type`, immutable key grammar, action, version binding and exact-resolution contract exist; the `0084` CHECK migration is planned.
- [ ] Profile is explicitly a restriction/thin view, not an L2 authority source.
- [ ] Each slice has its own readiness artifact and recorded acceptance disposition.
- [ ] Simulation/live separation has an inventory and an enumerating contract test.
- [ ] Minimum group size, dimension/measure allowlists and complementary-query cases are defined and owner-reviewed.
- [ ] No FR/UT/IT/A row is a verbatim copy of another row's expected value; each has a concrete input and assertion.
- [ ] Mode matrix, shadow parity, cache/version invalidation and full §12.1 decision-record assertion exist.
- [ ] `09` carries a signed verdict; T0 cites it; README basis/dates/dependencies/guidance are aligned.
- [ ] `08` R rows contain exact `module:function`, reviewer and disposition.

## 8. Status note

Round 1 (sections 1–8) did not change the phase suite. After remediation, [`09-requirements-review.md`](09-requirements-review.md) now records an independent "not ready for implementation freeze" verdict, a finding-by-finding disposition table and an owner signature block that is still pending. Test and acceptance results belong in `06` and `07` after execution. Stage acceptance does not authorize production activation. Section 9 records the Round 2 verification of the revised suite.

## 9. Round 2 verification (2026-12-05, post-remediation)

> **Scope.** Re-review of the revised `01`–`05`, `08`, `09`, the new [slice readiness records](slice-readiness.md), the [shared decision contract](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 are the unchanged Round 1 record; this section records dispositions only. No code was changed and no tests were executed. Verified baseline is still `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Cross-phase findings RV2-01…RV2-05 are recorded in [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

### 9.1 Round 2 verdict

**Materially improved in every Round 1 dimension except one; a new P1 architecture deviation was introduced. Still not ready for implementation freeze.** Nine of thirteen Round 1 findings are closed and four are partially closed; none is open or regressed. The scope contradiction is gone (Skill is now a reviewed query adapter only, and the delivery plan §4 agrees), the four slices have independent readiness records and independent `06`/`07` partitions, immutable key grammar and the `0084` CHECK migration are specified, the Profile slice is explicitly a derived view with no L2 grant, metric disclosure has a concrete k=5 complementary-query artifact, and the simulation/direct-gateway bypass is inventoried with an enumerating contract test.

However **P3-RV2-01 [P1]** is new: the revised `03:27` defines the new resource actions as `INVOKE` (Skill/Metric) and `READ` (Application/Tab), while architecture §4.4 mandates `USE`, `QUERY` and `ACCESS`. Round 1 finding P3-RV-04/D-05 asked for actions to be defined; they are now defined, but with values that contradict the approved action table and would shape the schema CHECK pairs. This must be corrected before freeze.

### 9.2 Finding disposition

Status legend as in [§9.2 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

| Finding | Round 2 status | Verification evidence |
|---|---|---|
| P3-RV-01 | Partially closed | `02:10-48` FRs now carry Trigger / Trusted inputs / Output and state / Denial and audit / Trace; `04:16-25` UT/IT/CM rows have concrete fixtures, version values and assertions; `05:16-19` A gates are distinct pass criteria. Residual: all four AC (`02:65-68`) and US (`02:52-55`) rows verbatim-copy the FR "Output and state" cell — RV2-03. |
| P3-RV-02 | Closed | G1 `01:20` "authorize only a reviewed published Skill query adapter"; FR-1 `02:16` "General Skill execution is excluded unless separately approved"; `03:33` "Skill means a reviewed query adapter only; general execution requires a separate scope/security approval"; `05:16` A1 "accept only the selected read adapter". The delivery plan §4 P3-SKILL T03 now says "authorize only a reviewed Skill query adapter" — suite and delivery plan agree on one query-only boundary. |
| P3-RV-03 | Closed | [slice-readiness.md](slice-readiness.md) defines four independent rows with "Independent report partition" / `06/07 Skill (A1)`…`(A4)`; `05:29` "A1–A4 are distinct slice verdicts"; `08:26`; `03:33` "None of the four slices are activated solely by this suite"; `08:13-16` T1–T4 are each gated on "T0 and separate slice readiness". |
| P3-RV-04 | Partially closed — see P3-RV2-01 | `03:27` defines `skill:<namespace>.<slug>`, `metric:<namespace>.<slug>`, `application:<uuid>`, `tab:<app-uuid>.<slug>` with immutable versions, a lowercase-ASCII grammar, UUID canonical form, no standalone registry and exact-resolution contract test; `03:29` plans `0085_authorization_resource_types`, valid type/action pairs, scoped active uniqueness and revision/version invalidation. **Residual:** the action values contradict architecture §4.4 — P3-RV2-01 [P1]. |
| P3-RV-05 | Closed | `slice-readiness.md:17-26` Skill entry-point inventory covers simulation, global published load, application release and direct gateway with exact symbols; `04:16` UT-01 uses a provider that raises on any live call; `04:17` IT-01 asserts simulator and disabled paths have zero upstream calls; the enumerating contract test fails on unknown paths. |
| P3-RV-06 | Closed | FR-4 `02:46` "This view has no independent L2 grant or ACCESS grant"; `03:27` "Assistant/Profile derive discovery from existing actionable IAM and active Agent Config publish version; no L2 ACCESS grant"; `04:23` IT-04 "Assert no Tool handler call or grant rows for Profile"; `05:19` A4 "no separate Profile grants appear". |
| P3-RV-07 | Closed | `03:33` fixture k=5; `slice-readiness.md:28-34` names catalog keys, versions, allowed dimensions/measures, minimum group, complementary-query release model and data owner, with total 8 / A 5 / B 3; `04:18` UT-02 group 4 suppressed / group 5 released; `04:19` IT-02 total+A reveals B → blocked; `05:17` A2 cites the approved disclosure artifact. Production threshold remains a named owner decision. |
| P3-RV-08 | Closed | Shared decision contract; `03:29` "Update revision on publication, revocation and release change; invalidate the previous key/version, never follow it automatically"; `04:24-25` CM-01/CM-02. |
| P3-RV-09 | Partially closed | `09` now carries an independent verdict, a 13-row disposition table, closure criteria and an owner signature block; README basis/dates/roadmap refreshed. Residual: signature and implementation SHA are "Pending"; README "Review guidance" still covers only Phase 0/1. |
| P3-RV-10 | Partially closed | `08:22-24` R1–R3 cite exact `module:function` seams (verified: `ApplicationRuntimeResolver.resolve`, `authorization/resources.py::resolve_query_resource`, `AgentService.publish`), observed behavior and adjudication; `slice-readiness.md:19-22` gives resolved paths for the four Skill entries. Residual: `03:20-23` still lists "frontend navigation and API clients" as an integration seam despite FR-3 requiring UI-independent checks, and reviewers are not named owners (RV2-05). |
| P3-RV-11 | Closed | `03:31-33` "Decisions required before implementation" with per-slice readiness; `slice-readiness.md:3` "No slice is activated"; `08:13-16` per-slice gates; `09:10` lists separate approvals and readiness evidence as remaining owner decisions. |
| P3-RV-12 | Closed | `slice-readiness.md:36-45` server-owned `(method, route template)` inventory, stable Application/Tab key, release ID, example fixture `GET /applications/A/tabs/summary`, backing endpoint mapped to the same decision, non-enumerating denial, and an explicit note that the example is a test contract, not an existing endpoint; `04:21` IT-03. |
| P3-RV-13 | Closed | "As a application owner" removed (user stories replaced by "User outcomes"); `09` title follows the numbered convention. |

### 9.3 Deviation status

| D-ID | Round 1 assessment | Round 2 status |
|---|---|---|
| D-01 | Deviation — Skill execution vs query-only contradiction | Closed — G1/FR-1/`03:33`/`05:16` and delivery plan §4 all query-only |
| D-02 | Deviation — independent acceptance gate lost | Closed — slice-readiness partitions, `05:29`, `08:13-16` |
| D-03 | Deviation — no immutable key grammar / mapping | Closed — `03:27` grammar + `03:29` exact-resolution contract test |
| D-04 | Gap — `0084` CHECK constraints block all four slices | Closed — `03:29` additive `0085_authorization_resource_types` and valid type/action pairs (RV2-01 collision) |
| D-05 | Deviation — no `USE`/`QUERY`/`ACCESS` action names | **Not closed — new deviation P3-RV2-01 [P1]** |
| D-06 | Gap — no registration approach | Closed — `03:27` "business-owned adapters/views … no new standalone registry" |
| D-07 | Deviation — simulation/direct-gateway bypass | Closed — Skill inventory + IT-01 + enumerating contract test |
| D-08 | Deviation risk — Profile as authority source | Closed — FR-4, `03:27`, IT-04, A4 |
| D-09 | Deviation — unquantified disclosure controls | Closed — k=5 artifact, UT-02, IT-02 |
| D-10 | Deviation — mode matrix / decision records / cache | Closed — shared contract, `03:29`, CM-01/CM-02 |
| D-11 | Deviation — per-slice readiness before drafting | Closed — slice-readiness "No slice is activated", per-slice gates |
| D-12 | Regression — prose FRs / placeholder cases | Closed — structured FRs, concrete UT/IT/CM, distinct A gates (RV2-03 residual) |

### 9.4 New findings in Round 2

Cross-phase findings **RV2-01…RV2-05** apply in full; see [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

| ID | Severity | Finding and evidence | Required change |
|---|---|---|---|
| P3-RV2-01 | P1 | Architecture §4.4 (`../../../architecture/authorization/authorization-architecture.md:153-160`) fixes the initial action table: `Skill → USE`, `Metric → QUERY`, `Application / Tab → ACCESS`; `INVOKE` is the Tool action and `READ` is a Document action. The revised `03:27` says "Skill/Metric use reviewed query INVOKE; Application/Tab use READ", `slice-readiness.md:39` says "action READ", and FR-3 `02:36` says "require actionable READ permission". The planned `0084` CHECK relaxation would therefore encode type/action pairs that do not match the approved model. | Use `USE`/`QUERY`/`ACCESS` per §4.4, or record an explicit owner-approved ADR amending the architecture; then re-derive the type/action pairs in `03:29`, FR-3, `slice-readiness.md` and the UT/IT cases. This is the highest-priority Round 2 item in this phase. |

### 9.5 Re-review checklist (Round 2)

- [x] One owner-approved boundary decision covers Skill execution vs query-only, referenced by the suite and the delivery plan.
- [ ] Per-slice `resource_type`, immutable key grammar, action, version binding and exact-resolution contract exist and **use the architecture §4.4 action values**; the `0084` CHECK migration is planned.
- [x] Profile is explicitly a restriction/thin view, not an L2 authority source.
- [x] Each slice has its own readiness artifact and recorded acceptance disposition.
- [x] Simulation/live separation has an inventory and an enumerating contract test.
- [x] Minimum group size, dimension/measure allowlists and complementary-query cases are defined and owner-reviewed (k=5 fixture).
- [x] No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and assertion.
- [x] Mode matrix, shadow parity, cache/version invalidation and full §12.1 decision-record assertion exist.
- [ ] `09` carries a signed verdict; T0 cites it; README "Review guidance" covers phases 2–4.
- [x] `08` R rows contain exact `module:function` and adjudication.
- [ ] P3-RV2-01 and RV2-01…RV2-05 are closed.

### 9.6 Remaining owner decisions before freeze

1. **P3-RV2-01**: confirm the §4.4 action set (`USE`/`QUERY`/`ACCESS`) or approve an ADR that amends it, then re-derive the migration and cases.
2. Approve each slice's readiness record (identity, runtime, reviewed adapter) independently; no slice is activated by this suite.
3. Approve the production metric threshold, permitted query families and complementary-query policy (k=5 is a fixture).
4. Approve the server-owned Tab/route and release binding; enumerate real router symbols and methods.
5. Record the owner verdict, reviewer, date and implementation SHA in `09`; close RV2-01…RV2-05.

## 10. Round 3 verification (2026-12-05, post-RV2 remediation)

> **Scope.** Re-review of the second remediation: the revised `01`–`05`, `08`, `09`, the new [migration allocation register](../migration-allocation-register.md), the revised [shared decision profile](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 (Round 1) and §9 (Round 2) are preserved unchanged. No code was changed and no tests were executed. Verified baseline remains `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Architecture §4.4 action table and every cited `module:function` symbol were checked against the codebase.

### 10.1 Round 3 verdict

**Round 2 findings substantially closed, including the P1 architecture deviation; ready for owner review, still not ready for implementation freeze.** Seven of the nine applicable Round 2 / phase-specific findings are closed and two are partially closed; none regressed. **P3-RV2-01 [P1] is closed**: the action set now matches architecture §4.4 throughout the requirements, design, slice-readiness and test layers. Freeze remains blocked by unsigned `09`, per-slice readiness approvals, the production metric threshold and the RV3 series — most notably the internally contradictory `09` Round 2 row (RV3-01).

### 10.2 Round 2 finding disposition

Status legend: **Closed** — the Round 2 verification criterion is now met; **Partially closed** — substantive remediation with a named residual; **Open** / **Regressed** — no material change or a reintroduced defect.

| Finding | Round 3 status | Verification evidence |
|---|---|---|
| RV2-01 | Closed | All four `03`s now cite work keys `M-KNOWLEDGE-ACL`, `M-ORG-IDENTITY`, `M-RESOURCE-TYPES` and `M-DECISION-INDEX` from the new [migration allocation register](../migration-allocation-register.md), each with a "Migration allocation" section stating "Proposed identifiers are work keys and cannot be used as Alembic revision IDs". `0085` occurs zero times in any `03`. The register is explicitly "Unallocated; maintainer approval pending" and defines the allocate-before-file procedure (refresh integration, verify `alembic heads`, record unique revision/parent/branch/date). |
| RV2-02 | Closed | "Modes, audit and invalidation" is now a per-lane `off`/`shadow`/`enforce` table in each `03`; the four paragraphs are byte-different (1019 / 837 / 962 / 898 chars). Phase 2 has KB/Document, retrieval/replay and Knowledge Tool lanes; Phase 2b directory and Knowledge-subject lanes; Phase 3 Skill, Metric/App-Tab and Profile lanes; Phase 4 explorer, bulk and emergency lanes. The Phase-4-specific "neither dispatches a Tool" clause is gone. |
| RV2-03 | Closed | 0 of 17 AC rows now match the corresponding FR "Output and state" cell; ACs are named fixtures with expected values (ACL-EMPTY, ACL-RANK, ACL-REVOKE, SKILL-VERSION, METRIC-DIFF, TAB-RELEASE, PROFILE-TOOL and equivalents). US rows are user-visible outcomes. All 17 `05` A gates are also distinct from AC text (verbatim-copy count 0). |
| RV2-04 | Partially closed | The [shared decision profile](../shared-decision-contract.md) remains "Draft application profile; owner approval pending" with "Proposed document owner: JackChow, to confirm. Approval date: pending", but now declares "Architecture is authoritative"; backlog §6 says "Use the draft shared profile for traceability" instead of letting a draft govern freeze; all four `02`/`04`/`05`/`09` reference it as "draft evidence guidance under the architecture baseline". Owner and approval date remain open — see RV3-02. |
| RV2-05 | Partially closed | The `02` cross-cutting placeholder ("Review exact knobs and defaults") is replaced by a shared-contract reference, though the resulting paragraph is still byte-identical in all four phases (RV3-04). [Content entry-point inventory](../phase-2-knowledge-acl/content-entrypoint-inventory.md) names "JackChow (proposed reviewer)" on all nine rows; all four `08` reality registers name "JackChow (proposed document disposition owner; signature pending)"; the [library disposition](../phase-2-knowledge-acl/library-enrollment-disposition.md) names a proposed production inventory owner. Residual: `content-entrypoint-inventory.md:17` still says "downstream caller binding must be proved", and every reviewer is "proposed / signature pending" rather than an approved owner. |
| P3-RV2-01 [P1] | Closed | `03:25` states "Exact grant pairs follow architecture §4.4: SKILL/USE, METRIC/QUERY, APPLICATION/ACCESS and TAB/ACCESS … TOOL/INVOKE remains separate"; `02` FR-3 requires "ACCESS derived from an underlying actionable permission"; [slice-readiness.md](slice-readiness.md):39 uses "action ACCESS"; `04:31` adds wrong-action fixtures that reject "Skill INVOKE, Metric INVOKE and Tab READ before persistence" and requires TOOL/INVOKE for an approved Skill USE. Verified against architecture §4.4 (Tool INVOKE, KB SEARCH, Document READ/SEARCH, Metric QUERY, Skill USE, Application/Tab ACCESS). |

### 10.3 New findings in Round 3 (RV3)

Cross-phase findings **RV3-01…RV3-04** apply in full; see [§10.3 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). RV3-01 is most acute here: `09:22` now claims the "Round 2 draft now matches architecture §4.4", which contradicts both the same file's Round 2 results section and §9.2 of this review. RV3-03 covers the two remaining non-resolved seams.


### 10.4 Re-review checklist (Round 3)

- [x] All four slices use architecture §4.4 action values; wrong-action negative fixtures exist; TOOL/INVOKE stays independent.
- [x] Per-slice readiness records, independent `06/07` partitions and A1–A4 verdicts remain intact.
- [x] `03` cites work key `M-RESOURCE-TYPES`; `0085` is gone.
- [x] Lane-specific `off`/`shadow`/`enforce` table covers Skill, Metric/App-Tab and Profile.
- [x] ACs and A gates are observable named fixtures (SKILL-VERSION, METRIC-DIFF, TAB-RELEASE, PROFILE-TOOL).
- [ ] `09:22` P3-RV-04 wording is corrected so the Round 2 record is not retrospectively rewritten (RV3-01).
- [ ] Phase 3 `03:19-20` seams are resolved or explicitly labelled inventory-only (RV3-03).
- [ ] Owner approves each slice's readiness, production metric threshold and Tab/route binding.
- [ ] `09` owner verdict, reviewer, date and implementation SHA are recorded; T0 cites a signed verdict.
- [ ] RV3-01…RV3-04 are closed.

### 10.5 Remaining owner decisions before freeze

1. Independently approve each slice's readiness record (identity, runtime, reviewed adapter); no slice is activated by this suite.
2. Approve the production metric threshold, permitted query families and complementary-query policy (k=5 is a fixture).
3. Approve the server-owned Tab/route and release binding; enumerate real router symbols and methods.
4. Correct the `09` Round 2 record per RV3-01, then record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close RV3-01…RV3-04.
