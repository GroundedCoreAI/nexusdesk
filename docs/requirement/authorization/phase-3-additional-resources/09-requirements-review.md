# Phase 3 — Additional resource types: Requirements review

> Independent verdict (Round 1, 2026-12-05): Not ready for implementation freeze.
> Prior verdict (Round 2 verification, 2026-12-05): **Materially improved in every Round 1 dimension except one; a new P1 architecture deviation was introduced. Still not ready for implementation freeze.**
> Independent verdict (Round 3 verification, 2026-12-05): **Round 2 findings substantially closed, including the P1 architecture deviation; ready for owner review, still not ready for implementation freeze.**
> Requirements review decision (2026-12-05): **Requirements review passed — development authorized.** Requirements review owner: JackChow. This owner decision closes the requirements-review / freeze gate and authorizes development to start; it is not an acceptance verdict, and open findings are carried into development rather than waived; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05).
> Remediation draft: 2026-12-05. Owner review conclusion and signature recorded 2026-12-05.
> Verified baseline: integration `c2adbd3`; Alembic head `0084_authorization_grants`.
> Source: [Independent review](10-independent-review.md); Round 2 record in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation), Round 3 record in [§10](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation).

## Disposition and freeze gate

The Round 1 independent review is preserved unchanged in [§§1–8 of the independent review](10-independent-review.md). A Round 2 verification of the revised `01`–`05`, `08`, `09`, the new slice-readiness records, the shared decision contract, README and delivery plan was recorded on 2026-12-05 in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation); no code was changed and no tests were executed. T0 requires an owner review record here with decision, reviewer/date, verified integration SHA and explicit dispositions. Remaining owner decisions: P3-RV-02/03/07/11/12 (separate approvals and readiness evidence), the Metric production threshold and complementary-query policy, and the §4.4 action set.

## Round 1 finding disposition (updated with Round 2 verification status)

Status legend: **Closed** — the independent Round 2 verification criterion is met; **Partially closed** — substantive remediation with a named residual. Every row still requires owner sign-off; these statuses are neither approval nor test/acceptance evidence.

| Finding | Remediation evidence | Round 2 status |
|---|---|---|
| P3-RV-01 | 02/04/05 executable contracts | Partially closed — all four AC/US rows verbatim-copy the FR "Output and state" cell (RV2-03) |
| P3-RV-02 | FR-1 query-only and slice readiness | Closed — G1/FR-1/`03:33`/`05:16` and delivery plan §4 all state one query-only boundary |
| P3-RV-03 | Separate 06/07 partitions | Closed — `slice-readiness.md` per-slice partitions, A1–A4 verdicts, T1–T4 per-slice gates |
| P3-RV-04 | 03 exact key grammar and migration plan | Partially closed — key grammar and allocation are planned; Round 2 draft now matches architecture §4.4. Owner re-review pending |
| P3-RV-05 | Skill inventory and IT-01 | Closed — four entry points with exact symbols, zero upstream calls, enumerating contract test |
| P3-RV-06 | FR-4 derived view without L2 grants | Closed — Profile is a derived view; IT-04/A4 assert no Tool handler call or grant rows |
| P3-RV-07 | Metric disclosure artifact and IT-02 | Closed — k=5 fixture, catalog keys, group 4 suppressed / group 5 released; production threshold still an owner decision |
| P3-RV-08 | Shared mode and version contracts | Closed — revision/version invalidation, `03:29`, CM-01/CM-02 |
| P3-RV-09 | README and 09 freeze record | Partially closed — basis/dates/roadmap refreshed; signature/SHA "Pending", "Review guidance" still Phase 0/1 only |
| P3-RV-10 | 08 reality register | Partially closed — exact `module:function` seams verified; `03:20-23` frontend seam and non-named reviewers (RV2-05) |
| P3-RV-11 | slice-readiness artifact | Closed — "No slice is activated", per-slice readiness and gates |
| P3-RV-12 | Application/Tab route contract | Closed — server-owned `(method, route template)` inventory, stable keys, IT-03 |
| P3-RV-13 | 01/09 naming | Closed — "User outcomes" naming, numbered `09` title |

Cross-phase CP-RV-01–10 were addressed through the verdict, structured contracts, distinct tests and acceptance checks, the shared decision contract, evidence register and refreshed roadmap. Round 2 found that the copied-case defect reappears at the AC/US layer as **RV2-03**, and recorded four further cross-phase defects **RV2-01/02/04/05** plus the phase-blocking **P3-RV2-01 [P1]** (see [§9.4](10-independent-review.md)). No finding that requires approval is marked closed.

## Round 2 verification results (2026-12-05)

- **Verdict:** Materially improved in every Round 1 dimension except one; a new P1 architecture deviation was introduced. Still not ready for implementation freeze.
- **Round 1 findings:** 9 closed / 4 partially closed of 13; none open or regressed.
- **Deviation entries:** 11 of D-01…D-12 closed; **D-05 not closed** — the action names were defined but with the wrong values (P3-RV2-01).
- **New findings:** **P3-RV2-01 [P1]** — `03:27` defines `INVOKE` (Skill/Metric) and `READ` (Application/Tab) while architecture §4.4 mandates `USE`/`QUERY`/`ACCESS`; `INVOKE` is the Tool action and `READ` is a Document action. The planned `0084` CHECK relaxation would encode type/action pairs that contradict the approved model. This is the highest-priority item in this phase. RV2-01…RV2-05 also apply.
- **Re-review checklist:** 8 of 11 items satisfied. Open: per-slice actions using the §4.4 values with the migration plan; signed verdict and README "Review guidance" for phases 2–4; closure of P3-RV2-01 and RV2-01…RV2-05.
- **Freeze blockers:** P3-RV2-01, unsigned `09` verdict, per-slice approvals, and the RV2 series.

### Remaining owner decisions before freeze

1. **P3-RV2-01**: confirm the §4.4 action set (`USE`/`QUERY`/`ACCESS`) or approve an ADR amending it, then re-derive the migration and cases.
2. Approve each slice's readiness record (identity, runtime, reviewed adapter) independently; no slice is activated by this suite.
3. Approve the production metric threshold, permitted query families and complementary-query policy (k=5 is a fixture).
4. Approve the server-owned Tab/route and release binding; enumerate real router symbols and methods.
5. Record the owner verdict, reviewer, date and implementation SHA in `09`; close RV2-01…RV2-05.

## Requirements review sign-off

| Requirements review owner | Review conclusion | Date | Implementation candidate / SHA |
|---|---|---|---|
| JackChow | **Requirements review passed — development authorized** | 2026-12-05 (Asia/Shanghai) | None bound: requirements-review freeze sign-off only. Verified review baseline: integration `c2adbd3`, migration head `0084_authorization_grants`. No code was changed and no tests were executed. |

Signature recorded at the owner's instruction: JackChow, 2026-12-05. See the [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05) for the decision scope, carried items and limits.

## Round 2 remediation follow-up

| Finding | Draft disposition |
|---|---|
| RV2-01 | Shared migration register; Alembic revisions unallocated pending maintainer allocation. |
| RV2-02 | Lane-specific mode table in 03. |
| RV2-03 | Distinct user outcomes and named AC fixtures in 02. |
| RV2-04 | Architecture remains authoritative; draft shared profile has explicit owner-review state and suite references. |
| RV2-05 | Phase-specific code notes and accountable review assignments; no signature or production data asserted. |
| P3-RV2-01 | USE, QUERY and ACCESS align with architecture §4.4; Tool INVOKE remains independent. |

As of this Round 2 follow-up, the owner freeze verdict, named approvers and production input decisions were still pending; the recorded conclusion is in [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05). This update does not amend the independent review.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

## Approved business direction

The requester approved retaining per-resource, audience-specific activation and aggregate-only handling where metrics could expose individuals or small groups. No slice priority, audience roster or production disclosure threshold was supplied.

## Round 3 verification results (2026-12-05)

> Independent re-review of the second remediation, recorded in [§10 of the independent review](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation). This section is verification evidence only — not owner approval, a test result, or acceptance evidence. No code was changed and no tests were executed.

- **Current verdict:** Round 2 findings substantially closed, including the P1 architecture deviation; ready for owner review, still not ready for implementation freeze.
- **Round 2 findings:** 6 closed / 2 partially closed of the cross-phase RV2 items, plus P3-RV2-01 [P1] closed; none regressed.
- **Architecture and design check:** P3-RV2-01 is closed: `03:25`, `02` FR-3, `slice-readiness.md`, and `04:31` now use architecture §4.4 `SKILL/USE`, `METRIC/QUERY`, `APPLICATION/ACCESS`, `TAB/ACCESS` with `TOOL/INVOKE` independent, and wrong-action negative fixtures exist.
- **New findings:** RV3-01…RV3-04 (defined in [§10.3 of the Phase 2 independent review](../phase-2-knowledge-acl/10-independent-review.md#103-new-findings-in-round-3-rv3)); RV3-01 and RV3-02 are P2, RV3-03 and RV3-04 are P3.
- **Freeze blockers:** unsigned `09` verdict, per-slice readiness approvals, production metric threshold and Tab/route binding, the two unresolved seams (RV3-03), and RV3-01…RV3-04.
- **Owner decisions:** restated in [§10.5 of the independent review](10-independent-review.md#105-remaining-owner-decisions-before-freeze); the owner recorded the requirements-review sign-off on 2026-12-05 (amended: the original Round 3 statement recorded a pending signature; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05)).

> **Note.** **RV3-01 applies directly here:** the P3-RV-04 row above now says the "Round 2 draft now matches architecture §4.4", which contradicts the Round 2 results in this file and [§9.2](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation) of the independent review. The historical row is preserved as written; the correction is recorded as a finding in [§10.3](10-independent-review.md#103-new-findings-in-round-3-rv3) rather than silently amended.

## Requirements review sign-off record (2026-12-05)

> Recorded at the owner's instruction. This is an owner requirements-review decision, not independent review evidence, a test result, or an executed acceptance report.

| Field | Value |
|---|---|
| Requirements review owner | JackChow |
| Date | 2026-12-05 (Asia/Shanghai) |
| Review conclusion | **Requirements review passed — development authorized** |
| Conclusion condition | Requirements baseline approved for development kickoff (T0). Open findings, draft artifacts and pending input decisions are carried into development as tracked work; none is waived or reclassified as closed by this decision. |
| Signed artifact | This `09-requirements-review.md` (Requirements review sign-off above) |
| Implementation candidate / SHA | None bound — requirements-review freeze sign-off only. Verified review baseline: integration `c2adbd3`, migration head `0084_authorization_grants`. |

**Relationship to the independent review.** The owner reviewed the preserved Round 1–3 record in [10-independent-review.md](10-independent-review.md), including §§9–10, the RV3-01…RV3-04 findings and the "still not ready for implementation freeze" verdicts. The owner concluded that the requirements review passes and development may proceed, which closes the requirements-review / freeze gate and is the current and final status of this phase's requirements review. This resolves the independent readiness recommendation **for that gate only**: the findings themselves are not overwritten, waived or reclassified as evidenced-closed. Sections 1–10 of the independent review are preserved unchanged as technical history: no Round 1/2/3 status row, verdict or finding was rewritten to produce this record.

**Open items carried into development (not waived):** per-slice readiness approvals (no slice is activated by this suite); the production metric threshold, permitted query families and complementary-query policy; the server-owned Tab/route and release binding; the two unresolved integration seams (RV3-03); the contradictory Round 2 status row (RV3-01); the unapproved shared decision profile; and RV3-01…RV3-04. These retain their recorded draft / proposed / unallocated / open status labels. They are development-phase work items to be resolved before their respective implementation, test or activation gates; this sign-off does not waive them, does not approve production input values, and does not reclassify them as evidenced-closed.

**Scope and limits (recorded to prevent misinterpretation):**

- This signature closes the requirements-review / implementation-freeze gate and **authorizes development to start**: it satisfies the T0 gate in `08` and the "signed 09 verdict" condition in [§6 of the delivery plan](../future-planning-backlog.md).
- It is **not** an acceptance verdict. It does **not** constitute test evidence or an acceptance report. `06`/`07` were not produced; no code was changed and no tests were executed. Per the [README](../README.md), 06/07 are created only from executed evidence and 09 records requirements-review findings only.
- It does **not** authorize production activation. Phase acceptance and production approval remain separate approvals.
- The "unsigned verdict", "signature pending" and "owner verification pending" statements in the preserved sections above and in `10-independent-review.md` describe the state at the time of those reviews and are superseded by this record. Substantive open decisions, draft artifacts and the RV3-01…RV3-04 findings remain open and are carried into development as tracked work items.

Requirements review owner signature: JackChow, 2026-12-05.

## Development kickoff correction (2026-12-06)

RV3-01: The P3-RV-04 row's action-table statement applies to the Round 3 verification. Round 2 still had the P3-RV2-01 deviation, as recorded in §9.2 of the independent review. Round 3 verified `SKILL/USE`, `METRIC/QUERY`, `APPLICATION/ACCESS` and `TAB/ACCESS` against architecture §4.4.
