# Phase 2b — Organization and Department: Independent Review

| Item | Value |
|---|---|
| Review target | [Phase 2b requirements suite](01-business-goals.md) — `01`, `02`, `03`, `04`, `05`, `08`, `09` |
| Review type | Independent requirements and architecture-alignment review |
| Review date | 2026-12-05 (Asia/Shanghai) |
| Reviewer | WorkBuddy (independent review); requirements-review sign-off recorded 2026-12-05 in `09` |
| Baseline | [Authorization architecture V2.0](../../../architecture/authorization/authorization-architecture.md), [architecture review](../../../architecture/authorization/authorization-architecture-review.md), [delivery plan](../future-planning-backlog.md), [roadmap README](../README.md) |
| Code baseline | `origin/integration` at `c2adbd3` (#208); migration head `0084_authorization_grants`; local HEAD `39a2413` |
| Scope | Requirement quality, traceability, and deviation from the approved architecture / delivery plan. No code was changed and no tests were executed. |

> This document is an independent review of the phase suite. It is not test, development, or acceptance evidence, and does not replace [`09-requirements-review.md`](09-requirements-review.md) (the owner's requirements-review and disposition record) or the future `06`/`07` reports. Systemic findings CP-RV-01…CP-RV-10 shared by all four new phases are recorded in [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).
>
> **Independent review status (Round 3, 2026-12-05):** Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze. See [§10](#10-round-3-verification-2026-12-05-post-rv2-remediation) for the post-RV2 dispositions and new findings. Sections 1–8 are the preserved Round 1 record and §9 the Round 2 record; both are superseded as the current status by §10.
>
> **Requirements review decision (2026-12-05, recorded after this independent review):** **Requirements review passed — development authorized**, requirements review owner JackChow. The owner's decision in [`09` Requirements review sign-off record](09-requirements-review.md#requirements-review-sign-off-record-2026-12-05) closes the requirements-review / freeze gate and authorizes development to start; the independent "still not ready for implementation freeze" recommendation is resolved for that gate only, and its findings are carried into development rather than waived. Sections 1–10 are preserved unchanged as technical history; this sign-off is not an acceptance verdict, not test or acceptance evidence, and does not authorize production activation.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Seven P1 findings and five P2/P3 findings must be closed first.

The suite correctly starts from the architecture's premise that no organizational model exists, keeps ORGANIZATION/DEPARTMENT subjects behind a reviewed gate, and preserves USER/ROLE behavior. However, it never connects to the authorization mechanisms that actually exist: `resource_grants` hard-codes `subject_type IN ('USER','ROLE')`, a `tenant_authorization_revisions` table and per-run snapshot already exist, and the architecture requires revalidation on version change. "Monotonic tenant revision", "approved fail-closed freshness policy" and "nested scope" are placeholders. The design also omits the reporting-line model that both the architecture and the delivery plan require, and does not state whether department becomes an L3 data scope (which §8.1 does not sanction) or remains an L2 subject only.

Severity: **P1** = blocks implementation freeze, makes an acceptance criterion unverifiable, or weakens a security invariant. **P2** = must be closed before acceptance. **P3** = residual risk or documentation defect to record.

## 2. Confirmed alignments

- `01:9` / `03:9` "Existing records do not establish an authoritative organizational membership or reporting hierarchy" — consistent with architecture §3 ("No organization, department, membership, or reporting-line model exists"), architecture review §3, and ADR-022's rationale.
- `02:13` (FR-1) "namespaced external identifiers ... Reject cross-tenant references and hierarchy cycles" — consistent with architecture §8.1 (tenant is the deployment boundary) and delivery plan P2B-T01 ("tenant/external ID mapping ... conflict resolution").
- `02:19` (FR-2) idempotent ordered snapshots or deltas with source cursor, tombstones, monotonic revision, "A replayed update cannot resurrect a removed member" — consistent with delivery plan P2B-T02 ("idempotent inbound sync with monotonic revisions and stale-membership behavior") and the architecture's invalidation intent in §12.2.
- `02:25` (FR-3) "Enable ORGANIZATION/DEPARTMENT subjects only behind a reviewed gate after sync acceptance ... Existing USER/ROLE remains covered" — consistent with architecture §14 Phase 2b ("Only then enable ORGANIZATION/DEPARTMENT ACL subjects and data scopes. Reject those subjects before this phase"), §4.3, and ADR-022.
- `01:27` excludes "implicit reporting-line grants and general ABAC" — consistent with architecture §2.2 non-goal ("A new IAM ... organization-management system" for the first implementation), §4.1 ("The resource evaluator must not become a generic policy language"), and ADR-021.
- `02:37` (AC-3) "Department move removes old scope on the next read and replay" — consistent with delivery plan P2B-T03 ("Removed/moved membership invalidates subsequent reads and historical replay; stale or unknown identities deny").
- `01:13` correctly records that "Knowledge ACL extension depends on Phase 2", matching delivery plan §1's note that architecture 2b is a separate project but the ACL subject extension is not required for USER/ROLE ACL.
- Status headers state implementation and verification have not started; `06`/`07` are correctly absent. Cited `c2adbd3` exists on `origin/integration`.

## 3. Findings

### P2B-RV-01 — FR contracts, UT cases, IT cases and A gates are template placeholders [P1]

**Location:** `02-requirements.md:11-25`, `:35-37`; `04-test-plan.md:15-20`; `05-acceptance-plan.md:15-17`.

**Evidence:** All three FRs are single prose paragraphs with no trigger/input/output/failure rows or denial reason codes. All three UT rows are the identical "Run the `<X>` evaluator with a valid scoped input, then repeat with an unknown or crossed resource/principal and assert fail-closed behavior." All three IT rows and all three A gates are verbatim copies of the AC rows. This is the defect closed in Phase 0 RV-01/RV-02 and Phase 1 RV-01 (see CP-RV-02/CP-RV-03).

**Impact:** AC-2 "Duplicate and reordered events converge; a termination followed by an old update does not restore access; stale membership denies" cannot be reduced to an executable case: no event ordering fixture, no cursor value, no clock, no convergence assertion. `06` cannot record node IDs or actual outcomes.

**Required change:** Rewrite FRs as contracts with named fields and reason codes; rewrite UT/IT/A rows with input tuples, fixture state, invocation point and exact assertion.

**Verification:** No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and observable assertion.

### P2B-RV-02 — "Monotonic tenant revision" and "approved fail-closed freshness policy" are undefined placeholders [P1]

**Location:** `02-requirements.md:19` (FR-2), `:36` (AC-2); `03-technical-design.md:29`; `08-implementation-breakdown.md:13` (T2).

**Evidence:** FR-2 requires a "monotonic tenant revision" and says "source failure follows an approved fail-closed freshness policy", but the suite never defines the revision store, the freshness bound, the clock, or the failure behavior. **Code check:** `0084_authorization_grants.py:13-23` already creates `tenant_authorization_revisions`, `repository.py:140-173` and `:246-274` already bump that revision on grant create/expire/revoke, and `0084:72-80` installs triggers on `enterprise_users.role/enabled` and `agents.published_version`. Architecture §10.3 requires "Before each Tool call, revalidate when the relevant version has changed"; §12.2 requires invalidating the version/cache on relevant changes. The suite neither references the existing mechanism nor says whether membership revision is the same revision used by the per-run snapshot.

**Impact:** Two implementations can satisfy "monotonic tenant revision" while disagreeing on whether a moved/terminated member invalidates an in-flight run. AC-2's "stale membership denies" has no measurable threshold.

**Required change:** State whether the membership sync reuses `tenant_authorization_revisions` or a separate revision; define the freshness bound, the stale-state marker, the revalidation point (per protected decision and before each Tool call per §10.3), and the cache keys per §12.2. Make the "approved" policy a named decision with an owner.

**Verification:** AC-2/IT-02 assert a concrete clock/cursor value and a version comparison against the run snapshot.

### P2B-RV-03 — ADR-022 subject rejection and the existing `resource_grants` CHECK constraints are not carried into the design [P1]

**Location:** `02-requirements.md:25` (FR-3); `03-technical-design.md:19-21`, `:27`, `:29`; `08-implementation-breakdown.md:14` (T3).

**Evidence:** Architecture §4.3: "Initial subject types are ROLE and USER only. ORGANIZATION and DEPARTMENT are not accepted until the corresponding identity and membership models exist. **Configuration APIs must reject unsupported subject types rather than storing ineffective grants.**" §6.2: "Check constraints restrict `subject_type` ... reject ORGANIZATION and DEPARTMENT at the API boundary." ADR-022: "ORGANIZATION and DEPARTMENT are rejected until the organization/membership model and synchronization exist." The suite says only "Enable ... behind a reviewed gate after sync acceptance" and does not describe (a) the API-level rejection contract that must exist *before* this phase, (b) the schema change needed to relax `0084_authorization_grants.py:30` (`CHECK (subject_type IN ('USER','ROLE'))`), or (c) how the Knowledge-owned ACL store of Phase 2 validates subject references (architecture §9.3 "Validate subject references before accepting a grant. Unsupported subject types must fail validation").

**Impact:** An implementer could store ORGANIZATION/DEPARTMENT grants that the grant evaluator silently ignores — the "dead configuration / false security expectation" failure mode ADR-022 exists to prevent — or could relax the CHECK constraint without an API-rejection case.

**Required change:** Add an FR and negative case for pre-enablement rejection of unsupported subjects at both the grant API and the Knowledge ACL API; name the migration that extends the CHECK and the unique index; state the exact gate state that permits the new subjects.

**Verification:** A pre-gate grant creation with `subject_type = 'DEPARTMENT'` is rejected with a named reason code; post-gate creation is accepted only after sync acceptance.

### P2B-RV-04 — "Nested scope" is ambiguous about L3 data scope; reporting relationships are missing [P1]

**Location:** `01-business-goals.md:25`, `:27`; `02-requirements.md:13` (FR-1); `03-technical-design.md:11`, `:29`.

**Evidence:** `01:25` says "Separate organizational membership from IAM admin and reporting authority. **Define nested scope** and the treatment of unavailable or stale source data before adding subject types." Architecture §8.1: "The initial data scope is limited to the current user, current business, and current workspace ... Do not imply that organization, department, team, or reporting-line scopes exist." §8.2 keeps row-level scope in handler predicates. Nothing in the suite states that ORGANIZATION/DEPARTMENT are **L2 subjects only** and not new L3 row-level scopes; "nested scope" reads as a data-scope extension. Separately, architecture §14 Phase 2b requires building "organization, department, membership, **and reporting-line data models**", and delivery plan P2B-T01 requires "membership, **reporting relationships**, deletes and conflict resolution" and P2B-T03 "distinguish department membership from inherited management authority". FR-1 lists "hierarchy, membership validity, deletions and conflicting source behavior" but not reporting relationships; `01:27` excludes only "implicit reporting-line grants".

**Impact:** The suite could be read as introducing department-scoped row filtering, a significant change to the approved L0–L3 model; and it omits a data model the architecture explicitly requires, while still excluding the grants that would use it.

**Required change:** State explicitly that department/organization are L2 subjects only, that L3 remains user/business/workspace via handler predicates, and that hierarchy means organizational parent/child, not data scope. Add reporting relationships to FR-1 with an AC distinguishing membership from inherited management authority.

**Verification:** `01`/`02`/`03` contain the L2-only statement; AC covers a reporting-line assertion that does not grant document access.

### P2B-RV-05 — No revalidation, cache-invalidation or mode matrix [P1]

**Location:** `02-requirements.md:29` (cross-cutting); `03-technical-design.md:27`; `04-test-plan.md:21` (CM-01); `05-acceptance-plan.md:22` (C2).

**Evidence:** Cross-cutting says only "Review exact knobs and defaults before implementation; new protected paths stay closed until explicitly enabled." Architecture §10.3 requires revalidation before each Tool call when the relevant version has changed and defines the lifecycle cases to test (resume after worker restart, multiple tabs, concurrent runs, role/permission changes, resource disablement, grant revocation, document ACL revocation, policy version change). §12.2 requires cache keys to include tenant, user, role/permission version, assistant/config version, resource, action, scope hash and policy version, and invalidation on relevant changes. §6.3 requires `off`/`shadow`/`enforce`. None of these appear; CM-01 covers only flag rollback.

**Impact:** A removed member could keep access through a cached decision or an unchanged run snapshot — the exact failure AC-3 claims to prevent.

**Required change:** Add a mode matrix, a membership-version revalidation contract, cache-key/invalidation rules, and cases for worker restart, concurrent runs, stale snapshot and policy version change.

**Verification:** IT cases assert a moved member is denied on the next Tool call after the version bump, with the version source named.

### P2B-RV-06 — Decision-record assertions and evaluation-boundary denial cases are incomplete [P1]

**Location:** `04-test-plan.md:22` (CM-02); `05-acceptance-plan.md:23` (C3); `02-requirements.md:25` (FR-3), `:37` (AC-3).

**Evidence:** CM-02 checks only "Scope, reason, correlation and timestamp ... secrets and protected payloads are absent" (CP-RV-06). Architecture §12.1 requires principal, resource, action, ALLOW/DENY, reason code, matched grant IDs, policy/config version, latency and cache-hit. Verified: `authorization/ledger.py` hard-codes `matched_grant_ids: []`. AC-3 says "Unverified subjects, tenant mismatch and expired membership yield no document" but there is no case asserting a **named denial reason code** at the evaluator boundary, and no case proving the deny happens before handler/retrieval execution.

**Required change:** Assert all §12.1 fields in CM-02; add an evaluator-boundary case with a named reason code and a "no handler execution" assertion.

**Verification:** A sampled deny row contains every §12.1 field; the deny is recorded without a document read.

### P2B-RV-07 — `09` is an unchecked agenda and T0's gate is circular [P1]

**Location:** `09-requirements-review.md:1`, `:3`, `:13-16`; `08-implementation-breakdown.md:11` (T0); `../README.md:30`.

**Evidence:** `09` is titled "Phase 2B Organization Department — Requirements review agenda", status "Pending owner review. No verdict or approval has been recorded", with four unchecked boxes and no findings, closure criteria or sign-off (CP-RV-01). README says "Phase-specific findings and closure criteria are tracked in each phase's `09-requirements-review.md`" and its Review guidance covers only Phase 0/1 (CP-RV-08). T0's gate is "Requirements review" — a verdict that does not exist — so the first task cannot be closed.

**Required change:** Record the owner verdict, unresolved findings and integration revision in `09`; replace the circular T0 gate with a named review artifact; extend README review guidance to phases 2–4.

**Verification:** `09` carries a signed verdict; T0 cites it; README guidance lists all phases.

### P2B-RV-08 — Proposed identity store and sync service have no schema or identifier grammar [P2]

**Location:** `03-technical-design.md:19-21`, `:29`; `02-requirements.md:13`, `:19`.

**Evidence:** `03` lists `proposed organization membership store` and `proposed source adapter and sync service`, then says "Model organization, department, hierarchy and membership edges with tenant-local external-ID uniqueness and validity windows." No table/column definition, no external-ID namespacing grammar, no conflict-resolution precedence, no tombstone retention, no deletion semantics, no source-cursor storage, no migration number. Requirement-lifecycle skill requires `03` to land on concrete file paths **and migration numbers**; current head `0084_authorization_grants` is not named. Delivery plan P2B-T01/T02 require an identity owner approving "sync and ambiguous-data rules" and "reordered input, department move, termination, retries, outage and cross-tenant source IDs".

**Required change:** Define the schema, identifier grammar, cursor/tombstone storage, conflict precedence and the Alembic revision chain; name the authoritative source and identity owner.

**Verification:** `03` contains a concrete model; the migration chain is checked against head `0084`.

### P2B-RV-09 — Reality register and code seams lack evidence [P2]

**Location:** `08-implementation-breakdown.md:18-22` (R1–R3); `03-technical-design.md:15`, `:19-21`.

**Evidence:** R1–R3 are verbatim copies of `01:9`, `:25`, `:27` (CP-RV-07). `platform_services/identity` actually resolves to `core_platform/platform_services/identity`; `knowledge/acl.py` is correctly marked as a Phase 2 dependency but does not exist yet. No exact `module:function`, reviewer or disposition.

**Required change:** Convert R1–R3 to doc-vs-reality adjudications with exact paths and a named reviewer.

**Verification:** Each R row cites a verified code path and a recorded disposition.

### P2B-RV-10 — Cross-tenant isolation is asserted but not constructed as a fixture [P2]

**Location:** `02-requirements.md:35` (AC-1); `04-test-plan.md:9`, `:16`, `:22`; `05-acceptance-plan.md:21` (C1).

**Evidence:** AC-1 requires "Two tenants reuse an external ID without aliasing", but `04:9` only says "Use synthetic tenants" generically; P2B-IT-01 is a copy of AC-1 with no fixture definition; CM-02 does not assert tenant isolation in audit records. Architecture §15 requires "Cross-tenant, cross-business, and cross-workspace calls are denied"; Phase 0 RV-06 required a two-tenant/two-workspace fixture with a "no handler execution" assertion.

**Required change:** Define a named two-tenant fixture with identical external IDs and assert no cross-tenant resolution, no document read and no audit leak.

**Verification:** IT-01 records the fixture IDs and the negative assertion on both tenants.

### P2B-RV-11 — Traceability gaps and independent-vs-dependent sequencing ambiguity [P2]

**Location:** `04-test-plan.md:21-22` (CM rows); `08-implementation-breakdown.md:11-14`; `01-business-goals.md:13`; `../future-planning-backlog.md` §1.

**Evidence:** CM-01/CM-02 trace only to "03 rollback" / "02 cross-cutting"; UT rows trace only to FR. `01:13` says "Knowledge ACL extension depends on Phase 2", while delivery plan §1 labels 2b "Independent" and §3 says "Extend Knowledge ACL subjects and live evaluation only after T02 is proven". The suite does not distinguish the independent identity project (no Phase 2 dependency) from the Phase-2-dependent ACL extension, and `08` T3's gate is simply "T2".

**Required change:** Link CM cases to FR/AC; split the entry conditions into "identity project independent" and "ACL subject extension requires Phase 2 acceptance + T02 proof"; make T3's gate explicit.

**Verification:** `01`/`08` state both dependencies separately; every case row has FR/AC trace.

### P2B-RV-12 — Grammar, title and sign-off copy defects [P3]

**Location:** `02-requirements.md:11` ("As a identity owner"); `09-requirements-review.md:1` ("Phase 2B Organization Department"); `03-technical-design.md:33`.

**Evidence:** "As a identity owner" is ungrammatical; `09` uses "Phase 2B" while architecture/README use "Phase 2b"; `03:33` "Required design sign-off" is a verbatim copy of `01:13` and omits the decisions listed in `09:9` (authoritative directory, identity owner, hierarchy semantics, failure freshness, removals).

**Required change:** Fix grammar and casing; replace `03` sign-off with the four named decisions.

**Verification:** Titles follow the numbered convention; sign-off lists phase-specific decisions.

## 4. Deviation analysis

| ID | Baseline requirement | Suite statement | Assessment |
|---|---|---|---|
| D-01 | Architecture §14 Phase 2b: build "organization, department, membership, **and reporting-line data models**"; delivery plan P2B-T01 "reporting relationships" | FR-1 covers hierarchy/membership only; `01:27` excludes "implicit reporting-line grants" | **Deviation** — required data model omitted |
| D-02 | Architecture §4.3 / §6.2 / ADR-022: reject ORGANIZATION/DEPARTMENT at the API boundary before the model exists | FR-3 "reviewed gate after sync acceptance" only | **Deviation** — no pre-gate rejection contract or case |
| D-03 | `0084_authorization_grants.py:30` `CHECK (subject_type IN ('USER','ROLE'))`; §9.3 requires subject validation in the Knowledge ACL store | No schema/validation change described | **Gap** — enabling the new subjects is not implementable as drafted |
| D-04 | Architecture §8.1/§8.2: data scope = user/business/workspace via handler predicates; no org/dept row-level scope | `01:25` "Define nested scope" | **Deviation risk** — must state L2-subject-only |
| D-05 | Architecture §10.3 revalidation on version change; §12.2 cache keys/invalidation | Generic "existing accepted Phase 0/1 boundaries remain applicable" | **Deviation** |
| D-06 | Architecture §6.3 `off`/`shadow`/`enforce` with shadow comparison | Generic "review exact knobs and defaults" | **Deviation** (CP-RV-05) |
| D-07 | Architecture §12.1 full decision-record fields | CM-02 checks four fields | **Deviation** (CP-RV-06) |
| D-08 | Existing `tenant_authorization_revisions` / `repository.py` revision mechanism and per-run snapshot | "monotonic tenant revision" undefined | **Deviation** — architecture/code reality not reconciled |
| D-09 | Delivery plan §1 2b "Independent" identity project vs §3 "only after T02" ACL extension | `01:13` single "depends on Phase 2" | **Ambiguity** — two different dependencies conflated |
| D-10 | Requirement-lifecycle skill: concrete paths and migration numbers in `03` | Proposed modules with no schema and no head `0084` reference | **Deviation** (CP-RV-04) |
| D-11 | Phase 0/1 accepted review gates: concrete FR contracts and executable UT/IT/CM/A cases | Prose FRs, identical UT placeholders, verbatim IT/A copies | **Regression** (CP-RV-02/03) |

## 5. Systemic findings

CP-RV-01 through CP-RV-10 apply to this suite in full; see [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). Phase-specific additions: the `09` agenda's "Name the authoritative directory and identity owner, approve hierarchy semantics, failure freshness, and removals" is the correct set of open decisions, but none of them is reflected as a resolved contract in `01`–`05` or `08`.

## 6. Remediation order

1. **P2B-RV-03 / P2B-RV-04**: state the pre-gate subject-rejection contract, the CHECK/unique-index migration, and the L2-subject-only clarification; add reporting relationships.
2. **P2B-RV-02 / P2B-RV-05**: reconcile with `tenant_authorization_revisions` and the per-run snapshot; add freshness bound, revalidation, cache invalidation and the mode matrix.
3. **P2B-RV-01 / CP-RV-02/03**: rewrite FR contracts and derive executable UT/IT/A cases.
4. **P2B-RV-06**: full decision-record assertion and evaluator-boundary deny case.
5. **P2B-RV-07 / P2B-RV-11**: record the owner verdict in `09`, fix the circular T0 gate, split the two dependencies, fix traceability.
6. **P2B-RV-08 / P2B-RV-09 / P2B-RV-10 / P2B-RV-12**: schema/grammar, reality register, two-tenant fixture, grammar and sign-off.
7. Record the integration revision used for implementation in `09`.

## 7. Re-review checklist

- [ ] Pre-gate ORGANIZATION/DEPARTMENT rejection has an FR, API case and named reason code; the `0084` CHECK change is planned.
- [ ] L2-subject-only statement and reporting-relationship model are present; no new L3 scope is implied.
- [ ] Membership revision, freshness bound, per-run revalidation and cache keys are defined against the existing mechanism.
- [ ] Mode matrix, shadow parity and cutover gate exist.
- [ ] No FR/UT/IT/A row is a verbatim copy of another row's expected value; each has a concrete input and assertion.
- [ ] CM-02 asserts all §12.1 fields; a deny is proven before handler execution.
- [ ] Two-tenant fixture with identical external IDs asserts no aliasing, no read and no audit leak.
- [ ] `09` carries a signed verdict; T0 cites it; README review guidance covers phases 2–4.
- [ ] `08` R rows contain exact `module:function`, reviewer and disposition; `03` names the migration chain.

## 8. Status note

Round 1 (sections 1–8) did not change the phase suite. After remediation, [`09-requirements-review.md`](09-requirements-review.md) now records an independent "not ready for implementation freeze" verdict, a finding-by-finding disposition table and an owner signature block that is still pending. Test and acceptance results belong in `06` and `07` after execution. Stage acceptance does not authorize production activation. Section 9 records the Round 2 verification of the revised suite.

## 9. Round 2 verification (2026-12-05, post-remediation)

> **Scope.** Re-review of the revised `01`–`05`, `08`, `09`, the [shared decision contract](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 are the unchanged Round 1 record; this section records dispositions only. No code was changed and no tests were executed. Verified baseline is still `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Cross-phase findings RV2-01…RV2-05 are recorded in [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

### 9.1 Round 2 verdict

**Materially improved; still not ready for implementation freeze.** Eight of twelve Round 1 findings are closed and four are partially closed; none is open or regressed. All eleven deviation entries are dispositioned. The suite now states the L2-subject-only rule and reporting edges explicitly, connects membership sync to the existing `tenant_authorization_revisions` mechanism, defines a freshness bound with a fixture clock, describes the pre-gate rejection contract on both the grant API and the Knowledge ACL API, and separates the independent identity project from the Phase-2-dependent ACL activation.

Freeze remains blocked by the owner decisions the suite now names itself (authoritative source and identity owner, freshness/quarantine policy, subject activation and dependent migration), the unsigned `09` verdict, and the five cross-phase findings RV2-01…RV2-05.

### 9.2 Finding disposition

Status legend as in [§9.2 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

| Finding | Round 2 status | Verification evidence |
|---|---|---|
| P2B-RV-01 | Partially closed | `02:10-38` FRs now carry Trigger / Trusted inputs / Output and state / Denial and audit / Trace; `04:16-23` UT/IT/CM rows have concrete fixtures, cursor values and assertions; `05:16-18` A gates are distinct pass criteria. Residual: all three AC (`02:54-56`) and US (`02:42-44`) rows verbatim-copy the FR "Output and state" cell — RV2-03. |
| P2B-RV-02 | Closed (owner policy still correctly open) | `03:26` — "Update the shared tenant authorization revision in the membership transaction", source checkpoints tracked separately, opaque external IDs, cursor/tombstone/conflict precedence, 60-second fixture clock and `MEMBERSHIP_STALE`; `02:26` "require live membership revision on each protected decision and before Tool calls"; `04:19` IT-02 injects a clock beyond the bound. `09:10` and `03:32` still require the owner to approve source, freshness duration and stale policy. |
| P2B-RV-03 | Closed | FR-3 `02:36` "Both APIs reject organizational types until their supported path is enabled"; `03:28` "The `0084` generic Tool grant CHECK stays USER/ROLE unless an independently approved expansion explicitly migrates it", with a separate follow-on migration for Knowledge ACL subject constraints and active uniqueness; `04:20` UT-03 and `04:21` IT-03 POST `ORGANIZATION`/`DEPARTMENT` to both APIs with the gate off and assert no rows. |
| P2B-RV-04 | Partially closed | FR-1 `02:16` "Organization/department are L2 subjects only; handlers still enforce user/business/workspace L3", with a separate `reporting manager ID` and "separate hierarchy, membership and reporting edges"; `03:28` "L2 may use verified memberships only in independently enabled Knowledge ACL; L3 stays existing user/business/workspace predicates"; `04:17` IT-01 asserts a reporting-only edge grants no membership. Residual: `01:26` still says "Define nested scope" without the qualifier — see P2B-RV2-01. |
| P2B-RV-05 | Closed | `02:26` live membership revision per protected decision and before Tool calls; `03:26` revision bumped inside the membership transaction; `03:36` shared decision contract; `04:19` IT-02 covers worker restart, resumed Runs, changed policy revisions, clock overflow, "no handler call" and current revision recording; `04:22` CM-01 covers each mode with stale revision and ledger faults. |
| P2B-RV-06 | Closed | `04:23` CM-02 validates every field of the shared decision contract with actual matched IDs; FR-3 `02:37` "audit deny and no handler execution"; `04:20` UT-03 distinct reason codes; `04:19` IT-02 "no handler call". |
| P2B-RV-07 | Partially closed | `09` now carries an independent verdict, a 12-row disposition table, closure criteria and an owner signature block; `08:12` T0 gate is "[09 signed freeze verdict](09-requirements-review.md), pending". Residual: the signature, date and implementation SHA are still "Pending", so T0 cannot close. |
| P2B-RV-08 | Closed | `03:26` — proposed `0085_organization_memberships`, unique `(tenant, source_namespace, external_id)`, opaque UTF-8 external IDs capped at 128 bytes, `(tenant, source, stream)` cursor, `observed_at`, health, tombstone, "authoritative higher cursor wins", idempotent duplicates, equal-cursor conflicts quarantine the stream, and a named fallback to the then-current head. RV2-01 records the `0085` collision. |
| P2B-RV-09 | Partially closed | `08:21-23` R1–R3 now cite exact `module:function` seams, observed behavior, adjudication and a reviewer column; all three symbols were verified against the code (`platform_services/identity/access.py::principal`, `authorization/repository.py::GrantRepository.evaluate`, `agent_runtime/worker.py::RuntimeWorker`). Residual: the reviewer is "WorkBuddy baseline; owner disposition pending" (RV2-05) and `03:20-22` seams are still short paths. |
| P2B-RV-10 | Closed | `04:16` UT-01 "Resolve tenant A and B external department dept-01; assert different canonical UUIDs, and reject A→B parent and manager edges"; `04:17` IT-01 "Build ORG-ISO-01 with A/B identical external IDs … Assert no B document or audit visible to A and no membership from reporting"; `09:23` cites the ORG-ISO-01 fixture. |
| P2B-RV-11 | Closed | All `04` rows trace FR/AC; `08:15` T3 gate is "T2 sync proof, accepted Phase 2 and separate Knowledge subject activation"; `03:32` "Identity sync can ship independently; ACL activation depends on accepted Phase 2 plus proven T02 sync"; `01:14` entry conditions name the separate identity project approval. |
| P2B-RV-12 | Closed | User stories replaced by "User outcomes" (no "As a identity owner" defect); `09` title follows the numbered convention; `03:30-32` "Decisions required before implementation" lists source/owner, ID/hierarchy/reporting, freshness/quarantine and ACL activation scope. |

### 9.3 Deviation status

| D-ID | Round 1 assessment | Round 2 status |
|---|---|---|
| D-01 | Deviation — reporting-line data model omitted | Closed — FR-1 `reporting manager ID` + "separate hierarchy, membership and reporting edges"; `03:26`; IT-01 reporting-only edge |
| D-02 | Deviation — no pre-gate rejection contract | Closed — FR-3 both APIs; IT-03 negative case with gate off |
| D-03 | Gap — `0084` CHECK / §9.3 subject validation | Closed — `03:28` separate follow-on migration, `0084` CHECK kept, both APIs default-reject |
| D-04 | Deviation risk — "nested scope" implied L3 | Partially closed — `02:16`/`03:28` explicitly L2-only; `01:26` wording residual (P2B-RV2-01) |
| D-05 | Deviation — §10.3 revalidation / §12.2 cache | Closed — `02:26`, `03:26`, IT-02 |
| D-06 | Deviation — no mode matrix | Closed — shared decision contract + CM-01 (RV2-04 caveat) |
| D-07 | Deviation — decision-record fields | Closed — shared contract + CM-02 |
| D-08 | Deviation — existing revision mechanism not reconciled | Closed — `03:26` shared `tenant_authorization_revisions` bumped in the membership transaction |
| D-09 | Ambiguity — two dependencies conflated | Closed — `03:32`, `08:15`, `01:14` |
| D-10 | Deviation — no schema / migration number | Closed — `03:26` concrete model and `0085` proposal (RV2-01 collision) |
| D-11 | Regression — prose FRs / placeholder cases | Closed — structured FRs, concrete UT/IT/CM, distinct A gates (RV2-03 residual) |

### 9.4 New findings in Round 2

Cross-phase findings **RV2-01…RV2-05** apply in full; see [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). RV2-01 (`0085` collision), RV2-02 (verbatim "Modes" paragraph), RV2-03 (AC/US mirror FR output), RV2-04 (unapproved shared contract) and RV2-05 (residual placeholders / non-named reviewers) are all present in this suite.

| ID | Severity | Finding | Required change |
|---|---|---|---|
| P2B-RV2-01 | P3 | `01:26` retains "Define nested scope and the treatment of unavailable or stale source data" without the L2-only qualifier that `02:16` and `03:28` now provide. A reader of `01` alone can still interpret it as a new L3 row-level data scope, which architecture §8.1 does not sanction. | Add "organization/department are L2 subjects only; L3 remains user/business/workspace" to `01:26`, or replace "nested scope" with "organizational parent/child hierarchy". |

### 9.5 Re-review checklist (Round 2)

- [x] Pre-gate `ORGANIZATION`/`DEPARTMENT` rejection has an FR, two API cases and named reason codes; the `0084` CHECK change is explicitly planned as a separate follow-on migration.
- [x] L2-subject-only statement and reporting-relationship model are present; no new L3 scope is implied in `02`/`03`.
- [x] Membership revision, freshness bound, per-run revalidation and cache keys are defined against the existing `tenant_authorization_revisions` mechanism.
- [x] Mode matrix, shadow parity and cutover gate exist (shared decision contract + CM-01).
- [x] No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and assertion.
- [x] CM-02 asserts the full §12.1 field set; a deny is proven before handler execution.
- [x] The ORG-ISO-01 two-tenant fixture with identical external IDs asserts no aliasing, no read and no audit leak.
- [ ] `09` carries a signed verdict; T0 cites it; README "Review guidance" covers phases 2–4.
- [x] `08` R rows contain exact `module:function` and adjudication; `03` names the migration chain.
- [ ] `01:26` wording is aligned; RV2-01…RV2-05 are closed.

### 9.6 Remaining owner decisions before freeze

1. Approve the authoritative synchronization source, identity owner and opaque-ID/hierarchy/reporting choices.
2. Approve the freshness duration, stale/quarantine policy and the ACL subject activation scope.
3. Approve the separate follow-on migration for Knowledge ACL subject constraints (keep the `0084` Tool-grant CHECK unchanged).
4. Record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close RV2-01…RV2-05 and P2B-RV2-01.

## 10. Round 3 verification (2026-12-05, post-RV2 remediation)

> **Scope.** Re-review of the second remediation: the revised `01`–`05`, `08`, `09`, the new [migration allocation register](../migration-allocation-register.md), the revised [shared decision profile](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 (Round 1) and §9 (Round 2) are preserved unchanged. No code was changed and no tests were executed. Verified baseline remains `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Architecture §4.4 action table and every cited `module:function` symbol were checked against the codebase.

### 10.1 Round 3 verdict

**Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.** Seven of the nine applicable Round 2 / phase-specific findings are closed and two are partially closed; none regressed. The `01:26` L2-only wording is fixed, the `0085` claim is replaced by work key `M-ORG-IDENTITY`, and the mode table is lane-specific. Freeze remains blocked by unsigned `09`, unapproved identity source/freshness/subject-activation decisions and the RV3 series.

### 10.2 Round 2 finding disposition

Status legend: **Closed** — the Round 2 verification criterion is now met; **Partially closed** — substantive remediation with a named residual; **Open** / **Regressed** — no material change or a reintroduced defect.

| Finding | Round 3 status | Verification evidence |
|---|---|---|
| RV2-01 | Closed | All four `03`s now cite work keys `M-KNOWLEDGE-ACL`, `M-ORG-IDENTITY`, `M-RESOURCE-TYPES` and `M-DECISION-INDEX` from the new [migration allocation register](../migration-allocation-register.md), each with a "Migration allocation" section stating "Proposed identifiers are work keys and cannot be used as Alembic revision IDs". `0085` occurs zero times in any `03`. The register is explicitly "Unallocated; maintainer approval pending" and defines the allocate-before-file procedure (refresh integration, verify `alembic heads`, record unique revision/parent/branch/date). |
| RV2-02 | Closed | "Modes, audit and invalidation" is now a per-lane `off`/`shadow`/`enforce` table in each `03`; the four paragraphs are byte-different (1019 / 837 / 962 / 898 chars). Phase 2 has KB/Document, retrieval/replay and Knowledge Tool lanes; Phase 2b directory and Knowledge-subject lanes; Phase 3 Skill, Metric/App-Tab and Profile lanes; Phase 4 explorer, bulk and emergency lanes. The Phase-4-specific "neither dispatches a Tool" clause is gone. |
| RV2-03 | Closed | 0 of 17 AC rows now match the corresponding FR "Output and state" cell; ACs are named fixtures with expected values (ACL-EMPTY, ACL-RANK, ACL-REVOKE, SKILL-VERSION, METRIC-DIFF, TAB-RELEASE, PROFILE-TOOL and equivalents). US rows are user-visible outcomes. All 17 `05` A gates are also distinct from AC text (verbatim-copy count 0). |
| RV2-04 | Partially closed | The [shared decision profile](../shared-decision-contract.md) remains "Draft application profile; owner approval pending" with "Proposed document owner: JackChow, to confirm. Approval date: pending", but now declares "Architecture is authoritative"; backlog §6 says "Use the draft shared profile for traceability" instead of letting a draft govern freeze; all four `02`/`04`/`05`/`09` reference it as "draft evidence guidance under the architecture baseline". Owner and approval date remain open — see RV3-02. |
| RV2-05 | Partially closed | The `02` cross-cutting placeholder ("Review exact knobs and defaults") is replaced by a shared-contract reference, though the resulting paragraph is still byte-identical in all four phases (RV3-04). [Content entry-point inventory](../phase-2-knowledge-acl/content-entrypoint-inventory.md) names "JackChow (proposed reviewer)" on all nine rows; all four `08` reality registers name "JackChow (proposed document disposition owner; signature pending)"; the [library disposition](../phase-2-knowledge-acl/library-enrollment-disposition.md) names a proposed production inventory owner. Residual: `content-entrypoint-inventory.md:17` still says "downstream caller binding must be proved", and every reviewer is "proposed / signature pending" rather than an approved owner. |
| P2B-RV2-01 | Closed | `01:26` now reads "Define organizational parent/child hierarchy and stale source behavior. Organization and department are L2 subjects only; L3 remains user/business/workspace." The unqualified "nested scope" wording is gone. |

### 10.3 New findings in Round 3 (RV3)

Cross-phase findings **RV3-01…RV3-04** apply in full; see [§10.3 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). RV3-01 explicitly covers this phase's retroactively renamed `M-ORG-IDENTITY` evidence row; RV3-03 covers the `knowledge/acl.py` wording mismatch with Phase 2.


### 10.4 Re-review checklist (Round 3)

- [x] `01` states L2-only subjects and keeps L3 as user/business/workspace.
- [x] `03` cites work key `M-ORG-IDENTITY` with a separate follow-on subject-expansion entry; `0085` is gone.
- [x] Lane-specific `off`/`shadow`/`enforce` table covers directory sync and Knowledge subjects.
- [x] ACs and A gates are observable named fixtures; ORG-ISO-01 isolation case retained.
- [x] Reality-register reviewers are named (proposed, signature pending).
- [ ] `knowledge/acl.py` wording aligned with Phase 2 as a proposed future dependency (RV3-03).
- [ ] Owner approves authoritative source, identity owner, freshness/quarantine policy and subject activation scope.
- [ ] `09` owner verdict, reviewer, date and implementation SHA are recorded; T0 cites a signed verdict.
- [ ] RV3-01…RV3-04 are closed.

### 10.5 Remaining owner decisions before freeze

1. Approve the authoritative synchronization source, identity owner and opaque-ID/hierarchy/reporting choices.
2. Approve the freshness duration, stale/quarantine policy and the ACL subject activation scope.
3. Approve the separate follow-on migration for Knowledge ACL subject constraints (keep the `0084` Tool-grant CHECK unchanged).
4. Record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close RV3-01…RV3-04.
