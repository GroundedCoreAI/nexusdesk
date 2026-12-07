# Phase 3 — Development and Test Review

> Status: **Phase 3 is fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [§18](#18-owner-verdict-2026-12-07). The first and second overall reviews (§§13 and 15) remain historical records for earlier candidates; the third review in §17 verifies the 35-file backend / 40-file backend-plus-frontend candidate and finds A1–A4 and C1–C3 evidenced with no P0/P1/P2 runtime finding. Production activation is a separate approval and is not granted by the acceptance verdict.
> Created: 2026-12-07 (Asia/Shanghai); Updated: 2026-12-07 (Asia/Shanghai) — §10 records the Metric increment re-review, §12 the review-follow-up remediation candidate, §§13 and 15 the earlier overall acceptance verdicts, §17 the third overall acceptance review and §18 the owner's final verdict. Sections 1–9 remain bound to the December 6 candidate.
> Verifier: WorkBuddy — independent re-check of the candidate against the phase documents, code and executed tests.
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md), [technical design](03-technical-design.md), [test plan](04-test-plan.md), [acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md), [acceptance report](07-acceptance-report.md), [implementation breakdown](08-implementation-breakdown.md), [requirements review](09-requirements-review.md), [independent review](10-independent-review.md), [slice readiness](slice-readiness.md), [shared decision contract](../shared-decision-contract.md), [README](../README.md) and the owner scope decision recorded in [Phase 2 07 §12](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Candidate: uncommitted local working tree on `feat/authorization-phase-3-additional-resources`, base `17f2355f5851e6c87569870d64181b8d7c03811e`. No candidate commit exists. Migration head `0090_application_tab_grants` for the current candidate; earlier sections retain their recorded head.
> Code fingerprint: current candidate `8e1652dc8e8ef3f62caae96ba9b8aa7f3bd0016be65548610b5248010ae380e5`, computed over the 13 changed/new backend files as sorted `path + NUL + 32-byte SHA-256(file)` and hashed again. The earlier candidate assessed in §§1–9 was `b47726657e8ab32e3354a4438f77d1ba75e2d5c3a8bf4ccdac709409f6d245af` over 11 backend files and reproduced the digest in [06 §Appendix](06-test-report.md#appendix--reproduction-and-output). The new digest is re-verified in §10; the appendix digest remains a historical record of the December 6 candidate.
> Code fingerprint (review remediation): `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726` over 13 backend files. The only backend change since `8e1652dc…` is the Assistant/Profile test file; all implementation files retain their earlier timestamps. Re-verified in §12.
> Code fingerprint (Round 2 acceptance): `db8595244196917cb1a2d0be8a7bdb05dbdca4a2960e10320a47fb10bd67a38f` over 18 backend files. The delta was the A1 offline contract adapter, publication/current-version support and their integration test. Re-verified in §15.
> Code fingerprint (current acceptance round): `0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839` over 35 backend files; the 40 backend-plus-frontend files hash to `c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911`. Adds the three grant migrations and the A1/A2/A3 serving paths. Re-verified in §17.
> Scope: requirement completeness, implementation coverage, reproduced test evidence and readiness for acceptance. No repository code or committed test was changed; verification used a freshly created, migrated PostgreSQL database. Finding IDs are phase-local `DTR-*`; none is open.

## Distinction from the other reviews

| Document | What it is | What it is not |
|---|---|---|
| [09-requirements-review.md](09-requirements-review.md) | Owner conclusion: **"Requirements review passed — development authorized"** (2026-12-05). Closes the requirements-review / freeze gate. | Not an acceptance verdict, not test evidence, not production approval. |
| [10-independent-review.md](10-independent-review.md) | Independent requirements and architecture-alignment review (Rounds 1–3). Pre-development technical history. | Not development or test evidence; does not assess the built candidate. |
| [06](06-test-report.md) / [07](07-acceptance-report.md) | Executed test evidence and a local functional self-acceptance verdict: A4 passed, A1–A3 pending. | Not an owner signature; not production enablement. |
| **This [11-development-test-review.md](11-development-test-review.md)** | Independent verification of the built candidate: requirement-to-code traceability, reproduced evidence, findings and closure conditions. | Not an owner acceptance verdict and not production activation. |

## 1. Verdict

**A4 synthetic slice: complete in the executed scope. Phase 3: not complete — A1, A2 and A3 are pending by their own readiness records.** The 2026-12-07 candidate adds an internal Metric disclosure increment, separately assessed in [§10](#10-re-review-of-the-2026-12-07-metric-disclosure-increment); sections 1–9 below remain bound to the earlier Assistant/Profile candidate.

| Dimension | Result |
|---|---|
| Executed tests | **152 passed, 75 warnings** across ten modules; reproduced on a fresh database. No skips, no failures. |
| Requirement coverage | FR-4 / AC-4 **evidenced** for the approved synthetic scope. FR-1–FR-3 remain unimplemented pending separate slice decisions. |
| Acceptance criteria | **A4 / AC-4 evidenced**; A1–A3 **pending implementation**. |
| Hard gates | C1, C2 and C3 **passed in the exercised A4 scope**. Shared profile checks are excluded by owner scope decision. |
| Planned A4 cases | P3-UT-04, P3-IT-04 and the A4 portions of P3-CM-01/02 **passed**; the six tests in `test_authorization_phase_3_profiles.py` were executed with no deselection. |
| Task gates | T0 satisfied by the signed `09`; **T4 implemented and verified**. T1–T3 remain gated on their own readiness decisions. |
| Findings | **No open P0/P1/P2 runtime finding.** Two documentation/coverage observations are recorded outside the acceptance gate. |

The candidate implements the approved HTTP surface, exact publish-version admission, live readiness and revision rechecks, a profile-only runtime fingerprint, and a fail-closed worker restore. The executed suite demonstrates that an allowed Profile does not widen Tool grants and that no new grant resource type or schema revision was introduced. Passing the A4 slice does not provide readiness for Skill, Metric or Application/Tab, and it does not authorize production activation.

## 2. Reproduced evidence

All checks below were re-executed on 2026-12-07 against candidate `b4772665…`. They reproduce — and do not extend — the evidence claimed in [06](06-test-report.md).

| Check | Command / method | Result |
|---|---|---|
| Fresh database | New `pgvector/pgvector:pg17` database, `uv run alembic upgrade head`, then `uv run alembic current` | `0087_knowledge_org_subjects (head)`, single head |
| Ten-module suite | `uv run pytest -q -rs --maxfail=1` over the ten files listed in [06 §Appendix](06-test-report.md#appendix--reproduction-and-output), with `TEST_DATABASE_URL` and `AGENT_DATABASE_URL` on the fresh database | `152 passed, 75 warnings in 77.52s` (06 records 76.76s); no skips |
| New suite only | Included in the command above: `tests/test_authorization_phase_3_profiles.py` | 6 tests: 3 pure, 3 PostgreSQL; all passed |
| Lint | `uv run ruff check src tests` | `All checks passed!` |
| Formatting (changed files) | `uv run ruff format --check` on the ten changed Python files | `10 files already formatted` |
| Formatting baseline | `uv run ruff format --check src` / `... tests` | 52 / 65 pre-existing files flagged; consistent with 06 R1, which records the `src` figure. No changed file is affected. |
| Architecture gate | `uv run python ../scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Candidate fingerprint | Sorted 11 backend paths with path + NUL + binary SHA-256, then SHA-256 | `b4772665…`, identical to [06](06-test-report.md#appendix--reproduction-and-output) |
| Warning attribution | Captured pytest warning summary | All 75 warnings are the existing Alembic `prepend_sys_path` deprecation |

Fingerprint reproduction:

```sh
cd /Users/jackchow/Documents/CodeLib/nexusdesk
python3 - <<'PY'
import hashlib, subprocess
paths = [l[3:] for l in subprocess.check_output(
    ['git', 'status', '--porcelain'], text=True).splitlines()]
paths = [p for p in paths if p.startswith('backend/')]
h = hashlib.sha256()
for p in sorted(paths):
    h.update(p.encode()); h.update(b'\0')
    h.update(hashlib.sha256(open(p, 'rb').read()).digest())
print(h.hexdigest())
PY
```

## 3. Requirement-to-implementation traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| FR-4 / AC-4 — published Profile discovery and exact-version admission | `business_capabilities/agent_config/profiles.py:32-50` (published, enabled, ReAct and Tool-available projection); `:61-132` (exact scope, role, live revision, version and shadow rules); `:134-200` (discovery, locked selection); `core_platform/agent_runtime/schemas.py:12-24` (`AssistantProfileRef`, `assistant_profile_fingerprint`); `core_platform/agent_runtime/admission.py:22-181` (profile branch in the same transaction as queueing); `applications/customer_service/runtime_routes.py:81-93` (`GET /api/v1/assistant-profiles`, `no-store`) | `test_profile_contract_requires_exact_version_and_authorized_scope`; `test_published_profiles_and_runtime_tool_boundary`; `test_off_mode_does_not_enable_explicit_profile`; `test_shadow_keeps_profile_closed_and_preserves_legacy_admission` | **Evidenced.** Draft, archived, foreign, disabled-model, disabled-Tool and stale versions are denied; discovery exposes only id, version and name. |
| FR-4 — no independent grant or Tool widening | `profiles.py:180-200` (snapshot only after version proof); `admission.py:120-160` (selected snapshot replaces the agent, no grant write); `settings.py:653-668` and `profiles.py:102-109` (live readiness); `tool_gateway/registry.py:28-40` (published Tool projection reused) | `ticket_lookup` model call receives `GRANT_DENY`, Ticket handler awaited zero times; non-TOOL grant row count is zero; `matched_grant_ids == []` on the allow decision | **Evidenced.** Profile is a derived view, not an authority source. |
| Design — worker recheck and version fencing | `core_platform/agent_runtime/worker.py:200-222` (`protected_run_check` before runtime construction; profile fingerprint expectation); `applications/platform_runtime/runtime_composition.py:1557-1611` (composed profile + knowledge guard); `ledger.py:22-71` (optional connection for same-transaction audit) | Queued v1 Run after v2 publication fails with `RESOURCE_VERSION_MISMATCH`; revision change before worker start gives `AUTHORIZATION_REVISION_CHANGED`; mode-off gives `PROFILE_DENY`; audit fault unwinds Run and conversation; profile fingerprint differs from the worker fingerprint | **Evidenced** for the executed version/revision/mode changes. |
| Design — default-off lane and exact scope | `settings.py:32-34,653-668`; `.env.example` new profile settings; `runtime_composition.py:446-454` (rollout fields excluded from legacy fingerprint) | Settings default and `PROFILE_ENFORCE_NOT_READY` validation; off and shadow discovery/selection deny uniformly while legacy runs still queue; pre-feature fingerprint equality asserted | **Evidenced.** |
| FR-1 / FR-2 / FR-3 | No Skill query adapter, Metric catalog/query service, Application/Tab route or `M-RESOURCE-TYPES` migration in the candidate | Cases awaiting their candidates are listed in [06 §Cases awaiting their candidates](06-test-report.md#cases-awaiting-their-candidates) | **Out of scope by separate readiness decision.** No evidence claimed here. |

Architecture alignment is retained: no new resource-type migration, no standalone registry, no Profile grant, no change to legacy Agent management, conversation pins or profile-less Run submissions. The [shared decision contract](../shared-decision-contract.md) remains a draft profile and is excluded from the acceptance gate by the standing owner scope decision.

## 4. Acceptance coverage

| Gate | Status in [07](07-acceptance-report.md) | Independent verification |
|---|---|---|
| A1 / AC-1 — Skill query adapter | Pending implementation | **Pending.** No candidate or evidence. |
| A2 / AC-2 — Metric aggregate disclosure | Pending implementation | **Pending.** No candidate or evidence. |
| A3 / AC-3 — Application/Tab release access | Pending implementation | **Pending.** No candidate or evidence. |
| A4 / AC-4 — Profile version and Tool boundary | Passed (local functional self-acceptance) | **Evidenced in the executed scope.** The verdict remains a self-acceptance record; the owner has not signed a separate decision. |
| C1 — isolation and denied side effects | Passed for A4 | **Pass.** Foreign tenant, viewer, archived/draft/stale agents and unavailable dependencies create no protected Run or handler call. |
| C2 — additive migration and rollback | Passed for A4 | **Pass in the exercised scope.** Single head, no new revision, rows retained across mode-off, legacy fingerprint compatibility. |
| C3 — audit and secret boundaries | Passed for A4 | **Pass.** Scoped allow/deny records, metadata-only publication audit, injected ledger failure rollback and payload-redaction assertions. |

Tasks ([08](08-implementation-breakdown.md)): **T0** satisfied by the signed `09`; **T4** implemented and verified; **T1–T3** remain gated on their own approved identity, runtime and reviewed adapter. One slice passing does not activate another.

## 5. Findings

**No DTR finding is open.** The reviewed code paths do not show a security-invariant, data-correctness or regression defect in the A4 scope, and the executed suite reproduces the recorded evidence. Earlier development fixes recorded in [06](06-test-report.md#development-findings-and-residual-items) (fingerprint, uniform shadow denial, lock order, discovery dependency filtering) are present in the candidate and covered by assertions.

The following are recorded for documentation coherence only and are **not** findings under the owner scope decision:

- **OBS-01.** [01](01-business-goals.md) and [02](02-requirements.md) still carry the status line "Draft for requirements review. Implementation and verification have not started", although [03](03-technical-design.md), [06](06-test-report.md), [07](07-acceptance-report.md) and [08](08-implementation-breakdown.md) record the executed A4 slice. This is a stale status header, not an implementation or test gap.
- **OBS-02.** Residual coverage outside the approved synthetic fixture: SSO-provisioned identities, mixed-version deployment with an actual pre-feature worker, pagination `has_more` with more than one profile, non-ReAct configuration exclusion, and a role change between admission and worker start. These are scope limitations also reflected in [06 R2](06-test-report.md#development-findings-and-residual-items); no code defect was observed in the reviewed paths.

## 6. Positive findings

- **Single-transaction admission.** Publication version proof and revision check precede queueing; the allow ledger write shares the admission transaction, so a mandatory audit failure unwinds the Run and conversation.
- **Fail-closed worker.** A profile-only fingerprint prevents older workers from starting profile Runs; mode-off and revision drift both refuse a queued Run before runtime construction.
- **No authority widening.** Selection replaces the resolved agent snapshot without creating grants; the ungranted Tool is denied at the gateway and the business handler is never called.
- **Live readiness and dependency checks.** Enforce mode requires current Phase 1 readiness and Tool enforce; disabled model profiles and unavailable registered Tools disappear from discovery and are refused at admission.
- **No regression.** The affected Phase 0, 1 and 2b suites and existing Agent Config, Skill Library, Service Application and Tool Registry tests pass on the same candidate.
- **Reproducible candidate.** The 11-file digest, migration head, ten-module suite, static gates and patch integrity all reproduce.

## 7. Closure checklist before full Phase 3 acceptance

| ID | Required evidence | Owner |
|---|---|---|
| CL-01 | Skill query adapter: approved identity/version binding, simulation and direct-gateway negative evidence, enumerating contract test and an independent A1 verdict. | Skill and Phase 3 implementation owners |
| CL-02 | Metric: approved catalog/query contract, production disclosure threshold and complementary-query policy, then implementation, tests and an independent A2 verdict. | Data owner and Phase 3 implementation owner |
| CL-03 | Application/Tab: approved method/route and release binding, backing-API parity, then implementation, tests and an independent A3 verdict. | Application and Phase 3 implementation owners |
| CL-04 | If a signed stage verdict is required for A4, record the owner's decision in [07](07-acceptance-report.md). Production activation still requires consumer fingerprint compatibility and a separate rollout approval. | Acceptance owner and rollout owner |

CL-01–CL-03 are separate slice gates, not defects in the A4 candidate. CL-04 is a decision item; production activation is not granted by this review.

## 8. Scope excluded by owner decision

The standing owner scope decision in [Phase 2 07 §12](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) removes evidence- and governance-type points from functional acceptance scope for this and later phases. Accordingly, evidence-record completeness for A/C items, the full mode/readiness matrix, the shared decision/audit profile and redacted export, candidate-commit and CI provenance, and the remediation status of evidence-type findings are **not registered as findings** here. Candidate digest and executed commands are recorded only for reproducibility. Runtime correctness, fail-closed behavior, data isolation and real regressions remain in scope and were verified as above.

## 9. Review record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-07 (Asia/Shanghai) | WorkBuddy independent verification of uncommitted candidate `b47726657e8ab32e3354a4438f77d1ba75e2d5c3a8bf4ccdac709409f6d245af` on a fresh migrated PostgreSQL database: 152 tests, Alembic head, lint, changed-file formatting, architecture gate, patch integrity, full-source formatting baseline and candidate digest reproduced. | **A4 synthetic slice is implementation- and test-complete in the executed scope; Phase 3 remains open for A1–A3. No P0/P1/P2 runtime finding. Owner acceptance and production activation remain separate decisions.** |

This record is bound to candidate `b4772665…`. The updated candidate `8e1652dc…` was re-reviewed in [§10](#10-re-review-of-the-2026-12-07-metric-disclosure-increment); further fingerprint changes require another re-review. This review does not authorize production activation.

## 10. Re-review of the 2026-12-07 Metric disclosure increment

> Candidate: uncommitted local working tree on the same branch and base, fingerprint `8e1652dc8e8ef3f62caae96ba9b8aa7f3bd0016be65548610b5248010ae380e5` over 13 backend files. The only new backend files are `business_capabilities/customer_service/metrics.py` and `tests/test_authorization_phase_3_metric_disclosure.py`; the Assistant/Profile implementation and test files retain their 2026-12-06 timestamps. Sections 1–9 therefore remain valid for A4, and this section assesses the added Metric increment.

### 10.1 Verdict

**The Metric internal disclosure contract is implemented and its executed assertions pass. A2 remains pending because the declared increment contains no HTTP surface, grant persistence, ledger decision, live source binding or audience approval.**

| Dimension | Result |
|---|---|
| Executed tests | **152 passed** in the ten-module regression; **26 passed** for Metric + Profile; **23 passed** for the exact Skill/Entry-point + Application contract node set. No failures or skips. |
| Requirement coverage | FR-4 / AC-4 **unchanged and evidenced**; FR-2 internal k=5 and complementary-disclosure contract **evidenced**; FR-2 serving path **not in scope by documented design**. |
| Acceptance criteria | A4 passed as recorded; **A2 still pending** in [07](07-acceptance-report.md#functional-acceptance); A1 and A3 pending. |
| Task gates | T4 complete; **T2 internal increment complete**; T2 serving adapter and T1/T3 remain gated. |
| Findings | **No new P0/P1/P2 runtime finding.** One additional documentation observation is recorded outside the acceptance gate. |

The increment is deliberately narrow: [03 §Follow-on development contracts](03-technical-design.md#follow-on-development-contracts-2026-12-07) states that it has no HTTP, grant persistence or live data binding. Its passing evidence therefore closes the internal rule question, not the Metric slice.

### 10.2 Reproduced evidence

| Check | Command / method | Result |
|---|---|---|
| Fresh database | New `pgvector/pgvector:pg17` database, `uv run alembic upgrade head`, `uv run alembic current` | `0087_knowledge_org_subjects (head)`, single head |
| Ten-module regression | Same command as [06 §Appendix](06-test-report.md#appendix--reproduction-and-output) | `152 passed, 75 warnings in 84.46s` (06 records 76.76s) |
| Metric + Profile | `uv run pytest -q -rs tests/test_authorization_phase_3_metric_disclosure.py tests/test_authorization_phase_3_profiles.py` | `26 passed, 6 warnings in 9.49s` (06 records 9.44s) |
| Skill/Application baseline | `uv run pytest -q -rs tests/test_authorization_phase_0.py::test_skill_live_query_disabled_even_with_legacy_flag tests/test_authorization_phase_0.py::test_entrypoint_inventory_tracks_gateway_constructors_and_disabled_transport tests/test_service_application_v2_contracts.py` | `23 passed in 1.93s` (06 records 1.88s) |
| Lint | `uv run ruff check src tests` | `All checks passed!` |
| Formatting (changed files) | `uv run ruff format --check` on the 12 changed Python files | `12 files already formatted` |
| Architecture gate / patch | `uv run python ../scripts/check_architecture.py`; `git diff --check` | `architecture gate passed`; clean |
| Candidate fingerprint | Same path + NUL + binary SHA-256 algorithm over 13 backend files | `8e1652dc…0ae380e5`, reproduced |
| Production-caller search | Repository search for `RunCountSnapshot` / `RunStatusCounts` under `backend/src` | Only the definitions in `metrics.py`; **no route, grant, ledger or live source consumer**, consistent with the declared increment |

### 10.3 Metric traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| FR-2 / AC-2 — controlled aggregate and complementary disclosure | `business_capabilities/customer_service/metrics.py:13-23` (k=5 and exhaustive five-status partition); `:25-30` (metric key, version, exact day, only `status` dimension); `:39-50` (exact scope, day and strict query validation); `:52-62` (whole-partition disclosure decision before either projection) | `test_sensitive_partition_denies_total_and_breakdown` for 5/3, 5/4, 4/0 and 0/0; `test_complete_partition_releases_counts_at_threshold` for 5/5 and 5/0; `test_metric_query_rejects_unapproved_shapes`; `test_metric_query_rejects_foreign_scope`; `test_snapshot_rejects_invalid_partition_counts`; `test_snapshot_and_partitions_remain_immutable`; `test_snapshot_requires_the_complete_runtime_status_partition` | **Internal contract evidenced.** A populated group below five blocks both total and breakdown; the same decision applies to both shapes. Strict scope, day, version, measure/dimension and frozen-partition assertions hold. |
| FR-2 serving contract | No HTTP route, grant evaluation, ledger record or source adapter in the candidate; no consumer of `metrics.py` under `backend/src` | [06 §Follow-on results](06-test-report.md#follow-on-results-2026-12-07) explicitly records API, grant, ledger and sealed-source integration as open | **Pending by documented design**, not a defect in this increment. A2 cannot be accepted from these assertions alone. |
| FR-4 / A4 | No change to the December 6 Profile files | The 26-test run includes all six Profile cases; the ten-module regression passes | **Unchanged and re-confirmed.** |

The k=5 floor and sealed daily partition are synthetic fixture values. No production disclosure threshold, source owner, audience or overlapping-report review is asserted by this increment, matching the unresolved owner decisions in [slice readiness](slice-readiness.md#metric--a2).

### 10.4 Acceptance coverage

| Gate | Status | Independent verification |
|---|---|---|
| A2 / AC-2 | Pending in [07](07-acceptance-report.md#functional-acceptance) | **Pending.** P3-UT-02 and the pure contract portion of P3-IT-02 are evidenced; API, grant, ledger, live-source and serving-path evidence remain absent. |
| A4 / AC-4 | Passed | **Re-confirmed.** No code change and all Profile tests pass in both runs. |
| A1 / AC-1, A3 / AC-3 | Pending | **Pending.** No candidate. |
| A4 C1–C3 | Passed for A4 | **Unchanged.** Metric C gates are not applicable until a serving path exists. |

### 10.5 Findings and observations

**No new DTR finding is open.** The disclosed rule fails closed for small populated groups, uses one decision for both projections, rejects alternate shapes and scopes, and preserves partition immutability. No regression was introduced into the A4 or Phase 0/1/2b paths.

Observations outside the acceptance gate, in addition to OBS-01 and OBS-02:

- **OBS-03.** [06 §Appendix](06-test-report.md#appendix--reproduction-and-output) and [07 §Acceptance scope](07-acceptance-report.md#acceptance-scope-and-environment) still bind the December 6 digest `b4772665…`; the December 7 follow-on section does not record a candidate digest. This review records the current digest `8e1652dc…` for reproducibility. Candidate SHA provenance is excluded from functional acceptance by the standing owner scope decision, so this is not a finding.

### 10.6 Updated closure checklist

CL-01, CL-03 and CL-04 from §7 are unchanged. CL-02 is now split:

| ID | Required evidence | Owner |
|---|---|---|
| CL-02a | Authorized Metric source and audience, stable period storage, production disclosure floor and complementary-release policy, and review of overlapping observability reports before any aggregate is served. | Data owner and Phase 3 implementation owner |
| CL-02b | Serving-path integration: HTTP or equivalent governed entry, `METRIC/QUERY` grant resolution, ledger decision, tenant/business/workspace enforcement and end-to-end A2 verdict. | Metric and Phase 3 implementation owners |

CL-02a/CL-02b remain separate gates; passing the internal disclosure contract does not activate A2.

### 10.7 Re-review record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-07 (Asia/Shanghai) | WorkBuddy re-verification of candidate `8e1652dc8e8ef3f62caae96ba9b8aa7f3bd0016be65548610b5248010ae380e5` on a fresh migrated PostgreSQL database: 152 + 26 + 23 tests, single head, lint, formatting of 12 changed Python files, architecture gate, patch integrity, fingerprint and production-caller search reproduced. | **Metric internal disclosure increment is implementation- and test-complete; A4 remains evidenced; Phase 3 is still open for A1, A2 serving path and A3. No P0/P1/P2 runtime finding. Owner acceptance and production activation remain separate decisions.** |

Re-review is required if the candidate fingerprint changes. This review does not authorize production activation.

## 11. Implementation response to the review (2026-12-07)

This section records the implementer's response. The independent review above remains bound to its original candidates.

- **OBS-01 — Addressed.** [01](01-business-goals.md) and [02](02-requirements.md) reflect the signed requirements review, A4 local acceptance, the Metric increment and open serving work.
- **OBS-02 — Supplemental coverage executed.** The [test report](06-test-report.md#review-remediation-verification-2026-12-07) records SSO workbench session issuance, pagination, non-ReAct exclusion, the live role change after admission and the pre-Profile worker compatibility case. External identity-provider callbacks and mixed-version deployment orchestration remain outside the local evidence.
- **OBS-03 — Addressed.** [06](06-test-report.md#follow-on-results-2026-12-07) identifies the earlier Metric candidate `8e1652dc…`. The latest remediation candidate is `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726`. [07](07-acceptance-report.md#review-follow-up-verification-2026-12-07) links the results for the latest candidate.

The targeted regression completed with 174 passing tests, including the temporary previous-worker case. Backend runtime code was unchanged by this remediation. A1–A3 and the separate rollout decision retain their previously recorded status.

## 12. Third review of the review-follow-up remediation candidate (2026-12-07)

> Candidate: uncommitted working tree on the same branch and base, fingerprint `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726` over 13 backend files. All nine modified implementation/config files, both new implementation files and the Metric test retain their earlier timestamps; the sole backend delta from `8e1652dc…` is the added case in `backend/tests/test_authorization_phase_3_profiles.py`. This round verifies the remediation recorded in [06 §Review remediation verification](06-test-report.md#review-remediation-verification-2026-12-07) and [07 §Review follow-up verification](07-acceptance-report.md#review-follow-up-verification-2026-12-07).

### 12.1 Verdict

**The two residual A4 coverage items from §7 are closed in the executed scope: real local-SSO identity with paginated, filtered discovery, and worker-side refusal after a role change; an independently reconstructed old worker also fences Profile Runs. No runtime implementation changed and no new P0/P1/P2 finding was identified. Phase 3 remains open for A1, A3 and the A2 serving path.**

| Dimension | Result |
|---|---|
| Executed tests | **173 passed, 77 warnings** for the repository suite; **23 passed** for the exact Skill/Application baseline nodes; **1 passed** for the reconstructed legacy-worker case. No failures or skips. |
| Requirement coverage | FR-4 / AC-4 **unchanged and re-confirmed**; P3-IT-04 and P3-CM-01 residual assertions now evidenced. FR-1–FR-3 unchanged. |
| Acceptance criteria | A4 / AC-4 remains passed in the synthetic scope; A1–A3 pending. |
| Prior observations | OBS-01 and OBS-02 are closed as recorded in §12.4. OBS-03 remains a documentation provenance observation. |
| Findings | **No new DTR finding.** Two evidence-form observations are recorded outside the acceptance gate. |

### 12.2 Reproduced evidence

| Check | Command / method | Result |
|---|---|---|
| Fresh database | New `pgvector/pgvector:pg17` database, `uv run alembic upgrade head`, `uv run alembic current` | `0087_knowledge_org_subjects (head)`, single head |
| Repository suite | Appendix ten modules plus `test_authorization_phase_3_metric_disclosure.py` in one run | `173 passed, 77 warnings in 85.32s` (06 claims 174 including its temporary case, 79 warnings in 83.81s) |
| Baseline regression | Exact Phase 0 Skill/entry-point nodes plus `test_service_application_v2_contracts.py` | `23 passed in 2.18s` |
| Legacy-worker case | Independently reconstructed harness: `RuntimeWorker` source loaded from base commit `17f2355…`, real repository and queue, scripted runtime, one Profile Run and one ordinary Run claimed together | `1 passed in 4.34s`; Profile Run `failed` with `configuration_changed` and zero runtime-construction calls; ordinary Run `completed` with exactly one scripted call |
| Lint / formatting | `uv run ruff check src tests`; changed-file `ruff format --check` | `All checks passed!`; `12 files already formatted` after the temporary harness was removed |
| Architecture / patch | `uv run python ../scripts/check_architecture.py`; `git diff --check` | `architecture gate passed`; clean |
| Candidate fingerprint | Same path + NUL + binary SHA-256 algorithm over 13 backend files | `798959fa…0e38726`, reproduced |
| Working-tree cleanup | Temporary reconstruction harness deleted after execution | No audit file remains in the repository; status matches the 13 backend files and phase documents |

The reported `174 passed` and the reproduced `173 + 1` reconcile exactly; the claim's single combined invocation was not re-executed because the temporary case is not present in the working tree. The reconstruction is recorded above rather than treating the uncommitted harness as repository evidence.

### 12.3 Follow-up traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| P3-IT-04 — SSO, pagination and engine filter | Unchanged `profiles.py`; its query uses `COALESCE(v.config #>> '{engine,engine_id}', 'react')='react'` and derives `has_more` from a `page_size + 1` query | `test_sso_profile_pagination_engine_filter_and_role_change` issues a real workbench session through the local enterprise identity service, walks a two-profile catalog at `page_size=1` (`has_more` true/false/empty page), seeds a non-ReAct v1 snapshot with a valid model binding, and confirms it is absent from all pages and denied on explicit submission | **Evidenced.** The seeded `codex` engine value exercises the filter independently of the model join. External identity-provider callbacks remain outside scope. |
| P3-CM-01 — role change and old worker | Unchanged admission, worker and fingerprint code | The same test demotes the SSO operator after admission: the session returns 401 and the queued Run fails with `PROFILE_DENY` and zero `for_run` calls. The reconstructed base-commit worker refuses the Profile Run at the fingerprint guard and still completes an ordinary Run | **Evidenced.** Fail-closed behavior is confirmed on both the current worker after a role change and an actual pre-feature worker implementation. |
| FR-4 / A4, FR-2 internal rule | No implementation change; A4 files and `metrics.py` retain earlier timestamps | The 173-test suite includes all seven Profile tests and the Metric disclosure suite | **Unchanged and re-confirmed.** |

### 12.4 Closure of prior observations

- **OBS-01 closed.** `01-business-goals.md` and `02-requirements.md` now carry implemented/verified status headers aligned with [06](06-test-report.md) and [07](07-acceptance-report.md), rather than the December 5 "not started" text.
- **OBS-02 closed for the approved synthetic scope.** The added Profile case covers local SSO identity, multi-page `has_more`, non-ReAct exclusion and a role change between admission and worker start; the reconstructed harness covers an actual pre-feature worker. Full production mixed-version orchestration and external IdP callbacks remain outside the local verdict, as stated in [07](07-acceptance-report.md#review-follow-up-verification-2026-12-07).
- **OBS-03 open as provenance only.** [06](06-test-report.md#review-remediation-verification-2026-12-07) and [07](07-acceptance-report.md#review-follow-up-verification-2026-12-07) now bind the current digest `798959fa…`, closing the earlier appendix mismatch for this candidate; the December 6 appendix digest remains historical. Per the standing owner scope decision, digest provenance is not an acceptance finding.

### 12.5 Findings and observations

**No new DTR finding is open.** The remediation affects test coverage and documentation only; no runtime code was altered. The exercised paths remain fail-closed for stale identity, wrong engine, denied roles and pre-feature workers, with no regression in the Metric or Phase 0/1/2b suites.

Observations outside the acceptance gate:

- **OBS-04.** The legacy-worker compatibility case is described as a temporary harness and is not committed. It was independently reconstructed for this review and passed, but the repository does not permanently protect that regression.
- **OBS-05.** The reported single-run `174 passed` count could not be re-executed verbatim because the temporary case is absent; the repository suite and the reconstructed case were executed separately and reconcile to the same total. Neither observation is a functional defect and neither is registered as a finding under the standing owner scope decision.

### 12.6 Current closure checklist

CL-01, CL-02a, CL-02b, CL-03 and CL-04 from §§7 and 10.6 are unchanged. The §7 residual-coverage items CL-05 (SSO/pagination/engine/role change) and CL-06 (old-worker fencing) are now evidenced by the executed Profile case and the reconstructed harness; production orchestration and owner activation remain outside this review. Passing these A4 follow-ups does not activate A2, A1 or A3.

### 12.7 Third-round review record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-07 (Asia/Shanghai) | WorkBuddy re-verification of candidate `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726` on a fresh migrated PostgreSQL database: 173 repository tests, 23 exact baseline tests, an independently reconstructed pre-feature worker case, single head, lint, formatting, architecture gate, patch integrity, fingerprint and documentation reconciliation reproduced. | **Review-follow-up remediation is implementation- and test-complete in the executed synthetic scope; A4 remains evidenced with prior residual coverage closed. Phase 3 is still open for A1, A3 and the A2 serving path. No P0/P1/P2 runtime finding. Owner acceptance and production activation remain separate decisions.** |

Re-review is required if the candidate fingerprint changes. This review does not authorize production activation.

## 13. Overall Phase 3 acceptance verdict (2026-12-07)

> This section mirrors the formal record in [07 §Overall Phase 3 acceptance review](07-acceptance-report.md#overall-phase-3-acceptance-review-2026-12-07). It performs no new verification: the candidate fingerprint remains `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726` and the §12 evidence is unchanged.

**Verdict: Phase 3 overall acceptance is NOT PASSED and cannot be signed as accepted.** Only A4 in the approved synthetic scope is functionally accepted; A1, A2 and A3 remain pending with no implementation candidate or end-to-end acceptance evidence.

| Gate | Verdict in the overall acceptance review | Basis in this review |
|---|---|---|
| A1 / AC-1 | Pending — not accepted | Entry-point inventory only; no `SKILL/USE` grant path or P3-IT-01 capture (§§3, 10.6, 12.6) |
| A2 / AC-2 | Pending — not accepted | Internal disclosure contract evidenced in §10; no governed serving path, `METRIC/QUERY` grant, ledger, source or audience |
| A3 / AC-3 | Pending — not accepted | Route/release inventory only; no server-owned release binding or P3-IT-03 capture |
| A4 / AC-4 | Passed, synthetic scope only | §§1–9, re-confirmed in §§10 and 12 with three independent verifications |
| C1 / C2 / C3 | Passed for A4 only; not applicable to pending slices | §§4 and 10.4; no applicable evidence for A1–A3 |

Under [05 §Hard gates and manual checks](05-acceptance-plan.md#hard-gates-and-manual-checks), pass requires evidenced applicable A/C items and no open P0/P1; missing evidence remains pending. Three of four functional gates are therefore unmet despite the absence of runtime defects.

The formal record states that the owner has not signed the stage, the earlier requirements-review conclusion is a kickoff gate rather than acceptance, and production activation is not authorized. Its closure conditions are OA-1 through OA-4 in [07](07-acceptance-report.md#conditions-for-a-subsequent-overall-acceptance): A1 serving path, A2 owner decision and governed serving path, A3 published release binding and permission decisions, and per-slice C-gate evidence followed by an explicit owner stage-acceptance decision. This review does not substitute for that signature or for production enablement.

## 14. Implementation response to overall acceptance (2026-12-07)

The implementation addressed the publication prerequisite for OA-1. The scoped offline ticket adapter now produces a valid draft contract test through the existing API. The existing publication and rollback readiness paths recognise that synthetic binding. The [executed integration and regression evidence](06-test-report.md#a1-publication-code-verification-2026-12-07) and [acceptance disposition](07-acceptance-report.md#a1-code-follow-up-to-overall-acceptance-2026-12-07) apply to the new candidate. Section 13 remains the independent record for the previously reviewed candidate.

## 15. Second overall Phase 3 acceptance review (2026-12-07)

> Mirrors the formal [Round 2 acceptance record](07-acceptance-report.md#overall-phase-3-acceptance-review--round-2-2026-12-07). No code was changed by this review. Candidate `db8595244196917cb1a2d0be8a7bdb05dbdca4a2960e10320a47fb10bd67a38f` (18 backend files) was executed on a fresh migrated PostgreSQL database at single head `0087_knowledge_org_subjects`.

**Verdict: Phase 3 overall acceptance remains NOT PASSED.** A1 has advanced to a verified publication and exact active-version prerequisite, but the governed live execution path is still absent; A2 and A3 are unchanged; only A4 is accepted in the synthetic scope.

| Gate | Verdict | Independent verification |
|---|---|---|
| A1 / AC-1 | Pending — not accepted | `reviewed_query.py` enforces the scoped `ticket-lookup-query` v1 contract, published-version join, digest and version; the API test covers offline contract test, scope gating, invalid input/output, v1→v2 mismatch, rollback v3, preserved historical read and zero live dependency calls. Source search finds no `SKILL/USE` grant resolution, Worker dispatch, independent `TOOL/INVOKE` decision or execution capture. |
| A2 / AC-2 | Pending — not accepted | Unchanged internal disclosure contract only; no governed serving path. |
| A3 / AC-3 | Pending — not accepted | Unchanged route/release inventory only. |
| A4 / AC-4 | Passed, synthetic scope only | Unchanged implementation; seven Profile tests pass in the 174-test run. |
| C1 / C2 / C3 | Passed for A4 only | A1 offline captures are prerequisite evidence, not applicable live-path C gates. |

Reproduced evidence: appendix suite plus Metric `174 passed, 78 warnings in 86.58s`; Skill API/contracts plus two Phase 0 guards `44 passed, 35 warnings in 20.16s`; exact baseline `23 passed in 1.86s`; lint, formatting of 17 changed Python files, architecture gate and patch check passed. No P0/P1/P2 runtime finding was identified.

OA-1 is partially advanced but not closed; OA-2, OA-3 and OA-4 remain open. The owner has not signed the stage and production activation is not authorized. This section does not substitute for either decision.

## 16. Implementation response to Round 2 (2026-12-07)

Sections 13 and 15 preserve the reviews of their respective candidates. Both found that release selection alone did not exercise the required authorization decisions. This candidate implements the three missing execution paths.

- **OA-1.** The authenticated Profile Run reaches the PostgreSQL queue, Worker and reviewed ticket handler only with independent Skill USE and Tool INVOKE decisions. The immutable Skill publication UUID prevents an old grant or queued Run from authorizing a recreated Skill. The Worker denies dispatch if the authorization revision changes between the Tool and Skill evaluations. Generic Skill simulation and direct gateway dispatch retain their existing denied behavior.
- **OA-2.** The governed Metric HTTP route checks the Metric grant and writes the decision before returning data. The fixed synthetic partitions prove that both result shapes suppress the 5+3 case and that the approved 5+5 case returns only aggregates. A production data-owner decision on the population, protected unit, exposure audience, disclosure floor and overlapping reports remains open.
- **OA-3.** Application discovery and the backing Experience endpoint require the server-owned release UUID and the Application and Tab grants. Non-editors cannot recover the payload from draft, preview or historical representations. An application with grant history remains protected after disabling the feature and clearing its activation target.
- **OA-4.** The [test report](06-test-report.md#round-2-remediation-test-results-2026-12-07) identifies the local candidate and executed cases. The [acceptance report](07-acceptance-report.md#round-2-remediation-functional-acceptance-2026-12-07) records local functional dispositions and the decisions still reserved for the owner.

This is the development response for the local candidate. The earlier independent review sections retain their original verdicts.

## 17. Third overall Phase 3 acceptance review (2026-12-07)

**Candidate and scope.** The reviewed candidate is the 35-file backend / 40-file backend-plus-frontend local working tree with fingerprints `0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839` and `c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911`. It supplies the three execution paths that §§13 and §15 found missing: Skill/Tool dual decisions at Worker dispatch, a governed sealed Metric HTTP route, and a server-owned release/Tab decision shared by discovery and the backing API.

**Reproduced evidence.** Fresh PostgreSQL database migrated to the single head `0090_application_tab_grants`; `183 passed, 83 warnings in 109.35s` for the complete reported backend suite; `2 passed in 6.1s` for the two targeted Chromium cases after `typecheck`, `check:i18n` (4,208 translations) and `build` passed; `ruff check`, formatting of all 34 changed Python files, architecture gate and `git diff --check` passed. The first browser attempt failed only because the local `node_modules` lacked the lockfile's Rollup native binary and had an older Playwright browser cache; restoring the lockfile versions and installing that exact optional module resolved the environment issue without changing tracked files. No P0/P1/P2 runtime finding was identified.

**Traceability.** AC-1 is met by immutable publication binding, stale-release refusal at admission and Worker, independent SKILL/USE and TOOL/INVOKE decisions, revision-change denial and preserved simulation/direct-gateway negatives. AC-2 is met by the scoped sealed snapshot, exact metric identity/day/dimension checks, complementary-disclosure denial for 5+3, aggregate-only release for 5+5 and redacted decisions. AC-3 is met by one server decision for discovery and the backing GET, immutable release matching, paired APPLICATION/TAB grants, and no-disclosure behavior across versions, list, preview and copied browser routes. AC-4 remains evidenced by the earlier Profile suite in the full run. C1–C3 are covered by scope negatives with zero handler calls, additive migrations with protected downgrade, and correlated/redacted decision records.

**Verdict.** All applicable A1–A4 and C1–C3 criteria are evidenced in the synthetic scope. Local functional acceptance passes; the owner signature and production activation were still pending at the time of this review. OA-1 and OA-3 were closed for this candidate; OA-2 and OA-4 were open. This section mirrors the formal record in [07 §Overall Phase 3 acceptance review — Round 3](07-acceptance-report.md#overall-phase-3-acceptance-review--round-3-2026-12-07) and adds no new verification after that record. The owner subsequently signed the stage in §18; this section is retained as the historical pre-signature review.

## 18. Owner verdict (2026-12-07)

Acceptance owner **JackChow** decided on 2026-12-07 (Asia/Shanghai) that
Phase 3 is **fully passed**. This closes the stage-acceptance gate for the
35-file backend / 40-file backend-plus-frontend candidate with fingerprints
`0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839` and
`c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911`, verified
in §17. The evidence- and governance-type points removed from functional
acceptance scope by the [Phase 2A owner decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06)
remain excluded; they are not registered as findings.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 3 Additional resources (A1–A4, C1–C3) |
| Acceptance owner | **JackChow** |
| Date | 2026-12-07 (Asia/Shanghai) |
| Runtime basis | §17 reproduction: fresh migrated PostgreSQL single head `0090`, 183 backend tests passed, `typecheck` / `check:i18n` / `build` and 2 targeted Chromium cases passed, `ruff check`, formatting of all 34 changed Python files, architecture gate and `git diff --check` passed; no open P0/P1/P2 runtime finding |
| Gate outcome | A1 / A2 / A3 / A4 and C1–C3 **passed** in the synthetic scope; all finding IDs `DTR-*` closed |
| Scope decision | Evidence-record completeness, full mode/readiness matrix, shared decision/audit profile and redacted export, candidate SHA/CI provenance, and evidence/governance findings excluded and not registered |
| OA disposition | OA-1, OA-3 and OA-4 closed; OA-2 reclassified as a production-activation input and not a stage-acceptance blocker |
| Production activation | **Not granted by this verdict**; separate approval. All Phase 3 switches remain disabled by default |

The formal record is [07 §Owner acceptance verdict — Phase 3 fully accepted](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). Sections 1–17 are retained as verification history.
