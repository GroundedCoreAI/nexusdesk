# Phase 2 — Knowledge ACL: Requirements review

> Independent verdict (Round 1, 2026-12-05): Not ready for implementation freeze.
> Prior verdict (Round 2 verification, 2026-12-05): **Materially improved; still not ready for implementation freeze.**
> Independent verdict (Round 3 verification, 2026-12-05): **Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.**
> Requirements review decision (2026-12-05): **Requirements review passed — development authorized.** Requirements review owner: JackChow. This owner decision closes the requirements-review / freeze gate and authorizes development to start; it is not an acceptance verdict, and open findings are carried into development rather than waived; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05).
> Remediation draft: 2026-12-05. Owner review conclusion and signature recorded 2026-12-05.
> Verified baseline: integration `c2adbd3`; Alembic head `0084_authorization_grants`.
> Source: [Independent review](10-independent-review.md); Round 2 record in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation), Round 3 record in [§10](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation).

## Disposition and freeze gate

The Round 1 independent review is preserved unchanged in [§§1–8 of the independent review](10-independent-review.md). A Round 2 verification of the revised `01`–`05`, `08`, `09` and the three supporting artifacts was recorded on 2026-12-05 in [§9](10-independent-review.md#9-round-2-verification-2026-12-05-post-remediation); no code was changed and no tests were executed. T0 requires an owner review record here with decision, reviewer/date, verified integration SHA and explicit dispositions. Remaining owner decisions: P2-RV-02 (AUTH-06 and deny precedence), P2-RV-04 (per-library dispositions and principals), P2-RV-07 (operational candidate/freshness bounds) and approval of the shared decision contract.

## Round 1 finding disposition (updated with Round 2 verification status)

Status legend: **Closed** — the independent Round 2 verification criterion is met; **Partially closed** — substantive remediation with a named residual. Every row still requires owner sign-off; these statuses are neither approval nor test/acceptance evidence.

| Finding | Remediation evidence | Round 2 status |
|---|---|---|
| P2-RV-01 | 02/04/05 executable contracts | Partially closed — AC/US rows still verbatim-copy the FR "Output and state" cell (RV2-03) |
| P2-RV-02 | AUTH-06 ADR; FR-1/AC-1 | Business decision approved; apply the selected precedence and verify ACL-PATH before freeze |
| P2-RV-03 | 03 Knowledge-owned `knowledge_acl_bindings` | Closed — store explicitly separated from `resource_grants` |
| P2-RV-04 | FR-6/AC-6 and enrollment disposition artifact | Closed — artifact defines columns, empty-ACL deny and principal policy; production enrollment still to populate and approve |
| P2-RV-05 | Content inventory and CM-03 | Partially closed — one unresolved seam and all Reviewer cells "Pending" (RV2-05) |
| P2-RV-06 | Shared mode matrix and CM-01 | Partially closed — shared contract still unapproved (RV2-04); `02:81` placeholder (RV2-05) |
| P2-RV-07 | 03 checkpoint gate and IT-03/IT-04 | Closed — zero tolerated revision lag, observable queue lag, bounded retries |
| P2-RV-08 | Shared §12.1 schema and CM-02 | Closed — full field set; legacy ledger rows dispositioned as backfill-only |
| P2-RV-09 | FR-1/FR-6 empty-policy denial | Closed — explicit default deny, UT-01 |
| P2-RV-10 | 08 reality register | Partially closed — verified `module:function` seams; reviewer not a named owner (RV2-05) |
| P2-RV-11 | 08 T0 and test trace | Partially closed — T0 gated on a signed `09` verdict; signature still "Pending" |
| P2-RV-12 | README and 09 | Partially closed — basis/dates/roadmap refreshed; "Review guidance" still Phase 0/1 only, signature "Pending" |
| P2-RV-13 | 03 decision list | Partially closed — phase-specific decisions present; `03:20-24` seams still short paths |

Cross-phase CP-RV-01–10 were addressed through the verdict, structured contracts, distinct tests and acceptance checks, the shared decision contract, evidence register and refreshed roadmap. Round 2 found that the prose-FR/copied-case defects reappear at the AC/US layer as **RV2-03**, and recorded four further cross-phase defects **RV2-01/02/04/05** (see [§9.4](10-independent-review.md)). No finding that requires approval is marked closed.

## Round 2 verification results (2026-12-05)

- **Verdict:** Materially improved; still not ready for implementation freeze.
- **Round 1 findings:** 6 closed / 7 partially closed of 13; none open or regressed.
- **Deviation entries:** D-01…D-12 all dispositioned (12 closed), including the AUTH-06 premature closure, the missing Knowledge-owned ACL store and the lost 2A/2B gate.
- **New findings:** RV2-01…RV2-05 (cross-phase, defined in §9.4 of the independent review); no phase-specific new finding in this phase.
- **Re-review checklist:** 8 of 12 items satisfied. Open: complete the named entry-point inventory (one unresolved seam, reviewers pending); signed verdict and README "Review guidance" for phases 2–4; owner verdict/SHA in `09`; closure of RV2-01…RV2-05.
- **Freeze blockers:** unsigned `09` verdict, draft ADR/enrollment artifacts, and RV2-01…RV2-05.

### Remaining owner decisions before freeze

1. Approve or replace the AUTH-06 Collection/deferral and multi-link deny-precedence proposal, then re-derive FR-1/AC-1 and the `04:17` fixture.
2. Populate and approve the per-library disposition artifact, including the supported principal classes.
3. Approve the production candidate cap and projection-freshness bound (fixture values 20/60s are not production values).
4. Record the owner verdict, reviewer, date and implementation SHA in `09`; sign the three named freeze artifacts.
5. Approve the shared decision contract and close RV2-01…RV2-05.

## Requirements review sign-off

| Requirements review owner | Review conclusion | Date | Implementation candidate / SHA |
|---|---|---|---|
| JackChow | **Requirements review passed — development authorized** | 2026-12-05 (Asia/Shanghai) | None bound: requirements-review freeze sign-off only. Verified review baseline: integration `c2adbd3`, migration head `0084_authorization_grants`. No code was changed and no tests were executed. |

Signature recorded at the owner's instruction: JackChow, 2026-12-05. See the [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05) for the decision scope, carried items and limits.

Freeze depends on [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).

## Round 2 remediation follow-up

| Finding | Draft disposition |
|---|---|
| RV2-01 | Shared migration register; Alembic revisions unallocated pending maintainer allocation. |
| RV2-02 | Lane-specific mode table in 03. |
| RV2-03 | Distinct user outcomes and named AC fixtures in 02. |
| RV2-04 | Architecture remains authoritative; draft shared profile has explicit owner-review state and suite references. |
| RV2-05 | Phase-specific code notes and accountable review assignments; no signature or production data asserted. |

As of this Round 2 follow-up, the owner freeze verdict, named approvers and production input decisions were still pending; the recorded conclusion is in [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05). This update does not amend the independent review.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

## Approved business direction

The requester approved [AUTH-06](adr-auth-06-collection-boundary.md) and the first pilot policy. Individual pilot library IDs/ACLs, Knowledge owner assignment, supported retrieval backend and operational bounds are recorded separately before their relevant rollout gates.

## Round 3 verification results (2026-12-05)

> Independent re-review of the second remediation, recorded in [§10 of the independent review](10-independent-review.md#10-round-3-verification-2026-12-05-post-rv2-remediation). This section is verification evidence only — not owner approval, a test result, or acceptance evidence. No code was changed and no tests were executed.

- **Current verdict:** Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.
- **Round 2 findings:** 6 closed / 2 partially closed of the 5 cross-phase RV2 items plus no phase-specific item; none regressed.
- **Architecture and design check:** All four `03`s now use work keys from the [migration allocation register](../migration-allocation-register.md) and lane-specific mode tables; `0085` no longer appears; ACs and A gates are named observable fixtures. Architecture §4.4 actions (Document READ/SEARCH, KB SEARCH) remain consistent with `03:26`.
- **New findings:** RV3-01…RV3-04 (defined in [§10.3 of the Phase 2 independent review](../phase-2-knowledge-acl/10-independent-review.md#103-new-findings-in-round-3-rv3)); RV3-01 and RV3-02 are P2, RV3-03 and RV3-04 are P3.
- **Freeze blockers:** unpopulated/unsigned AUTH-06 ADR and per-library enrollment, `content-entrypoint-inventory.md:17` downstream caller binding and proposed (not approved) reviewers, the unapproved shared decision profile, and RV3-01…RV3-04.
- **Owner decisions:** restated in [§10.5 of the independent review](10-independent-review.md#105-remaining-owner-decisions-before-freeze); the owner recorded the requirements-review sign-off on 2026-12-05 (amended: the original Round 3 statement recorded a pending signature; see [Requirements review sign-off record](#requirements-review-sign-off-record-2026-12-05)).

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

**Open items carried into development (not waived):** the draft [AUTH-06 ADR](adr-auth-06-collection-boundary.md) and unpopulated [per-library enrollment disposition](library-enrollment-disposition.md); the unresolved downstream caller binding at [content-entrypoint-inventory.md](content-entrypoint-inventory.md):17; reviewers recorded as "proposed"; production candidate and projection-freshness bounds; the unapproved [shared decision profile](../shared-decision-contract.md); and the four open cross-phase findings RV3-01…RV3-04. These retain their recorded draft / proposed / unallocated / open status labels. They are development-phase work items to be resolved before their respective implementation, test or activation gates; this sign-off does not waive them, does not approve production input values, and does not reclassify them as evidenced-closed.

**Scope and limits (recorded to prevent misinterpretation):**

- This signature closes the requirements-review / implementation-freeze gate and **authorizes development to start**: it satisfies the T0 gate in `08` and the "signed 09 verdict" condition in [§6 of the delivery plan](../future-planning-backlog.md).
- It is **not** an acceptance verdict. It does **not** constitute test evidence or an acceptance report. At the time of this requirements-review sign-off, `06`/`07` had not been produced, no code had been changed and no tests had been executed. Current interim development evidence is now recorded in [06](06-test-report.md) and [07](07-acceptance-report.md), with an independent [development and test review](11-development-test-review.md); Phase 2 acceptance remains pending. Per the [README](../README.md), 06/07 are created only from executed evidence and 09 records requirements-review findings only.
- It does **not** authorize production activation. Phase acceptance and production approval remain separate approvals.
- The "unsigned verdict", "signature pending" and "owner verification pending" statements in the preserved sections above and in `10-independent-review.md` describe the state at the time of those reviews and are superseded by this record. Substantive open decisions, draft artifacts and the RV3-01…RV3-04 findings remain open and are carried into development as tracked work items.

Requirements review owner signature: JackChow, 2026-12-05.
