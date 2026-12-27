# Phase 3 — Additional resources acceptance report

> **Status** **Fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [§ Owner acceptance verdict](#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). A1–A4 and applicable C1–C3 passed functional acceptance in the synthetic scope and were independently reproduced. Production activation is a separate approval and is not granted by this verdict.
> **Date** 2026-12-06 (Asia/Shanghai); Round 3 verification and owner acceptance recorded 2026-12-07 (Asia/Shanghai)
> **Basis** [Acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md) and [slice readiness](slice-readiness.md).
> **Execution** Codex performed local functional self-acceptance of the Assistant/Profile candidate approved first by the requester.

## Acceptance scope and environment

The accepted surface is published Profile discovery over `GET /api/v1/assistant-profiles` and explicit Profile selection on `POST /api/v1/runs`, inside the configured synthetic tenant, business and workspace. Tests used the migrated PostgreSQL 17 database, authenticated synthetic users and a scripted ReAct model. The original A4 candidate is the December 6 local backend delta recorded in [the test report](06-test-report.md#appendix--reproduction-and-output), based on commit `17f2355f5851e6c87569870d64181b8d7c03811e`. The [December 7 Metric follow-on results](06-test-report.md#follow-on-results-2026-12-07) identify the separate reviewed candidate.

## Functional acceptance

- **A1 / AC-1 — Pending.** Skill publication and dispatch routes were inventoried. The reviewed query adapter and execution evidence are still required.
- **A2 / AC-2 — Pending.** The synthetic disclosure rule passed its internal tests. Source, audience, grant and serving-path evidence are still required. See the [December 7 test results](06-test-report.md#follow-on-results-2026-12-07).
- **A3 / AC-3 — Pending.** The experience and version-history routes were inventoried. Release and actionable permission enforcement and execution evidence are still required.
- **A4 / AC-4 — Passed.** An operator discovered and ran the exact published version. A viewer, foreign Agent, archived Agent, draft Agent and unavailable dependencies were denied. Publishing v2 blocked old v1 admission and prevented an already-queued v1 Run from reaching the runtime. The allowed Profile invoked zero protected Ticket handlers with no Tool grant and created zero Profile grant rows. See [P3-UT-04 and P3-IT-04](06-test-report.md#executed-cases).

## Hard gates for A4

- **C1 — Passed.** The real second-tenant Agent was absent from discovery and denied by admission. Archive, stale version, role and scope failures did not create protected Runs. The captured Tool request was denied before the registered business handler. See [P3-IT-04](06-test-report.md#p3-it-04--published-version-admission-and-tool-authority).
- **C2 — Passed.** The clean database reached the single existing Alembic head and this slice had no schema changes. Off preserved the Run rows and refused queued Profile dispatch. The existing legacy fingerprint and Run admission remained compatible. See [P3-CM-01](06-test-report.md#p3-cm-01--readiness-behavior-by-mode-and-rollback).
- **C3 — Passed.** The ledger recorded scoped, versioned ALLOW and DENY outcomes and the publication audit remained metadata-only. An unavailable admission ledger rolled back the new Run and conversation. See [P3-CM-02](06-test-report.md#p3-cm-02--decision-audit-and-transactional-failure).

The A4 determinations use the executed API, Worker and database assertions. No additional manual UAT round was required.

## Remaining work

- **L1.** Skill, Metric and Application/Tab require their own approved contracts, implementation, functionality tests and acceptance records. The project owner's scope decision precedes each lane.
- **L2.** The rollout owner must verify that all consumers support the Profile run format before activation and authorize the intended production scope. The Profile mode defaults to off. SSO provisioning and production traffic were outside the synthetic acceptance fixture.

## Acceptance record

**Verdict** Assistant/Profile A4 and its applicable C1–C3 gates passed. No unresolved P0/P1 was identified in the accepted synthetic scope. Phase 3 acceptance awaits A1–A3. The accepted evidence does not activate the production lane.

**Acceptance executor** Codex, local functional self-acceptance, 2026-12-06 (Asia/Shanghai). The requester selected this development slice. The project owner has not signed a separate acceptance or production activation decision. The [test report](06-test-report.md) identifies the exact local candidate and executed evidence.

## Review follow-up verification (2026-12-07)

The [remediation test results](06-test-report.md#review-remediation-verification-2026-12-07) bind the current 13-file backend candidate to SHA-256 `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726`. The supplemental evidence confirms A4 in the exercised synthetic scope. Discovery paginates the eligible set and excludes non-ReAct snapshots. After a role change, the worker refuses an already-queued Profile Run before runtime construction. The pre-Profile worker also rejected Profile Runs at the fingerprint check and continued processing an ordinary Run in the shared test queue.

A1–A3 remain pending. External identity-provider callbacks, full mixed-version deployment orchestration and production activation remain outside this local verdict.

## Overall Phase 3 acceptance review (2026-12-07)

> **Type** Independent acceptance review of all Phase 3 functional slices. This is not an owner acceptance signature and does not authorize production activation.
> **Basis** [Acceptance plan](05-acceptance-plan.md#functional-acceptance), [requirements](02-requirements.md), [slice readiness](slice-readiness.md), [test report](06-test-report.md) and [development/test review](11-development-test-review.md#12-third-review-of-the-review-follow-up-remediation-candidate-2026-12-07).
> **Candidate** Uncommitted working tree on `feat/authorization-phase-3-additional-resources`, base `17f2355f5851e6c87569870d64181b8d7c03811e`, 13 backend files, fingerprint `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726`. No candidate commit exists. The same fingerprint was independently reproduced in §12 of the development/test review.
> **Evidence reused** The fresh-database execution recorded in [06 §Review remediation verification](06-test-report.md#review-remediation-verification-2026-12-07): single Alembic head `0087_knowledge_org_subjects`, 173 repository tests plus the reconstructed legacy-worker case, and 23 baseline regression tests. No code changed after that execution.

### Verdict

**Phase 3 overall acceptance is NOT PASSED and cannot be signed as accepted. Only A4 in the approved synthetic scope is functionally accepted; A1, A2 and A3 remain pending with no implementation candidate or end-to-end acceptance evidence.**

| Gate | Required evidence | Current evidence | Verdict |
|---|---|---|---|
| A1 / AC-1 (SKILL-VERSION) | P3-IT-01: reviewed read adapter, immutable Skill version, zero live provider or bypass calls | Entry-point inventory only; no `SKILL/USE` grant path, runtime adapter or integration test in the candidate | **Pending — not accepted** |
| A2 / AC-2 (METRIC-DIFF) | P3-IT-02: approved disclosure artifact through the governed API, grant, ledger and sealed source; forbidden dimension returns `METRIC_QUERY_INVALID` | P3-UT-02 and in-process complementary-disclosure assertions pass; no HTTP surface, `METRIC/QUERY` grant, ledger decision, source binding or approved audience | **Pending — not accepted** |
| A3 / AC-3 (TAB-RELEASE) | P3-IT-03: server discovery and backing API agree; revoked Tab ACCESS is absent; old-release direct access denies with zero protected fields | Route/release inventory only; no server-owned release binding, `TAB/ACCESS` decision or integration test | **Pending — not accepted** |
| A4 / AC-4 (PROFILE-TOOL) | P3-IT-04: exact publish version admits; foreign/archived/stale versions deny; allowed Profile with no Tool grant produces zero Tool calls and zero Profile grant rows | Passed as recorded in [Functional acceptance](#functional-acceptance), with three independent verifications and the review-follow-up case | **Passed — synthetic scope only** |
| C1 / C2 / C3 | Isolation and denied side effects; additive migration and safe rollback; audit and secret boundaries | Passed only for the exercised A4 scope; no applicable evidence exists for A1–A3 | **Passed for A4 only; not applicable to pending slices** |

Under [05 §Hard gates and manual checks](05-acceptance-plan.md#hard-gates-and-manual-checks), pass requires evidenced applicable A/C items and no open P0/P1; missing evidence remains pending. Three of four functional gates therefore remain pending irrespective of the A4 result.

### Acceptance decision

- **Overall verdict:** **Not accepted — pending A1, A2 and A3.** The stage cannot be recorded as "Phase 3 acceptance passed".
- **No open P0/P1/P2 runtime finding** was identified in the executed candidates. The absence of defects does not substitute for missing functional evidence.
- **Owner signature:** not signed. The `09` conclusion "Requirements review passed — development authorized" is a kickoff gate, not acceptance. The requester's local functional self-acceptance of A4 by Codex is recorded above and does not extend to other slices or to production.
- **Production activation:** not authorized. Profile mode remains default-off and the rollout owner must verify consumer support before activation.

### Conditions for a subsequent overall acceptance

| ID | Required before the verdict can change |
|---|---|
| OA-1 | A1 implementation with exact published Skill identity, reviewed runtime adapter, `SKILL/USE` plus underlying `TOOL/INVOKE` decisions, and passing P3-IT-01 with provider/ledger captures. |
| OA-2 | A2 owner decision on production source, audience, disclosure floor and complementary-release policy; then governed serving path with `METRIC/QUERY` grant, ledger, sealed daily source and passing P3-IT-02. |
| OA-3 | A3 server-owned published release binding, actionable permission, `APPLICATION/ACCESS` and `TAB/ACCESS` decisions, alternate-representation review and passing P3-IT-03. |
| OA-4 | Per-slice C1–C3 evidence and A/C disposition recorded in [07](07-acceptance-report.md) for each accepted slice, followed by an explicit owner stage-acceptance decision. OA-4 remains separate from production activation. |

This section records an acceptance review conducted on 2026-12-07 (Asia/Shanghai). It reports the current disposition; it does not sign the stage or activate any lane.

## A1 code follow-up to overall acceptance (2026-12-07)

The publication prerequisite passed for the scoped offline Skill contract. The [test report](06-test-report.md#a1-publication-code-verification-2026-12-07) captures two publications, rollback and zero dispatch to online dependencies. **A1 remains pending** for the live execution, exact release binding and dual authorization evidence required by OA-1. A2 and A3 remain pending. A4 regression passed and overall Phase 3 acceptance remains pending.

## A1 current-version follow-up (2026-12-07)

The [test report](06-test-report.md#a1-exact-current-version-verification-2026-12-07) records the passing scoped current-version checks and preserved historical reads. A1 remains pending for Worker integration, dual authorization and execution evidence. A2 and A3 remain pending, and the overall phase verdict remains pending.

## Overall Phase 3 acceptance review — Round 2 (2026-12-07)

> **Type** Requested repeat of the full Phase 3 acceptance review. Independent verification, not an owner acceptance signature and not production activation.
> **Basis** [Acceptance plan](05-acceptance-plan.md#functional-acceptance), [requirements](02-requirements.md), [slice readiness](slice-readiness.md), [test report](06-test-report.md), [development/test review](11-development-test-review.md#15-second-overall-phase-3-acceptance-review-2026-12-07) and the Round 1 record in [§Overall Phase 3 acceptance review](#overall-phase-3-acceptance-review-2026-12-07).
> **Candidate** Uncommitted working tree at base `17f2355f5851e6c87569870d64181b8d7c03811e`, now 18 backend files with fingerprint `db8595244196917cb1a2d0be8a7bdb05dbdca4a2960e10320a47fb10bd67a38f`. Since Round 1 (`798959fa…`, 13 files), the delta is the A1 offline contract adapter, scoped publication/current-version support and their integration test. A2, A3 and A4 implementation files are unchanged.
> **Executed evidence** Fresh migrated PostgreSQL database at single head `0087_knowledge_org_subjects`. Appendix suite plus Metric module: `174 passed, 78 warnings in 86.58s`. Skill API, Skill contracts and two Phase 0 Skill guards: `44 passed, 35 warnings in 20.16s`. Exact baseline nodes: `23 passed in 1.86s`. Ruff lint, 17 changed-file formatting, architecture gate and `git diff --check` passed. All warnings are the existing Alembic `prepend_sys_path` deprecation.

### Verdict

**Phase 3 overall acceptance remains NOT PASSED and cannot be signed.** A1 advanced from entry-point inventory to a verified publication/current-version prerequisite, but the governed live execution path is still absent. A2 and A3 are unchanged and pending. Only A4 remains accepted in the synthetic scope.

| Gate | Round 2 evidence | Verdict |
|---|---|---|
| A1 / AC-1 | `reviewed_query.py` enforces the exact scoped `ticket-lookup-query` v1 contract, published-version join, digest and version; the API test passes offline contract test, scope gating, invalid input/output, v1→v2 mismatch, rollback v3, preserved historical read and zero gateway/retrieval/Tool/handler calls | **Pending — not accepted.** No `SKILL/USE` grant resolution, Worker dispatch, independent `TOOL/INVOKE` decision or live execution capture anywhere in `backend/src`. |
| A2 / AC-2 | Unchanged internal disclosure contract only | **Pending — not accepted** |
| A3 / AC-3 | Unchanged route/release inventory only | **Pending — not accepted** |
| A4 / AC-4 | Unchanged; 7 Profile tests pass in the 174-test run and the 23-test baseline is clean | **Passed — synthetic scope only** |
| C1 / C2 / C3 | Passed for A4; A1 publication evidence covers offline captures but not the applicable C gates for the live dispatch path | **Passed for A4 only** |

Under [05 §Hard gates and manual checks](05-acceptance-plan.md#hard-gates-and-manual-checks), missing evidence remains pending. Three of four functional gates are still unmet; no P0/P1/P2 runtime finding was identified in this round.

### Decision and boundary

- **Overall verdict:** **Not accepted — pending A1 live path, A2 and A3.** The absence of runtime defects does not substitute for missing functional evidence.
- **OA-1 status:** partially advanced (publication and exact active-version selection evidenced); still open for Worker dispatch, dual Skill/Tool authorization and execution captures.
- **OA-2, OA-3, OA-4:** unchanged and open. Owner signature is absent; `09` remains a kickoff gate and production activation is not authorized.

This section reports the disposition of the 2026-12-07 repeat review. It does not sign the stage or activate any lane.

## Round 2 remediation functional acceptance (2026-12-07)

**Local verdict.** A1–A4 and applicable C1–C3 passed for the synthetic candidate described in the [executed test report](06-test-report.md#round-2-remediation-test-results-2026-12-07). This verdict applies to the local candidate only. Overall owner sign-off under OA-4 remains pending.

| Gate | Local disposition | Evidence and remaining boundary |
|---|---|---|
| A1 / OA-1 | Pass in synthetic scope | Published query Skill and Tool decisions use independent grants and the same authorization revision. The queue and Worker refuse stale or replaced release UUIDs. Only the reviewed synthetic ticket handler executed with both grants. Positive dispatch evidence covers the authenticated ReAct Profile Run. |
| A2 / OA-2 | Pass for the synthetic disclosure profile; production source decision open | The scoped query API released the 5+5 fixture and suppressed both views of 5+3 from the same sealed source. No production data-owner decision covers the population, contribution rules, audience, threshold or overlapping reporting surfaces. |
| A3 / OA-3 | Pass in synthetic scope | Discovery and the backing GET use the active release, actionable permission and both grants. Old release, revocation, copied browser route and alternate response checks met the no-disclosure expectation. |
| A4 | Pass in synthetic scope | Exact Assistant/Profile publish-version enforcement and independent Tool authorization remained green. |
| C1 | Pass in exercised lanes | Scope and role negatives, missing grants and revocation kept protected payloads and denied handler calls out of the results. |
| C2 | Pass in local PostgreSQL | Single migration head built over the existing grant schema. Legacy grants survived downgrade. Populated new grant and seal state prevented destructive downgrade. Feature shutdown kept the applicable data and protections. |
| C3 | Pass in exercised lanes | The Skill, Metric, Tab and Profile checks covered decision records and excluded protected result data. |

**Executor and scope.** Codex performed local functional acceptance on 2026-12-07 (Asia/Shanghai), on the existing Phase 3 development branch, with synthetic tenants, provider fixtures and the existing engineering plans. Sections above retain the historical Round 1 and Round 2 verdicts for earlier candidates.

**Outstanding decisions.** OA-4 requires the project owner's explicit stage acceptance. Production activation is a separate decision. OA-2 also requires the Metric data owner to resolve the real population, protected unit, approved audience, disclosure policy and overlap with other reporting APIs before real data can be served. The Phase 3 feature settings remain disabled by default.

## Overall Phase 3 acceptance review — Round 3 (2026-12-07)

**Candidate.** Local working tree on `feat/authorization-phase-3-additional-resources`, base `17f2355f5851e6c87569870d64181b8d7c03811e`. The 35 changed/new backend files hash to `0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839`; all 40 backend and frontend files hash to `c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911` under the [appendix algorithm](06-test-report.md#appendix--reproduction-and-output). Both digests reproduce the implementing party's declaration. Relative to Round 2 (`db859524…`, 18 backend files), this candidate adds the three grant migrations, Skill/Tool dual-decision Worker dispatch, the governed Metric HTTP route, governed Application/Tab release reads and the console's server-discovery flow.

**Independent reproduction.** A freshly created PostgreSQL database migrated to the single head `0090_application_tab_grants`. The complete reported backend suite returned `183 passed, 83 warnings in 109.35s`; all warnings were the existing Alembic `prepend_sys_path` deprecation. Frontend `typecheck`, `check:i18n` (4,208 translations in four locales), `build` (with the existing chunk-size warning) and the two targeted Chromium cases returned `2 passed in 6.1s`. `ruff check`, formatting of all 34 changed Python files, the architecture gate and `git diff --check` passed. No P0/P1/P2 runtime finding was identified in the reviewed code paths.

| Gate | Round 3 verdict | Basis |
|---|---|---|
| A1 / AC-1 | **Pass in the synthetic ReAct Profile lane** | The reviewed publication UUID is bound through admission, Worker fence, Tool decision and Skill decision. Missing/revoked Skill grant, Tool denial, revision change, stale v1 after v2, and recreated numeric v2 all fail closed with zero protected handler calls. Simulation and direct gateway negatives remain covered. |
| A2 / AC-2 | **Pass for the sealed synthetic fixture** | The exact-scope HTTP route requires `observability.read` plus `METRIC/QUERY`; the same sealed partition denies both total and status views for 5+3 and releases only aggregates for 5+5. Invalid dimension and foreign scope are rejected; decisions omit returned counts and dimensions. |
| A3 / AC-3 | **Pass in the synthetic application** | Discovery and the backing GET use one server-owned release decision with `APPLICATION/ACCESS` and `TAB/ACCESS`. Old release, revocation, foreign workspace, copied console route, versions, list and preview paths keep protected fields out of non-editor responses. |
| A4 / AC-4 | **Pass in the synthetic scope** | Exact published-version admission, role-change revocation, stale/foreign versions and zero Tool calls without an independent Tool grant remain green in the full suite. |
| C1–C3 | **Pass in the exercised lanes** | Cross-scope and negative captures show zero protected side effects; additive migrations retain legacy state and refuse destructive downgrade with populated grants/snapshots; Skill, Metric, Tab and Profile decision records are correlated and redacted. |

**Decision.** All applicable functional and hard-gate criteria are evidenced for the local synthetic candidate. **Local functional acceptance: PASS for A1–A4 and C1–C3.** This is not an owner stage-acceptance signature and does not authorize production activation. OA-1 and OA-3 are closed for the synthetic candidate; OA-2 remains open for the production Metric data source, protected unit, audience, disclosure floor and overlapping reports; OA-4 remains open for the owner's explicit stage-acceptance decision. All Phase 3 feature switches remain disabled by default.

**Verifier boundary.** WorkBuddy independently reproduced the evidence and reviewed the code; it does not sign the stage on the owner's behalf. Sections above preserve the earlier verdicts for earlier candidates.

## Owner acceptance verdict — Phase 3 fully accepted (2026-12-07)

Acceptance owner **JackChow** recorded the final verdict on 2026-12-07
(Asia/Shanghai). This closes the stage-acceptance gate for the candidate
verified in [Round 3](#overall-phase-3-acceptance-review--round-3-2026-12-07).
The evidence- and governance-type review points removed from functional
acceptance scope by the [Phase 2A owner decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06)
remain excluded for this and subsequent phases; they are not registered as
findings and this verdict does not assert that those artifacts were produced.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 3 Additional resources (A1–A4 and applicable C1–C3) |
| Acceptance owner | **JackChow** |
| Date | 2026-12-07 (Asia/Shanghai) |
| Candidate | Uncommitted working tree on `feat/authorization-phase-3-additional-resources`, base `17f2355f5851e6c87569870d64181b8d7c03811e`; migration head `0090_application_tab_grants`; backend fingerprint `0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839` over 35 files, backend-plus-frontend fingerprint `c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911` over 40 files |
| Functional gates | A1 / AC-1 Skill, A2 / AC-2 Metric, A3 / AC-3 Application/Tab and A4 / AC-4 Assistant/Profile **passed** in the synthetic scope |
| Hard gates | C1 isolation and denied side effects, C2 additive migration and protected downgrade, C3 correlated and redacted decision records **passed** in the exercised lanes |
| Runtime basis | [Round 3 reproduction](#overall-phase-3-acceptance-review--round-3-2026-12-07): fresh migrated PostgreSQL single head `0090`, 183 backend tests passed, `typecheck` / `check:i18n` / `build` and 2 targeted Chromium cases passed, `ruff check`, formatting of all 34 changed Python files, architecture gate and `git diff --check` passed; no open P0/P1/P2 runtime finding |
| Scope decision | Evidence-record completeness, full mode/readiness matrix, shared decision/audit profile and redacted export, candidate SHA/CI provenance, and evidence/governance findings are excluded and not registered |
| OA disposition | OA-1 (A1 service path) and OA-3 (A3 release binding) closed for the synthetic candidate; OA-4 (owner stage acceptance) closed by this decision; OA-2 production Metric source, protected unit, audience, disclosure floor and overlapping-report policy is reclassified as a production-activation input and is not a stage-acceptance blocker |
| Not included | Positive production Metric data population and durable real-source evidence — a separate production-activation gate |
| Production activation | **Not granted by this verdict**; separate approval requires the production Metric source policy and an explicit activation scope. All Phase 3 feature switches remain disabled by default |

Earlier sections preserve the verification history and the pre-signature
verdicts for earlier candidates. The governing development and test review
record is [11 §18](11-development-test-review.md#18-owner-verdict-2026-12-07).
