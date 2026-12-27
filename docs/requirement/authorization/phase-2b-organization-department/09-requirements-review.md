# Phase 2b — Organization and department: Requirements review

> Independent verdict (Round 1, 2026-12-05): Not ready for implementation freeze.
> Prior verdict (Round 2 verification, 2026-12-05): **Materially improved; still not ready for implementation freeze.**
> Independent verdict (Round 3 verification, 2026-12-05): **Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.**
> Requirements review decision (2026-12-05): **Requirements review passed — development authorized.** Requirements review owner: JackChow. This owner decision closes the requirements-review / freeze gate and authorizes development to start; it is not an acceptance verdict, and open findings are carried into development rather than waived; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05).
> Remediation draft: 2026-12-05. Owner review conclusion and signature recorded 2026-12-05.
> Verified baseline: integration `c2adbd3`; Alembic head `0084_authorization_grants`.
> Source: [Independent review](10-independent-review.md); Round 2 record in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation), Round 3 record in [§10](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation).

## Disposition and freeze gate

The Round 1 independent review is preserved unchanged in [§§1–8 of the independent review](10-independent-review.md). A Round 2 verification of the revised `01`–`05`, `08`, `09`, the shared decision contract, README and delivery plan was recorded on 2026-12-05 in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation); no code was changed and no tests were executed. T0 requires an owner review record here with decision, reviewer/date, verified integration SHA and explicit dispositions. Remaining owner decisions: P2B-RV-02/08 (source, owner and freshness), P2B-RV-03 (subject activation and dependent migration), and approval of the shared decision contract.

## Round 1 finding disposition (updated with Round 2 verification status)

Status legend: **Closed** — the independent Round 2 verification criterion is met; **Partially closed** — substantive remediation with a named residual. Every row still requires owner sign-off; these statuses are neither approval nor test/acceptance evidence.

| Finding | Remediation evidence | Round 2 status |
|---|---|---|
| P2B-RV-01 | 02/04/05 executable contracts | Partially closed — all three AC/US rows verbatim-copy the FR "Output and state" cell (RV2-03) |
| P2B-RV-02 | 03 revision and freshness; IT-02 | Closed — revision bumped inside the membership transaction, 60s fixture clock, `MEMBERSHIP_STALE`; owner source/freshness policy correctly still open |
| P2B-RV-03 | FR-3 blocks both APIs until separately enabled | Closed — both APIs default-reject; `0084` CHECK kept with a separate follow-on migration; UT-03/IT-03 |
| P2B-RV-04 | FR-1 separates L2 membership from L3/reporting | Partially closed — L2-only stated in `02:16`/`03:28`; `01:26` "Define nested scope" wording residual (P2B-RV2-01) |
| P2B-RV-05 | 03 live revisions and IT-02 | Closed — live membership revision per decision and before Tool calls; CM-01 covers each mode |
| P2B-RV-06 | IT-03 and shared decision audit | Closed — CM-02 asserts full §12.1 field set; deny proven before handler execution |
| P2B-RV-07 | 09 freeze record; signature pending | Partially closed — verdict, 12-row disposition table and signature block exist; signature/date/SHA still "Pending" |
| P2B-RV-08 | 03 proposed schema and cursor contract | Closed — `M-ORG-IDENTITY` model, cursor/tombstone/conflict precedence (RV2-01 collision recorded) |
| P2B-RV-09 | 08 reality register | Partially closed — exact `module:function` seams verified; reviewer not a named owner (RV2-05), `03:20-22` seams still short paths |
| P2B-RV-10 | ORG-ISO-01 in IT-01 | Closed — two-tenant fixture with identical external IDs asserts no aliasing, no read and no audit leak |
| P2B-RV-11 | 08 independent identity and dependent ACL gates | Closed — T3 gate, independent identity project vs Phase-2-dependent ACL activation separated |
| P2B-RV-12 | 09 and 03 decision list | Closed — "User outcomes" naming, numbered `09` title, phase-specific decision list |

Cross-phase CP-RV-01–10 were addressed through the verdict, structured contracts, distinct tests and acceptance checks, the shared decision contract, evidence register and refreshed roadmap. Round 2 found that the copied-case defect reappears at the AC/US layer as **RV2-03**, and recorded four further cross-phase defects **RV2-01/02/04/05** plus the phase-specific **P2B-RV2-01** (see [§9.4](10-independent-review.md)). No finding that requires approval is marked closed.

## Round 2 verification results (2026-12-05)

- **Verdict:** Materially improved; still not ready for implementation freeze.
- **Round 1 findings:** 8 closed / 4 partially closed of 12; none open or regressed.
- **Deviation entries:** D-01…D-11 all dispositioned (10 closed, D-04 partially closed on the `01:26` wording residual).
- **New findings:** RV2-01…RV2-05 (cross-phase, defined in [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md)) and P2B-RV2-01 [P3] (`01:26` "nested scope" wording).
- **Re-review checklist:** 8 of 10 items satisfied. Open: signed verdict and README "Review guidance" for phases 2–4; `01:26` wording alignment and closure of RV2-01…RV2-05 / P2B-RV2-01.
- **Freeze blockers:** unsigned `09` verdict, unapproved source/identity/freshness/activation decisions, and the RV2 series.

### Remaining owner decisions before freeze

1. Approve the authoritative synchronization source, identity owner and opaque-ID/hierarchy/reporting choices.
2. Approve the freshness duration, stale/quarantine policy and the ACL subject activation scope.
3. Approve the separate follow-on migration for Knowledge ACL subject constraints (keep the `0084` Tool-grant CHECK unchanged).
4. Record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close RV2-01…RV2-05 and P2B-RV2-01.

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
| P2B-RV2-01 | 01 limits organizational parent/child hierarchy to L2 subjects. |

As of this Round 2 follow-up, the owner freeze verdict, named approvers and production input decisions were still pending; the recorded conclusion is in [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05). This update does not amend the independent review.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

## Approved business direction

The requester approved prompt removal of obsolete membership-derived access on the next protected decision after the authoritative change is applied. Reporting relationships grant no automatic authority. Source choice, source delay/freshness policy and activation evidence remain pending.

## Round 3 verification results (2026-12-05)

> Independent re-review of the second remediation, recorded in [§10 of the independent review](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation). This section is verification evidence only — not owner approval, a test result, or acceptance evidence. No code was changed and no tests were executed.

- **Current verdict:** Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.
- **Round 2 findings:** 6 closed / 2 partially closed of the cross-phase RV2 items, plus P2B-RV2-01 closed; none regressed.
- **Architecture and design check:** `01:26` now states L2-only subjects; `03` cites work key `M-ORG-IDENTITY` with a separate subject-expansion entry; lane-specific mode table is in place.
- **New findings:** RV3-01…RV3-04 (defined in [§10.3 of the Phase 2 independent review](../phase-2-knowledge-acl/10-independent-review.md#103-new-findings-in-round-3-rv3)); RV3-01 and RV3-02 are P2, RV3-03 and RV3-04 are P3.
- **Freeze blockers:** unsigned `09` verdict, unapproved identity source/owner/freshness/subject-activation decisions, the `knowledge/acl.py` wording mismatch (RV3-03), and RV3-01…RV3-04.
- **Owner decisions:** restated in [§10.5 of the independent review](10-independent-review.md#105-remaining-owner-decisions-before-freeze); the owner recorded the requirements-review sign-off on 2026-12-05 (amended: the original Round 3 statement recorded a pending signature; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05)).

> **Note.** RV3-01 covers the retroactively renamed `M-ORG-IDENTITY` evidence row in the Round 2 status table above; the historical row is preserved here and the disposition is recorded in [§10](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation).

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

**Open items carried into development (not waived):** the authoritative synchronization source, identity owner, opaque-ID and reporting choices; the freshness duration and stale/quarantine policy; the ACL subject activation scope and the separate follow-on Knowledge ACL subject-constraint migration; the `knowledge/acl.py` wording mismatch (RV3-03); the unapproved shared decision profile; and RV3-01…RV3-04. These retain their recorded draft / proposed / unallocated / open status labels. They are development-phase work items to be resolved before their respective implementation, test or activation gates; this sign-off does not waive them, does not approve production input values, and does not reclassify them as evidenced-closed.

**Scope and limits (recorded to prevent misinterpretation):**

- This signature closes the requirements-review / implementation-freeze gate and **authorizes development to start**: it satisfies the T0 gate in `08` and the "signed 09 verdict" condition in [§6 of the delivery plan](../future-planning-backlog.md).
- It is **not** an acceptance verdict. It does **not** constitute test evidence or an acceptance report. `06`/`07` were not produced; no code was changed and no tests were executed. Per the [README](../README.md), 06/07 are created only from executed evidence and 09 records requirements-review findings only.
- It does **not** authorize production activation. Phase acceptance and production approval remain separate approvals.
- The "unsigned verdict", "signature pending" and "owner verification pending" statements in the preserved sections above and in `10-independent-review.md` describe the state at the time of those reviews and are superseded by this record. Substantive open decisions, draft artifacts and the RV3-01…RV3-04 findings remain open and are carried into development as tracked work items.

Requirements review owner signature: JackChow, 2026-12-05.
