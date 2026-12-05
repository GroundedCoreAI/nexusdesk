# Phase 1 — Development and Test Review

> Status: Re-review complete; owner signed full acceptance on 2026-12-05 with documented evidence limits (§10).
> Created: 2026-12-05 (Asia/Shanghai)
> Owner: JackChow
> Verifier: WorkBuddy verification against the local working tree
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md), [technical design](03-technical-design.md), [test plan](04-test-plan.md), [acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md), [acceptance report](07-acceptance-report.md), [implementation breakdown](08-implementation-breakdown.md), [requirements review](09-requirements-review.md).
> Original candidate: branch `codex/authorization-phase-1` on integration `2ada9dd5c7918f1e521418bc8a870b52ca6c324f`; backend candidate SHA-256 `23cfdd030a2d63fd85e5cc521cdec04591a2c4cbfd7b1000723053cf48a8b1b6`.
> Re-reviewed candidate: same branch and base; backend candidate SHA-256 `87a6c3408bb1ebb403b34b1e65c5035bff793fe9225e4ca0b31cbe4861ab5027`.
> Scope: requirement completeness, implementation coverage, executed test evidence, and readiness for acceptance.

## 1. Verdict

**Original verdict (superseded by §10): not acceptance-complete.** The implementation was coherent and the executed suite reproducible, but the original candidate lacked deployed enforce readiness, the full five-check/non-read matrix across `off`/`shadow`/`enforce`, and complete snapshot-freshness and fault-injection evidence. The internal enforce seam could not close A3, A5, C1 or C3.

Current verdict: **Accepted by the owner as a full pass with documented evidence limits.** All original P1/P2/P3 findings are closed or downgraded to evidence limits, no P0/P1 defect remains, and the re-reviewed suite passes. The owner signed the acceptance report on 2026-12-05 (`07-acceptance-report.md`); this review remains verification evidence rather than the acceptance record.

## 2. Reproduced evidence

| Check | Result | Evidence |
|---|---|---|
| Candidate identity | Match | Recomputed SHA-256 from the binary backend diff plus sorted untracked backend path/content entries equals `23cfdd03...`. |
| Phase 1 suite from `06` | `127 passed, 20 warnings in 45.70s` | Fresh PostgreSQL 17 database at `0084_authorization_grants`; full command in `06-test-report.md` executed locally. |
| Lint | Pass | `uv run ruff check src tests migrations/versions/0084_authorization_grants.py` |
| Formatting | 14/14 changed Python files pass | `ruff format --check` on all modified and untracked Python files. |
| Architecture gate | Pass | `scripts/check_architecture.py` |
| Patch integrity | Pass | `git diff --check` |
| Migration graph | One head, `0084_authorization_grants` | `alembic heads` and clean upgrade in a disposable database. |

The test environment used synthetic data, local ASGI clients, a fake model, a writable pytest temporary directory, and the existing isolated `pgvector/pgvector:pg17` Docker instance. No production seed, production mode change, or production credential was used.

## 3. Requirement-to-implementation traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| FR-1 readable resource mapping | `backend/src/agent_platform/core_platform/authorization/resources.py:9-41` validates the exact key grammar, resolves one active reviewed mapping and rejects invalid, unavailable, ambiguous and version-mismatched keys. | `P1-UT-01`, `P1-IT-01` via `test_exact_query_resource_rejects_invalid_candidates`, `test_reviewed_ticket_resource_resolves`, `test_resource_mapping_rejects_disabled_or_ambiguous`. | Core resolver pass; the full runtime mapping-failure matrix remains partial. |
| FR-2 grant persistence and provisioning | `backend/migrations/versions/0084_authorization_grants.py:12-74`; `backend/src/agent_platform/core_platform/authorization/repository.py:21-279`; `backend/src/agent_platform/applications/customer_service/grant_routes.py:37-80`. HTTP seed/create/revoke is admin-authenticated, idempotent and audited. | `test_scoped_grant_lifecycle`, `test_authenticated_seed_and_live_shadow`, `test_packaged_seed_matches_approved_manifest`. | Pass with HTTP transport. The planned CLI remains outstanding. |
| FR-3 cumulative query authorization | `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py:190-270` applies IAM, policy, baseline scope, resource resolution, live grant evaluation and ledger write. DENY precedence is in `backend/src/agent_platform/core_platform/authorization/repository.py:214-220`. | Phase 0 permission/policy tests plus `test_authenticated_seed_and_live_shadow`; enforce branch uses an internal mode override. | Partial. Deployed enforce is unavailable and the complete matrix is open. |
| FR-4 snapshot freshness | `backend/src/agent_platform/core_platform/authorization/bindings.py:28-29` carries `authorization_revision` and `authorized_at`; `backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py:25` exposes an optional TTL; migration triggers advance tenant revision on role/enabled and published-version changes. | `test_authenticated_seed_and_live_shadow` verifies live role/grant revision and internal expiry. | Partial. UI-open/concurrent-run/config/resource mutation cases are not fully evidenced. |
| FR-5 shadow and rollback | `backend/src/agent_platform/core_platform/authorization/shadow.py:10-23`; `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py:260-270`; guarded downgrade in `backend/migrations/versions/0084_authorization_grants.py:77-94`. | `test_shadow_comparison_taxonomy`, `test_phase_one_clean_downgrade_and_reupgrade`, shadow comparisons in the authenticated seed test. | Partial. Deployed readiness, fault injection and full mismatch injection remain open. |

The approved allowlist contains only `tool:customer.ticket.lookup` v1 for `viewer` and `operator`, approved by JackChow effective 2026-12-05 (`08-implementation-breakdown.md:29-35`, `allowlist.yaml`). Knowledge search, sample operations status and alert query candidates remain explicitly excluded pending evidence. This is consistent with the reviewed query-only boundary.

## 4. Acceptance coverage status

| Gate | Status in `07` | Review verdict |
|---|---|---|
| A1 exact mapping | Partial | Partial. Approved key and resolver negatives pass; live runtime mapping matrix incomplete. |
| A2 grant lifecycle | Partial | Partial. HTTP provisioning and lifecycle pass; CLI delivery and full audit fields open. |
| A3 cumulative enforcement | Partial | Partial. Internal enforce seam is not a deployed enforce exercise. |
| A4 snapshot freshness | Partial | Partial. Revision and expiry pass; UI-open, concurrent resume and config/resource mutations open. |
| A5 shadow/cutover | Pending | Pending. Taxonomy unit cases pass; readiness, injected mix-up/bypass and end-to-end cutover open. |
| A6 grant isolation | Pass with runtime seam | Pass with seam. Cross-scope denial and decision-record assertions are present. |
| C1 no leakage | Pending | Pending because A3/A4 evidence is incomplete. |
| C2 migration/rollback | Pass with runtime seam | Pass with seam. Clean upgrade, guarded downgrade and flag rollback retain data. |
| C3 trust/audit/fail-closed | Pending | Pending because deployed enforce and complete audit assertions are missing. |

## 5. Findings

### DTR-01 — Deployed `enforce` is unavailable [P1]

**Location:** `backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py:642-646`; `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py:260-270`; `06-test-report.md:45-47`; `07-acceptance-report.md:21`.

**Evidence:** Server startup rejects `authorization_mode=enforce` with `ENFORCE_NOT_READY`. Tests exercise the enforce branch by mutating the ledger mode on an in-memory fixture. No server-side readiness marker or controlled transition exists.

**Impact:** A3, A5, C1 and C3 cannot be closed. Shadow can be evaluated, but cutover to enforce is not a deployed capability.

**Required closure:** Implement the Phase 1 readiness state described in FR-5, transition shadow → enforce through an authenticated/admin path, test rollback to `off`, and update settings validation so a ready candidate can start in enforce.

### DTR-02 — Deployed shadow classification cannot emit all taxonomy values [P1]

**Location:** `backend/src/agent_platform/core_platform/authorization/shadow.py:10-23`; `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py:262-263`.

**Evidence:** The production call passes `baseline_allowed=True` and leaves `scope_matches` and `passed_boundaries` at their defaults. Therefore deployed classification can produce only `MATCH`, `EXPLAINABLE_EXTRA_DENY` or `UNEXPLAINED_NEW_ALLOW`. `PRINCIPAL_SCOPE_MIXUP` and `BYPASS` are only covered by isolated unit inputs.

**Impact:** A5 requires injection of principal/scope mix-up and bypass scenarios; current runtime evidence cannot produce those classifications.

**Required closure:** Propagate actual scope and boundary signals into `classify_candidate`, add integration scenarios for mix-up and bypass, and assert the ledger records the resulting classification.

### DTR-03 — Cumulative and non-read matrices are incomplete [P1]

**Location:** `06-test-report.md:27`, `:33`, `:39`; `02-requirements.md:92`.

**Evidence:** P1-UT-03, P1-IT-03 and P1-CM-03 are partial. Existing Phase 0 tests cover permission and policy failures; the internal enforce test covers allow and revoke. The complete five-check matrix, proposal/write/approval fixture across all modes, and live inventory are not fully exercised.

**Impact:** AC-3 and C1 cannot be judged complete.

**Required closure:** Add a matrix test covering each check failure, the positive query, `P1-FIX-NONREAD`, and off/shadow/enforce outcomes, with zero handler calls and decision records for every denial.

### DTR-04 — Snapshot freshness matrix is incomplete [P1]

**Location:** `06-test-report.md:28`, `:34`; `02-requirements.md:93`; `backend/migrations/versions/0084_authorization_grants.py:55-74`.

**Evidence:** Role/grant revision and internal expiry have evidence. UI-open timing, two concurrent runs, config mutation, resource disablement and full revision-boundary behavior remain open. Revision triggers cover role/enabled and agent published version only.

**Impact:** AC-4 and C1 remain partial.

**Required closure:** Complete the AC-4 scenario set and either add revision triggers for resource/config mutations or document and test an equivalent authoritative revalidation path.

### DTR-05 — Planned CLI provisioning is outstanding [P2]

**Location:** `03-technical-design.md:37`; `06-test-report.md:43-44`; `07-acceptance-report.md:18`.

**Evidence:** The candidate implements authenticated HTTP endpoints. The CLI described in the planning baseline is not delivered.

**Impact:** A2 remains partial if CLI is a required transport. If HTTP-only provisioning is accepted, the requirement/design should be amended explicitly.

**Required closure:** Deliver and test the CLI, or record an owner-approved design decision that HTTP is the initial management transport and CLI is deferred.

### DTR-06 — Audit-field evidence is partial [P2]

**Location:** `06-test-report.md:38`; `05-acceptance-plan.md:31`; `backend/src/agent_platform/core_platform/authorization/repository.py:97-113`, `:264-277`.

**Evidence:** Representative management audit and decision records are asserted, but per-outcome completeness of actor, tenant, subject, resource, action, effect, reason, outcome and timestamp is not fully tested.

**Impact:** C3 cannot be closed on complete audit evidence.

**Required closure:** Add assertions for the full required field set on accepted and rejected create/seed/revoke outcomes and on decision records.

### DTR-07 — Module paths drift from the implemented layout [P2]

**Location:** `03-technical-design.md:17-18`; `08-implementation-breakdown.md:17-18`.

**Evidence:** The tables still list planned `authorization/service.py` and `authorization/snapshots.py`. The candidate implements those responsibilities in `bindings.py`, `repository.py`, `platform_tools.py` and `shadow.py`.

**Impact:** Task traceability and future maintenance are misleading, though functionality is present.

**Required closure:** Update T3/T4 and the change overview to name the implemented files, with integration points retained separately.

### DTR-08 — Documentation typo in revision contract [P3]

**Location:** `03-technical-design.md:29`.

**Evidence:** The sentence "if the revision differs from the run baseline" starts with a lowercase letter after a period.

**Impact:** Cosmetic only.

**Required closure:** Capitalize the sentence during the next documentation pass.

## 6. Positive findings

- The reviewed allowlist is explicit, versioned, approved and byte-for-byte checked between the documentation artifact and the packaged server copy.
- Grant lifecycle, deny precedence, expiry transition, revocation and tenant revision increment are implemented and directly tested.
- Migration `0084` is additive, has one head, includes the active partial unique index, and refuses destructive downgrade when grant/revision data exists.
- Cross-tenant, cross-business and cross-workspace grant isolation denies before handler execution and writes scoped decision records.
- Shadow preserves the baseline outcome and records candidate reason, matched grant IDs and revision when evaluation is available.

## 7. Closure checklist before acceptance

1. Implement and test deployed enforce readiness and `shadow → enforce → off` cutover/rollback.
2. Propagate scope and boundary signals into shadow classification; inject and assert `PRINCIPAL_SCOPE_MIXUP` and `BYPASS`.
3. Complete the five-check, non-read and all-mode matrix for AC-3.
4. Complete the AC-4 matrix: UI-open, first message, two concurrent runs, config/resource mutation, expiry and revision mismatch.
5. Resolve the CLI question by delivery or an approved HTTP-only decision.
6. Assert complete audit and decision-record fields for accepted and rejected management outcomes.
7. Correct implemented module paths in `03` and `08`, and fix the typo in `03:29`.
8. Re-run the full suite, migration checks and this review against the closed candidate.

## 8. Review record

| Item | Record |
|---|---|
| Owner | JackChow |
| Verification date | 2026-12-05 |
| Verifier | WorkBuddy verification |
| Executed evidence | `127 passed, 20 warnings`; lint, format, architecture, diff and migration gates pass |
| Review decision | Not accepted; P1 closure required |
| Acceptance owner signature | JackChow, 2026-12-05; full pass recorded in `07-acceptance-report.md`. |

This review is verification evidence only. It does not grant Phase 1 acceptance or high-risk production enablement. Production enablement requires a separate approval bound to SHA, tenant scope, evidence and revocation conditions.


## 9. Development response (2026-12-05)

The findings and independent verdict above are retained as the original review.
The follow-up regression returned 132 passed and 25 warnings. The follow-up adds tenant readiness preparation/revocation, authenticated CLI
seed/revoke, live ticket resource enablement, runtime comparison fault injection,
a dispatch matrix, concurrent first-message baselines, and audit assertions.
Implemented file references are corrected in 03 and 08. See the updated
[test report](06-test-report.md) for the follow-up run and the
[acceptance report](07-acceptance-report.md) for remaining gates. This response
does not record owner sign-off or production approval.

## 10. Re-verification after closure (2026-12-05)

### 10.1 Reproduced evidence

| Check | Result |
|---|---|
| Candidate digest | Recomputed `87a6c3408bb1ebb403b34b1e65c5035bff793fe9225e4ca0b31cbe4861ab5027`, matching `06-test-report.md` DTR follow-up. |
| Full Phase 1 command | `132 passed, 25 warnings in 50.28s` on a fresh PostgreSQL 17 database at `0084_authorization_grants`. |
| Lint and format | Ruff check passes; 15/15 changed Python files formatted. |
| Architecture / patch / migration | Architecture gate passes; `git diff --check` clean; single head `0084_authorization_grants`. |

### 10.2 Finding dispositions

| Finding | Disposition | Evidence |
|---|---|---|
| DTR-01 | Closed | `authorization_readiness_id` plus DB-backed `readiness_id`; `test_deployed_readiness_and_rollback` exercises unprepared startup failure, admin preparation, enforce startup, readiness clearing and off restart. Startup and dispatch both check readiness. |
| DTR-02 | Closed | `GrantDecision.scope` and policy-fault signals feed `classify_candidate`; `test_shadow_faults_are_ledgered_and_enforce_blocks` asserts ledgered `PRINCIPAL_SCOPE_MIXUP` and `BYPASS`, with enforce blocking both. |
| DTR-03 | Closed | `test_dispatch_matrix_preserves_query_only_boundary` covers all three modes, IAM, policy, Profile, grant, owner/scope, proposal/write/approval and ledger faults with zero handler calls on denial. |
| DTR-04 | Closed with evidence note | `test_open_and_concurrent_first_messages_capture_independent_baselines` verifies UI-open, publication revision and independent durable baselines; role/grant/resource/TTL evidence is in the seed and dispatch tests. The full two-run resume sequence is composed from Phase 0 retry evidence plus Phase 1 freshness evidence rather than one combined test. |
| DTR-05 | Closed | `authorization_cli.py` plus `test_cli_routes_through_authenticated_api` verifies seed/revoke routing and bearer authentication; backend endpoints are covered with real database mutation. |
| DTR-06 | Closed | Management and decision records are asserted for required fields, accepted/rejected outcomes and protected-field exclusion. |
| DTR-07 | Closed | `03` and `08` now name implemented modules; no `service.py`/`snapshots.py` drift remains. |
| DTR-08 | Closed | Revision-contract sentence is capitalized in `03-technical-design.md:29`. |

### 10.3 Remaining evidence limits

1. **A1 evidence limit (non-gate):** some resource-key negatives are isolated resolver cases rather than live dispatch cases. Positive mapping, ambiguous/disabled keys and manifest parity are covered.
2. **A4 evidence limit (non-gate):** concurrent first-message baselines and individual freshness mutations are covered; the complete two-run resume sequence is composed from separate Phase 0 and Phase 1 evidence.
3. **C1 owner acknowledgement:** hard gate C1 was reviewed by JackChow on 2026-12-05 and is recorded as passed in `07-acceptance-report.md`. No P0/P1 defect is open.

### 10.4 Current acceptance assessment

| Gate | Re-review decision |
|---|---|
| A1 | Partial with non-gate evidence limit |
| A2 | Pass locally |
| A3 | Pass for tested matrix |
| A4 | Partial with composed evidence |
| A5 | Pass locally |
| A6 | Pass locally with runtime seam |
| C1 | Pass (owner acknowledgement recorded 2026-12-05) |
| C2 | Pass locally |
| C3 | Pass for tested outcomes |

The Phase 1 development and test work was accepted by the owner as a full pass on 2026-12-05; the signature is recorded in `07-acceptance-report.md`. Production enablement still requires a separate approval bound to SHA, tenant scope, evidence and revocation conditions.
