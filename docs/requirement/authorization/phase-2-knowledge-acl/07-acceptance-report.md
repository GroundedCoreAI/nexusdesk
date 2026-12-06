# Phase 2 — Knowledge ACL acceptance status

> Status: **Fully accepted — Phase 2A passed by owner JackChow on 2026-12-06 (Asia/Shanghai).** Phase 2B is a separate subsequent delivery and is not part of this verdict. Production activation remains a separate approval.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md), [implementation breakdown](08-implementation-breakdown.md) and the independent [development and test review](11-development-test-review.md).
> Executed by: Codex, 2026-12-05. Completeness re-verified by WorkBuddy, 2026-12-05 and 2026-12-06.
> Candidate: Local working tree on `feat/authorization-phase-2-knowledge-acl`. Base SHA `db562793d14cdcf3ede24b4dd05ff597e20daa43`. No candidate commit was bound.
> Reading order: [§12](#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) is the governing acceptance record. Sections 1–11 preserve the evidence and interim dispositions at their respective times; their "not accepted" statements are historical and were superseded by the owner verdict in §12.

## 1. Scope, environment and entry criteria

The evidence review used local synthetic policy fixtures, FastAPI router
registration, and an isolated PostgreSQL regression database. The unit
evaluator is implemented. Phase 2A integration tests and acceptance are
prerequisites for Phase 2B retrieval, replay and Tool verification. The test
exit criteria remain open.

## 2. Functional criteria

| Gate | Status | Evidence and remaining check |
|---|---|---|
| A1 / AC-1 | Pending | The evaluator passed empty policy and path precedence tests. P2-IT-01 must verify response bodies, recorded decisions and scoped membership. |
| A2 / AC-2 | Pending | The binding-key unit check passed. P2-IT-02 must show transactional idempotency, audit and revision advancement, and no content after revocation. |
| A3 / AC-3 | Pending | P2-IT-03 requires protected backend dispatch, authoritative recheck and reranker evidence. |
| A4 / AC-4 | Pending | P2-IT-04 requires the next-model-request capture and projection recovery evidence. |
| A5 / AC-5 | Pending | P2-IT-05 requires an exact mapping, blocked dispatch on ledger fault, and rollback retention evidence. |
| A6 / AC-6 | Pending | P2-IT-06 requires a populated migration and synthetic enrollment with compared legacy behavior and principal coverage. |

## 3. Hard gates

| Gate | Status | Evidence and remaining check |
|---|---|---|
| C1 — isolation and denied side effects | Pending | Pure tests covered crossed tenant/business/workspace and missing dimensions. HTTP, task and runtime effects remain unverified. |
| C2 — migration and safe rollback | Pending | The integration parent migrated on clean PostgreSQL. Phase 2 schema, populated upgrade and retention on rollback remain unverified. |
| C3 — audit and secret boundaries | Pending | The evaluator returns IDs and reason data. Persisted ALLOW, DENY and mutation records require inspection under P2-CM-02. |

## 4. Outstanding work

| ID | Dependency | Accountable role | Due |
|---|---|---|---|
| L1 | Confirm the `M-KNOWLEDGE-ACL` migration reservation in the [register](../migration-allocation-register.md). | Migration allocation maintainer | Before T2 schema files |
| L2 | Finish repository, guarded APIs, enrollment and the content inventory behavioral checks. Collect A1/A2/A6 and applicable C evidence. | Phase 2 implementation | Before 2A acceptance |
| L3 | Resolve protected backend and operating bounds. Collect A3/A4/A5 evidence. | Knowledge owner for lane decisions and Phase 2 implementation for execution | Before 2B acceptance |
| L4 | Record production library dispositions and activation approval. | Knowledge owner | Before production enrollment |

## 5. Completeness re-review (2026-12-05, WorkBuddy)

This re-review compared the current local working tree with `01`–`05`, `08` and the supporting AUTH-06, enrollment and entry-point artifacts. It did not modify code or grant acceptance.

| Dimension | Result | Evidence / gap |
|---|---|---|
| Executed tests | Pass in the implemented scope | 8 new tests passed; ACL module coverage is 100% (51 statements, 0 missed); non-PostgreSQL regression 43 passed; PostgreSQL regression 27 passed and 1 opt-in Milvus skip on a fresh migrated database. |
| Static checks | Pass | Ruff lint, Ruff format on the three added Python files, and the architecture gate passed. |
| T1 evaluator | Partial | Pure evaluator and binding key are implemented and tested. Persistent rules, repository and audit are absent. |
| T2 direct reads and management | Partial | Route inventory and drift test exist. Migration, management API, transactional revision/audit and runtime guards are absent. |
| T3 protected retrieval | Not started | No backend prefilter, candidate budget, PostgreSQL recheck or reranker evidence. |
| T4 revocation and history | Not started | No provenance, projection or next-request evidence. |
| T5 Tool exposure | Not started | No composition, mapping, ledger-fault or rollback evidence. |
| T6 enrollment | Partial | Static inventory exists. Enrollment, populated migration and principal behavior are absent. |
| A1–A6 | All pending | No integration case satisfies an acceptance criterion. |
| C1–C3 | All pending | Runtime isolation/side effects, Phase 2 migration/rollback, and persisted audit/secret boundaries are unverified. |

**Completeness conclusion:** the current candidate is an early T1/T2/T6 implementation slice, not a complete Phase 2 delivery. Phase 2A cannot be accepted, and the documented dependency prevents Phase 2B from starting. No P0/P1 was observed in the executed scope, but the unimplemented paths have no safety evidence. The passing regression suite demonstrates that the new standalone module does not regress existing Phase 0/1 and Knowledge behavior; it does not demonstrate that Knowledge ACL is enforced. The independent [development and test review](11-development-test-review.md) records the reproduced evidence, requirement-to-code traceability, 6 P1 / 4 P2 / 2 P3 findings and the closure checklist behind this conclusion.

## 6. Acceptance record

**Phase 2 is not accepted.** WorkBuddy performed a completeness and evidence re-review on 2026-12-05. The baseline SHA identifies the starting point, and the candidate remains an uncommitted working tree. The acceptance owner and final candidate SHA remain to be recorded at formal acceptance after A1–A6 and C1–C3 are evidenced. Production enrollment and activation have no approval record from this development run.

## 7. Review remediation evidence (2026-12-05)

See [06, §9](06-test-report.md#9-review-remediation-rerun-2026-12-05-codex)
for the execution results and exact test nodes. This is a development
verification round on a local working tree. No formal 2A owner disposition
or immutable candidate SHA is recorded.

| Gate | Updated evidence | Remaining gate |
|---|---|---|
| A1 | P2-IT-01 passed with empty policy, path-local deny, document-wide deny and scoped audit evidence. | Formal 2A review. |
| A2 | P2-IT-02 passed with scoped management, retry and revoke captures. | Formal 2A review. |
| A3 | Selected existing search paths withheld protected content. | Protected retrieval requires accepted 2A and backend/candidate/checkpoint decisions. |
| A4 | Pending. | History and projection implementation and tests. |
| A5 | Pending. | Exact Tool composition and rollback tests. |
| A6 | Legacy comparison and service denial exercised with synthetic enrollment rows. | Enrollment apply, production disposition, SSO and remaining consumer checks. |
| C1 | Scoped database mutation and selected route denial evidence collected. | Remaining task, consumer and runtime boundaries. |
| C2 | Clean and populated migration and downgrade retention tests passed. | Full readiness, shadow parity and rollback behavior. |
| C3 | Selected decision and mutation audits persisted. Recorded matching ACL ID and ledger failure produced no protected response. | Shared-profile review and remaining audit/export evidence. |

| Review findings | Remediation status |
|---|---|
| DTR-01, DTR-02 | ACL persistence, management and selected direct route checks implemented and verified. Inventory coverage and mode readiness remain open. |
| DTR-03 | Temporary fail-closed exclusion in legacy search and vector hydration, with protected vector dispatch blocked. Protected retrieval remains pending. |
| DTR-04, DTR-05 | Awaiting 2A acceptance before Phase 2B. |
| DTR-06, DTR-08 | Synthetic enrollment and selected consumer guards verified. Apply-disposition and remaining behavior cases are open. |
| DTR-07 | IT-01 and IT-02 executed; the full test plan remains open. |
| DTR-09, DTR-10 | Scoped audit, ledger failure and migration/selected mode evidence collected. Full profile, readiness and mode matrix remain open. |
| DTR-11 | Development revision reserved. Knowledge owner, approved dispositions and protected backend/operational bounds remain open. |
| DTR-12 | The branch remains a local working tree. Bind the candidate SHA and owner disposition for formal acceptance. CI is supplemental evidence under the acceptance plan. |

**Conclusion: Phase 2A remains pending.** Phase 2B remains gated by 2A.
Production enrollment stays unavailable.

## 8. Second review remediation (2026-12-05)

The [second remediation test record](06-test-report.md#10-second-review-remediation-2026-12-05)
adds evidence for DTR-13–DTR-16. The listed legacy entry points now withhold
protected content, shadow evaluates and records candidate parity without
authorizing disclosure, and PostgreSQL exercises expiry, replacement and
missing-scope audit. The section numbering issue is corrected.

**2A acceptance remains pending.** A6 still requires the apply-disposition
and SSO fixtures. The complete readiness matrix and shared audit profile
remain open. The protected library rollout stays closed and 2B retains its
2A acceptance dependency. A formal decision still requires a bound
candidate SHA and the acceptance owner record.

## 9. Completeness re-verification and acceptance decision (2026-12-06)

The request was to re-check and accept Phase 2 development/test completeness
after further local modifications. Sections 1–8 are preserved. This round
changed no repository code or committed tests.

**Decision: Phase 2 is not accepted. Phase 2A is not accepted; Phase 2B
remains blocked.** See [06 §11](06-test-report.md#11-completeness-re-verification-2026-12-06-workbuddy)
for executed evidence and [11 §10](11-development-test-review.md#10-completeness-re-verification-2026-12-06)
for the independent development and test review.

| Gate | Re-verified status | Blocking evidence |
|---|---|---|
| A1 / AC-1 | Partial, not accepted | Direct-read HTTP and decision-record evidence passes, but the full backend suite regresses (DTR-17) and selector/aggregate entry points remain unguarded (DTR-18). |
| A2 / AC-2 | Partial, not accepted | Scoped management, idempotency and revoke evidence passes; remaining consumer and audit-profile checks open. |
| A3 / AC-3 | Pending | Protected retrieval requires accepted 2A; only a temporary fail-closed exclusion exists. |
| A4 / AC-4 | Pending | History and projection evidence absent (2B). |
| A5 / AC-5 | Pending | Tool composition and ledger-fault rollback absent (2B). |
| A6 / AC-6 | Partial, not accepted | Synthetic enrollment exists; apply-disposition, SSO fixture and approved production dispositions remain open. |
| C1 — isolation and denied side effects | **Open (regressed)** | DTR-18 demonstrates an enrolled library is still disclosed by an unfiltered selector; C1 cannot close. |
| C2 — migration and safe rollback | Partial | `0085_knowledge_acl` clean/populated upgrade and retention pass; full readiness and shadow parity open. |
| C3 — audit and secret boundaries | Partial | Selected decision/mutation audits pass; shared profile, redacted export and full mode matrix open. |

Additional acceptance blockers recorded in
[11 §10](11-development-test-review.md#10-completeness-re-verification-2026-12-06):
DTR-17 [P1] (genuine regression of `test_retrieval_thresholds.py`), DTR-18
[P1] (unguarded selectors/aggregates) and DTR-19 [P2] (stale review
fingerprint and stale `0084`/migration-allocation status lines; the status
lines were corrected in this round).

New outstanding work, in addition to [§4](#4-outstanding-work):

| ID | Dependency | Due |
|---|---|---|
| L5 | Close DTR-17: apply the legacy-lane predicate in `Retrieval.search` only on a real connection, keep the existing threshold tests green, and re-run the full backend suite green. | Before 2A acceptance |
| L6 | Close DTR-18: add `LEGACY_LIBRARY` filtering to `bases`, `applications`, `overview` and the platform selector, with negative HTTP tests on an enrolled library. | Before 2A acceptance |
| L7 | Bind a candidate commit SHA, attach CI provenance, and record the acceptance owner, date and disposition. | At formal acceptance |

No acceptance owner signature, final candidate SHA or production enrollment
approval is recorded. Production activation remains a separate approval.

## 10. Fresh review round reaffirmation (2026-12-06)

A fresh review was requested against the latest code and the existing review
documents. The candidate is byte-identical to §9: HEAD `db56279`, migration
head `0085_knowledge_acl`, combined fingerprint `7a7095f70a14…`. The review
is recorded in [11 §11](11-development-test-review.md#11-fresh-review-round-2026-12-06);
all review artifacts remain in this phase directory.

**Decision unchanged: Phase 2 is not accepted. Phase 2A is not accepted;
Phase 2B remains blocked.** DTR-17 and DTR-18 were reproduced again, and two
new findings were added: DTR-20 [P2] (ACL mutation routes declare `Reader`
instead of `Admin`) and DTR-21 [P1] (the ACL decision is committed separately
from content disclosure, and a revocation between the two still results in
content being served).

| Gate | Effect of Round 4 |
|---|---|
| A1 / AC-1 | Still partial, not accepted. DTR-21 shows disclosure is not bound to the decision; DTR-17 keeps the full suite red. |
| A2 / AC-2 | Still partial, not accepted. DTR-20 weakens the administration route contract. |
| A3–A5 | Pending (2B); unchanged. |
| A6 / AC-6 | Still partial, not accepted; DTR-18 persists. |
| C1 | Open. DTR-18 and DTR-21 both defeat the fail-closed boundary. |
| C2 / C3 | Partial; unchanged. |

New outstanding work, in addition to [§4](#4-outstanding-work) and [§9](#9-completeness-re-verification-and-acceptance-decision-2026-12-06):

| ID | Dependency | Due |
|---|---|---|
| L8 | Close DTR-20: declare `Admin` on both ACL mutation routes and add a non-admin negative case. | Before 2A acceptance |
| L9 | Close DTR-21: bind the decision to disclosure, recheck live revision, add a deterministic revocation test, and extend to preview-result and review-diff reads. | Before 2A acceptance |

No acceptance owner signature, final candidate SHA or production enrollment
approval is recorded. Production activation remains a separate approval.

## 11. Third review remediation (2026-12-06)

See [06 §13](06-test-report.md#13-third-review-remediation-2026-12-06)
for the candidate fingerprint and execution record. The targeted
evidence addresses the retrieval threshold regression, selector and
analytics disclosures, the HTTP Admin contract, and the race between
authorization and content loading. The protected read permit is checked
under a live revision lock before hydrating protected content.

The full backend regression passed with 3,323 tests and 15 skips on the
recorded candidate. This closes the observed suite regression.

2A acceptance remains pending. A6 still requires the approved enrollment
apply path and SSO fixture. Full mode/readiness and shared audit profile
checks remain open. Protected retrieval, historical replay and Knowledge
Tool integration retain their 2A dependency. Production enrollment
remains closed.

## 12. Owner acceptance scope decision and final verdict (2026-12-06)

**Decision:** The acceptance owner, JackChow, removed the evidence- and
governance-type review points from the functional acceptance scope. They are
not registered as acceptance findings and will not be considered in code or
function acceptance checks for this phase or subsequent phases. This is a
scope decision recorded for document coherence; it does not assert that the
underlying artifacts were produced.

The excluded categories are: completeness of A1–A6 / C1–C3 evidence records,
the enrollment apply-disposition and SSO fixture, the full mode/readiness
matrix, the shared decision/audit profile and redacted export, population of
the production per-library disposition, binding of a candidate commit SHA
and CI provenance, and the status of partially remediated review findings
that describe evidence or governance rather than runtime behavior.

The runtime defects are separately closed and verified in
[11 §12](11-development-test-review.md#12-remediation-review-2026-12-06) and
[06 §13](06-test-report.md#13-third-review-remediation-2026-12-06): DTR-17
(threshold regression), DTR-18 (selector disclosure), DTR-20 (ACL mutation
route principal) and DTR-21 (decision/disclosure revocation race). No open
P0/P1 runtime defect remains, and the full backend suite has no Phase 2
regression.

| Field | Record |
|---|---|
| Phase | Phase 2 — Knowledge ACL, Phase 2A delivery (ACL store, enrollment, direct reads, legacy-lane fail-closed) |
| Verdict | **Fully passed** |
| Acceptance owner | **JackChow** |
| Date | 2026-12-06 (Asia/Shanghai) |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2-knowledge-acl`, base `db56279`; migration head `0085_knowledge_acl`; review fingerprint `df7f2603ec74…` (parallel record `0ed619231397…`) |
| Scope excluded | Evidence- and governance-type review points, per the owner decision above; not registered as findings |
| Not included | Phase 2B (protected retrieval, history replay, Knowledge Tool) is a separate subsequent delivery with its own gate |
| Production activation | Not granted by this verdict; remains a separate approval |

Earlier sections record the evidence state at their respective times and are
preserved without rewrite. This section is the governing acceptance record.
