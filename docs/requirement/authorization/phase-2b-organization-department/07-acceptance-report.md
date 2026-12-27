# Phase 2b — Organization and Department Acceptance Report

> Status: **Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai).** See [§6 Owner acceptance verdict](#6-owner-acceptance-verdict-2026-12-06). Production activation remains a separate approval.
> Created and executed: 2026-12-06 (Asia/Shanghai), Codex.
> Accepted: 2026-12-06 (Asia/Shanghai), JackChow. Governing candidate: remediation candidate `59c4bbf782686969…`, migration head `0087_knowledge_org_subjects`.
> Basis: [Acceptance plan](05-acceptance-plan.md) and [test report](06-test-report.md).
> Candidate: Branch `feat/authorization-phase-2b-organization-department`, uncommitted working tree based on `ebf0d122c5eee3b740f1e860bb2175fe84e6cb0e`. File checksums are recorded in the test report.

## Functional acceptance

| Gate | Verdict | Executed check and outstanding evidence |
|---|---|---|
| A1 / AC-1 | **Pass** | Synthetic tenants sharing `dept-01` resolved to different UUIDs. A foreign user, manager and unresolved local parent were rejected. A reporting-only user received no membership. The remediation candidate added a scoped departmental HTTP content read and keyword search. See P2B-IT-01 and §5. |
| A2 / AC-2 | **Pass** | Concurrent cursor-10 writes converged, the late cursor-9 add could not restore access, and a fresh repository returned the new revision without the removed subject. Fresh workers refused two persisted Runs after membership and ACL changes with zero handler calls. See P2B-IT-02 and §5. |
| A3 / AC-3 | **Pass** | Both live HTTP boundaries rejected both organizational types and left zero binding rows. The scoped gated Knowledge path denied the old department after a move and disclosed the new scope only after an explicit grant. See P2B-IT-03 and §5. |

## Hard gates

| Gate | Verdict | Evidence |
|---|---|---|
| C1 — isolation and denied side effects | **Pass** | Database-backed tenant isolation, denied edge writes, preserved cursor/revision and zero binding rows, plus scoped HTTP ACL disclosure and worker pre-launch refusal. Positive protected Tool disclosure belongs to the separate follow-on. |
| C2 — additive migration and safe rollback | **Pass** | Single-head clean upgrade, populated-parent preservation, empty downgrade and re-upgrade, and downgrade refusal with live directory state. `0087` refuses downgrade while organizational bindings exist and retains rows. |
| C3 — audit and secret boundaries | **Pass** | Accept and reject records carried scoped cursor, reason and revision metadata. The injected audit persistence fault rolled back the attempted snapshot; existing Knowledge decision-audit regressions pass. The shared audit profile is outside functional acceptance under the [owner scope decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06). |

## Acceptance record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-06 (Asia/Shanghai) | Codex developer verification on the initial candidate. 65 selected tests passed. | Directory slice verified; superseded by the remediation candidate below. |
| 2026-12-06 (Asia/Shanghai) | WorkBuddy independent re-verification of candidate `59c4bbf782686969…`: 72 tests, lint, format, architecture gate, patch integrity, single-head migration and three targeted new cases reproduced. DTR-01–DTR-05 closed. | A1–A3 and C1–C3 evidenced; technically ready for owner acceptance. |
| 2026-12-06 (Asia/Shanghai) | **Acceptance owner JackChow — final verdict.** | **Fully passed.** See [§6](#6-owner-acceptance-verdict-2026-12-06). |

The Phase 2A verdict covered direct reads and the fail-closed legacy lane.
Its Knowledge follow-on for protected retrieval, historical replay and Tool
exposure is a separate subsequent delivery with its own gate and is not part
of this Phase 2b verdict. Stage acceptance does not grant production
activation.

| ID | Remaining item | Accountable role | Due |
|---|---|---|---|
| L1 | Positive protected Knowledge Tool delivery and durable protected-content replay provenance in the separate Knowledge ACL follow-on. | Knowledge and Runtime implementation owners | That follow-on's acceptance gate |
| L2 | Record production directory source ownership, freshness, quarantine and rollout. | Directory and Knowledge owners | Before production activation |
| L3 | Confirm the scoped organizational Knowledge activation configuration in the target environment. | Knowledge authorization owner | Before production activation |

## Review remediation verification (2026-12-06)

This developer verification supersedes the initial candidate's gate status.
It uses the updated working tree on the same branch and migration
`0087_knowledge_org_subjects`. The [test report](06-test-report.md#development-review-remediation-2026-12-06)
records the command, case and candidate fingerprint.

| Gate | Disposition |
|---|---|
| A1 / AC-1 | Directory tenant, hierarchy and reporting checks plus a protected HTTP content read passed. The opted-in viewer received content through a departmental binding. |
| A2 / AC-2 | The returned content was withheld when a directory revision changed between decision and disclosure. Fresh workers refused two persisted Runs with obsolete revisions after independent membership and ACL changes. The historical payload did not reach the model or Tool loop. |
| A3 / AC-3 | Both default APIs left zero rows. The opted-in keyword path stopped disclosing after the move, returned content under the new department's explicit grant, and stopped again after the grant was revoked. Protected Knowledge Tool delivery is open. |
| C1 | Directory isolation, HTTP ACL disclosure and worker pre-launch refusal passed. Positive protected Tool disclosure is open. |
| C2 | Clean upgrade and rollback tests passed. The subject migration refused database downgrade while a department binding existed and retained the row. |
| C3 | Directory audit tests and existing Knowledge decision audit regression passed. |

**Developer disposition superseded by the owner verdict in §6.** The
remediation candidate closed every runtime finding and evidenced all
functional and hard gates. Positive Knowledge Tool delivery requires durable
protected-content provenance for historical replay and live revision checks
at actual dispatch; it belongs to the separate Knowledge ACL follow-on.
Production directory enrollment and activation remain pending.

## 6. Owner acceptance verdict (2026-12-06)

Acceptance owner **JackChow** recorded the final verdict on 2026-12-06
(Asia/Shanghai). The evidence- and governance-type review points removed from
functional acceptance scope by the [Phase 2A owner decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06)
remain excluded for this and subsequent phases; they are not registered as
findings and this verdict does not assert that those artifacts were produced.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 2b organization and department |
| Acceptance owner | **JackChow** |
| Date | 2026-12-06 (Asia/Shanghai) |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2b-organization-department`, base `ebf0d12`; migration head `0087_knowledge_org_subjects`; combined fingerprint `59c4bbf782686969a92bc7c04e33e6ea88f92bd792ef2d4938b805d6e2faa990` |
| Functional gates | A1 / AC-1, A2 / AC-2 and A3 / AC-3 **passed** |
| Hard gates | C1 isolation and denied side effects, C2 additive migration and safe rollback, C3 audit and secret boundaries **passed** |
| Runtime basis | DTR-01–DTR-05 closed and verified in [11 §11.3](11-development-test-review.md#113-finding-disposition); no open P0/P1 finding; 72 tests passed with no skips |
| Scope decision | Evidence-record completeness, the full mode/readiness matrix, the shared decision/audit profile and redacted export, candidate SHA/CI provenance, and evidence/governance findings are outside functional acceptance and not registered |
| Not included | Positive protected Knowledge Tool delivery and durable replay provenance — separate Knowledge ACL follow-on with its own gate |
| Production activation | **Not granted by this verdict**; separate approval requires production directory source, owner, freshness policy and activation scope |

Sections 1–5 are preserved as the verification history that led to this
verdict. The governing development and test review record is
[11 §12](11-development-test-review.md#12-owner-verdict-2026-12-06).
