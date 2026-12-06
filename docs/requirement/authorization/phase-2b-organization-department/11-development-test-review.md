# Phase 2b — Development and Test Review

> Status: **Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai).** See [§12 Owner verdict](#12-owner-verdict-2026-12-06). Sections 1–11 are preserved verification history bound to their own candidates; the governing acceptance record is [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06).
> Created: 2026-12-06 (Asia/Shanghai)
> Updated: 2026-12-06 (Asia/Shanghai) — added §11 against remediation candidate `59c4bbf782686969…`, migration head `0087_knowledge_org_subjects`.
> Owner: JackChow (requirements review owner; signed `09` on 2026-12-05)
> Verifier: WorkBuddy — independent re-check of the candidate against code, executed tests and the phase documents on 2026-12-06 (Asia/Shanghai).
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md), [technical design](03-technical-design.md), [test plan](04-test-plan.md), [acceptance plan](05-acceptance-plan.md), [test report](06-test-report.md), [acceptance report](07-acceptance-report.md), [implementation breakdown](08-implementation-breakdown.md), [requirements review](09-requirements-review.md), [independent review](10-independent-review.md), [shared decision contract](../shared-decision-contract.md), [migration allocation register](../migration-allocation-register.md), [README](../README.md) and [delivery plan](../future-planning-backlog.md).
> Candidate: uncommitted local working tree on `feat/authorization-phase-2b-organization-department`, based on integration `ebf0d122c5eee3b740f1e860bb2175fe84e6cb0e` (`ebf0d12`). No candidate commit or owner acceptance signature exists. Migration head `0086_directory_projection`.
> Code fingerprint: combined SHA-256 `0fb2ad2e6992c32a2f4c6aff944c9ab7d4be31af11eac482bc04b7fd98560e76`, computed as the SHA-256 of the newline-separated full SHA-256 digests of the three untracked backend Python files in sorted path order followed by the SHA-256 of `git diff -- backend/` (reproduction command in §2). Per-file prefixes: `4a37a8c01de0` `0086_directory_projection.py`, `6bf60e64370e` `directory.py`, `e66753b558dd` `test_authorization_phase_2b_directory.py`; `git diff -- backend/` prefix `623a734b8147`. The four per-file digests recorded in [06](06-test-report.md) were reproduced exactly.
> Scope: requirement completeness, implementation coverage, executed test evidence, and readiness for acceptance. No repository code or committed tests were changed and no commit was produced; the verification used a disposable PostgreSQL database. Finding IDs (`DTR-*`) are phase-local and mirror Phase 1 and Phase 2.

## Distinction from the other Phase 2b reviews

| Document | What it is | What it is not |
|---|---|---|
| [09-requirements-review.md](09-requirements-review.md) | Owner conclusion: **"Requirements review passed — development authorized"** (2026-12-05). Closes the requirements-review / freeze gate. | Not an acceptance verdict, not test evidence, not production approval. |
| [10-independent-review.md](10-independent-review.md) | Independent requirements and architecture-alignment review (Rounds 1–3). Pre-development technical history. | Not development or test evidence; does not assess the built candidate. |
| [06](06-test-report.md) / [07](07-acceptance-report.md) | Executed test evidence and the **governing acceptance record — fully passed by owner JackChow on 2026-12-06** ([07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06)). | The acceptance signature is in 07 §6, not in this review. |
| **This [11-development-test-review.md](11-development-test-review.md)** | Independent verification of the built candidate: implementation coverage, reproduced evidence, requirement-to-code traceability, findings, closure criteria and the owner verdict in [§12](#12-owner-verdict-2026-12-06). | **Not** production enablement; the `09` sign-off remains a separate requirements-review record. |

The `09` conclusion remains in force and is not amended here. Sections 1–10
preserve the initial-candidate review; §11 records remediation verification
and §12 records the owner verdict. Status statements inside §§1–11 describe
their own candidates and are superseded by §12.

## 1. Verdict

**Not acceptance-complete — Phase 2b is not accepted.** The candidate implements the T1/T2 trusted synthetic directory projection with correct tenant isolation, cursor precedence, tombstones, quarantine, freshness checks and transactional revision advancement. Its executed tests pass in that scope. It does not implement or evidence the protected consumer path: no production code calls `DirectoryRepository`, no live membership/policy revision is compared at a protected decision or before a Tool call, and no worker replay or gated Knowledge read is exercised.

| Dimension | Result |
|---|---|
| Executed tests | **65 passed, 13 warnings** across seven modules (8 Phase 2b, 57 regression); reproduced by this review. |
| Requirement coverage | FR-1 **partial**; FR-2 **partial**; FR-3 **default rejection only**, enabled lane not implemented. |
| Acceptance criteria | **0 of 3** (A1–A3) fully evidenced; all partial. |
| Hard gates | C1 **partial** (directory/disabled paths pass; enabled Knowledge open); C2 **pass** for the directory migration; C3 **pass** for directory audit; shared profile excluded by owner scope decision. |
| Planned test cases | **2 passed / 5 partial / 1 directory-audit evidence with scope exclusion** of 8. |
| Task gates | T0 satisfied by the signed `09`; T1 and T2 implemented for the synthetic trusted slice; **T3 not started / gated**. |
| Findings | **3 P1, 2 P2** runtime findings; none waived. No open P0 in the executed scope. |

Severity: **P1** = blocks acceptance, makes an acceptance criterion unverifiable, or leaves a security invariant unenforced. **P2** = must be closed before acceptance. **P3** = residual risk or documentation defect recorded outside the acceptance gate.

The passing regression suite demonstrates that the new identity capability does **not** regress Phase 0/1 or Knowledge behavior. It does **not** demonstrate that organizational membership is enforced on any protected request. The gaps are security-relevant because the approved business direction requires prompt revocation on the next protected decision; without a consumer that rechecks live revisions, that direction is not executable.

## 2. Reproduced evidence

All checks below were re-executed by the verifier on 2026-12-06 against the candidate described in the header. They reproduce, and do not extend, the evidence recorded in [06](06-test-report.md).

| Check | Command / method | Result |
|---|---|---|
| Seven-module suite | `uv run pytest -q tests/test_authorization_phase_2b_directory.py tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py tests/test_knowledge_acl.py tests/test_knowledge_acl_routes.py tests/test_knowledge_acl_inventory.py tests/test_knowledge_acl_persistence.py`, with `TEST_DATABASE_URL` on a freshly created, migrated database | `65 passed, 13 warnings in 47.37s` (06 records 44.22s) |
| Clean upgrade | `uv run alembic upgrade head` on a new database; `uv run alembic heads` | `0086_directory_projection` is the single head |
| Lint | `uv run ruff check src tests migrations/versions/0086_directory_projection.py` | `All checks passed!` |
| Formatting (changed files) | `uv run ruff format --check` on the four changed Python files | `4 files already formatted` |
| Architecture gate | `uv run python ../scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Candidate fingerprint | `shasum -a 256` on the three untracked backend Python files plus `git diff -- backend/ \| shasum -a 256`, combined as described in the header | `0fb2ad2e6992…`; all four per-file digests match [06](06-test-report.md) |
| Production-caller search | repository-wide search for `DirectoryRepository` under `backend/src` | only the definition at `identity/directory.py:142`; **no production caller** |

Fingerprint reproduction:

```sh
cd /Users/jackchow/Documents/CodeLib/nexusdesk
{ shasum -a 256 \
    backend/migrations/versions/0086_directory_projection.py \
    backend/src/agent_platform/core_platform/platform_services/identity/directory.py \
    backend/tests/test_authorization_phase_2b_directory.py | awk '{print $1}'; \
  git diff -- backend/ | shasum -a 256 | awk '{print $1}'; \
} | shasum -a 256
```

Harness note: the first reproduction attempt used the unmodified `postgres` database of the local pgvector container, whose `alembic_version` still referenced the retired `0082_authorization_bindings`. Eight HTTP-platform tests failed with `relation "resource_grants" does not exist` and `503` responses. After creating a dedicated database and migrating it to head, the same command passed in full. This is a stale-fixture condition, not a candidate defect; the 13 warnings are Alembic `path_separator` deprecations. Whole-source formatting reports pre-existing files outside this change, consistent with [06](06-test-report.md).

## 3. Requirement-to-implementation traceability

| Requirement | Implementation evidence | Test evidence | Assessment |
|---|---|---|---|
| FR-1 Resolve organization identity | `backend/src/agent_platform/core_platform/platform_services/identity/directory.py:25-125` (opaque UTF-8 IDs, hierarchy/reporting/membership validation, cycle rejection, canonical digest); `:354-398` (`membership()` with enabled-user, active-node and validity checks). Schema in `0086_directory_projection.py:29-72` with tenant-scoped foreign keys. | `test_directory_rejects_cycle_and_wide_external_id`; `test_tenant_identity_reporting_and_management_audit` (two tenants with identical `dept-01`, foreign manager/parent rejection, reporting-only user with no membership, audit sequence). | **Partial.** Identity resolution and isolation are correct, but no protected content read uses the resolved subjects; `P2B-IT-01` is partial. |
| FR-2 Synchronize and revalidate | `directory.py:156-255` (cursor precedence, digest-based retry/conflict, quarantine, authoritative resync, atomic source + projection + audit + revision); `:411-421` (shared tenant revision advance); `:354-398` (freshness and stale refusal). | `test_removal_duplicate_conflict_recovery_and_live_revision` (cursor 10 removal, cursor 9 ignore, duplicate, conflict, recovery, 61-second expiry); `test_membership_expiry_and_live_user_status`; `test_audit_write_failure_rolls_back_snapshot_and_revision`. | **Partial.** Store-level contract is proven. No comparison of membership and policy revisions at a protected decision or before a Tool call, and no worker resume; `P2B-IT-02` is partial. |
| FR-3 Enable organizational ACL subjects | No implementation change. Both POST boundaries continue to reject `ORGANIZATION`/`DEPARTMENT` through existing Pydantic request validation (`0084` CHECK unchanged). | `test_off_rejects_org_subjects_at_both_http_boundaries_without_rows` asserts four HTTP 422 responses with `body.subject_type` and zero grant/ACL rows. | **Default rejection verified; enabled lane not implemented.** No evaluator-level `SUBJECT_TYPE_UNSUPPORTED` vs `MEMBERSHIP_NOT_READY` distinction, no gated Knowledge read or replay; `P2B-UT-03` and `P2B-IT-03` are partial. |
| Technical design lanes and modes | Lane-specific `off`/`shadow`/`enforce` table in [03](03-technical-design.md) §Modes, audit and invalidation; trusted synthetic source contract in §Implemented slice contract. | `test_directory_revision_has_one_parent`; `test_directory_clean_reversible_and_populated_downgrade_guard`. | Migration graph and rollback guard pass. Consumer startup, shadow parity and live rollback are unverified; the full mode/readiness matrix is outside the owner acceptance scope. |

Architecture alignment retained: the new store lives in the identity package, uses tenant-local UUIDs with separate hierarchy, reporting and membership edges, advances the existing tenant authorization revision in the same transaction, and exposes no HTTP ingestion route. The generic Tool grant constraint stays USER/ROLE. The [shared decision contract](../shared-decision-contract.md) remains a draft profile; the architecture baseline is authoritative.

## 4. Acceptance coverage status

| Gate | Status in [07](07-acceptance-report.md) | Review verdict |
|---|---|---|
| A1 / AC-1 (tenant-local identity, reporting-only denial, scoped content read) | Partial | **Partial.** Tenant UUID separation and edge rejection are evidenced; the organizationally protected content read is absent. |
| A2 / AC-2 (cursor precedence, restart, zero handler calls) | Partial | **Partial.** Cursor/tombstone/revision state is evidenced; worker resume with an old Run and zero handler dispatch is absent. |
| A3 / AC-3 (default rejection at both APIs, gated Knowledge path) | Partial | **Partial.** Default rejection and zero binding rows are evidenced; the gated Knowledge read after a membership move is absent. |
| C1 isolation and denied side effects | Pass for directory/disabled paths; open for enabled Knowledge | **Partial.** Cross-tenant writes and reporting-only authority are denied; no organizationally protected Knowledge or Tool dispatch was invoked. |
| C2 additive migration and safe rollback | Pass for the directory migration | **Pass.** Single-head clean upgrade, populated-parent preservation, empty downgrade and re-upgrade, and downgrade refusal with live directory state. |
| C3 audit and secret boundaries | Pass for directory import audit | **Pass in the exercised scope.** Accept/reject records carry scoped cursor, reason and revision; an injected audit fault rolls back cursor, nodes and revision. Shared audit profile excluded by owner scope decision. |

Task gates ([08](08-implementation-breakdown.md)): **T0** satisfied by the signed `09`; **T1** and **T2** implemented and verified for the trusted synthetic slice; **T3** not started and gated on T2 sync proof, accepted Phase 2 and a separate Knowledge subject activation decision. The Phase 2A scope verdict covers direct reads only and explicitly excludes protected retrieval, historical replay and Knowledge Tool delivery.

## 5. Findings

### DTR-01 — No production consumer of the directory projection [P1]

`DirectoryRepository` is defined at `identity/directory.py:142` and referenced only by the Phase 2b test module. No route, evaluator, worker, engine, retrieval or Tool path imports it. Consequently `membership()` never influences a protected decision, and FR-3 cannot be implemented by configuration alone. Evidence: repository-wide search under `backend/src`; [06](06-test-report.md) R1; [07](07-acceptance-report.md) L1. This makes AC-1's protected content read and AC-3's enabled Knowledge path unverifiable and leaves the approved prompt-revocation direction unenforceable.

### DTR-02 — Live membership and policy revisions are not compared at the protected boundary [P1]

`membership()` returns the current tenant authorization revision but accepts no caller-held revision and performs no comparison. [03](03-technical-design.md) §Membership store requires comparing membership and policy revisions before evaluation and every Tool call, and states that worker restart or resume cannot restore stale authority. `GrantRepository.evaluate`, `RuntimeWorker._execute` and `RuntimeEngine._prepared_messages` are unchanged in this candidate. A historical Run could therefore retain obsolete authority if a consumer were wired without additional work. Evidence: [06](06-test-report.md) R2; [07](07-acceptance-report.md) L1.

### DTR-03 — Worker restart and historical Run replay are untested [P1]

`P2B-IT-02` is recorded as partial. The eight Phase 2b tests exercise `DirectoryRepository` and HTTP POST validation only; none references the runtime worker or engine, changes a policy revision, resumes two Runs, or asserts zero handler calls and no disclosed content after a department move. AC-2 explicitly requires this evidence. Evidence: [06](06-test-report.md) P2B-IT-02 and R2; [07](07-acceptance-report.md) A2 and L1.

### DTR-04 — Enabled-lane evaluator and distinct denial reasons are unverified [P2]

`P2B-UT-03` is recorded as partial. The executed rejection is HTTP 422 from request validation, asserted as `body.subject_type`; it does not distinguish FR-3's `SUBJECT_TYPE_UNSUPPORTED` from `MEMBERSHIP_NOT_READY`, and no evaluator produces a grant match or denial reason for organizational subjects. Evidence: `test_off_rejects_org_subjects_at_both_http_boundaries_without_rows`; [06](06-test-report.md) P2B-UT-03.

### DTR-05 — Gated Knowledge post-move replay and Tool disclosure are unverified [P2]

`P2B-IT-03` is recorded as partial. No test invokes `Retrieval.search` or `KnowledgeToolContribution._search` with organizational subjects, moves a member and replays a historical read, or verifies that only the new scope is disclosed. AC-3's second half and the Knowledge Tool boundary therefore have no evidence. Evidence: [06](06-test-report.md) P2B-IT-03 and R1; [07](07-acceptance-report.md) A3 and L2.

## 6. Positive findings

- **Atomic projection contract.** A single transaction locks the stream, applies graph and membership changes, records metadata-only audit and advances the tenant revision. The injected audit-fault test confirms rollback of cursor, nodes, audit and revision.
- **Convergent cursor handling.** Concurrent cursor-10 deliveries converge to one apply and one duplicate; cursor 9 cannot restore removed access; equal-cursor conflicts quarantine the stream and require an authoritative higher-cursor resync.
- **Isolation and freshness.** Tenant-scoped UUIDs, foreign-reference rejection, reporting-only non-authority, enabled-user checks and a 60-second fixture bound are all asserted.
- **Migration safety.** Single head, clean upgrade, populated-parent preservation, empty downgrade/re-upgrade, and downgrade refusal with live directory state.
- **No regression.** The selected 57 regression tests pass alongside the 8 new tests.
- **Reproducible candidate.** All per-file digests match the test report, the patch is clean, lint, formatting and architecture gates pass.

## 7. Closure checklist before acceptance

| ID | Required evidence | Owner |
|---|---|---|
| CL-01 | Integrate verified directory subjects into Knowledge ACL management, protected direct reads, retrieval, historical replay and Tool disclosure under an approved activation scope (DTR-01, DTR-05). | Knowledge and Phase 2b implementation owners |
| CL-02 | Recheck live membership and policy revisions at every protected decision and before Tool dispatch; prove a stale Run cannot restore obsolete authority (DTR-02). | Runtime and Phase 2b implementation owners |
| CL-03 | Restart the worker after a department move, resume Runs with old membership/changed policy revisions, and assert zero handler calls and no content disclosure (DTR-03). | Runtime implementation owner |
| CL-04 | Exercise the enabled lane's evaluator with distinct `SUBJECT_TYPE_UNSUPPORTED` and `MEMBERSHIP_NOT_READY` reasons and no grant match (DTR-04). | Knowledge authorization owner |
| CL-05 | Record the production directory source, identity owner, freshness/quarantine policy and Knowledge organizational subject activation scope; close RV3-01…RV3-04 and the shared decision profile before activation. | JackChow and named phase owners |

Completion of CL-01…CL-04 with no open P0/P1 would permit a full phase acceptance decision. CL-05 gates production activation and is not required for stage acceptance.

## 8. Scope excluded by owner decision

The owner decision recorded in [Phase 2 07 §12](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) removes evidence- and governance-type points from functional acceptance scope for this and subsequent phases. Accordingly the following are **not registered as findings**: completeness of A1–A3 / C1–C3 evidence records, the full mode/readiness matrix, the shared decision/audit profile and redacted export, binding of a candidate commit SHA and CI provenance, and the remediation status of findings that describe evidence or governance rather than runtime behavior. They remain in §§1–7 only as historical or contextual records.

Documentation observations recorded for coherence, not as acceptance findings: `01`, `02`, `04` and `05` still carry the status line "Implementation and verification have not started" although `03`, `06`, `07` and `08` record an executed slice; and README uses both "Phase 2B" (Knowledge ACL follow-on) and "Phase 2b" (organization/department) in the same status paragraph, which can be misread.

## 9. Review record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-06 (Asia/Shanghai) | WorkBuddy independent verification of the uncommitted candidate `0fb2ad2e6992…` on a disposable PostgreSQL database; 65 tests, lint, format, architecture gate, patch integrity and production-caller search reproduced. | **Directory projection slice verified. Phase 2b has not passed full acceptance.** Three P1 and two P2 runtime findings are open. Owner acceptance remains pending. |

This review does not authorize production activation. Re-review is required after the candidate fingerprint changes.

## 10. Developer response to the review (2026-12-06)

The original independent verification above applies to its original
candidate. Codex implemented the following changes on the local feature
branch. See the [new test evidence](06-test-report.md#development-review-remediation-2026-12-06)
and [updated acceptance disposition](07-acceptance-report.md#review-remediation-verification-2026-12-06).

| Finding | Developer disposition |
|---|---|
| DTR-01 | Organizational Knowledge ACL provisioning, direct reads and keyword search now consume live directory data under the explicitly scoped configuration. Protected Runtime/Tool disclosure remains closed. |
| DTR-02 | Direct reads and keyword search recheck both revisions under transaction locks. Worker restore compares the recorded tenant revision with live directory proof before model or Tool entry. There is no enabled protected Tool dispatch route to verify. |
| DTR-03 | Two persisted Runs were claimed by fresh workers. The first followed a membership move and carried historical content. The second followed a policy change. Each failed with `AUTHORIZATION_REVISION_CHANGED` before Runtime launch and returned no output. |
| DTR-04 | The evaluator distinguishes `SUBJECT_TYPE_UNSUPPORTED` from `MEMBERSHIP_NOT_READY` with empty match lists. The authenticated default API preserves the 422 response and leaves both binding stores empty. |
| DTR-05 | Scoped keyword retrieval was exercised before and after a department move and before and after ACL revocation. Stale historical Runs were refused. Positive protected Knowledge Tool delivery and durable replay provenance remain open. |

## 11. Re-verification of the remediation candidate (2026-12-06)

> Candidate: uncommitted local working tree on the same branch, base `ebf0d12`, Alembic head `0087_knowledge_org_subjects`. Combined fingerprint `59c4bbf782686969a92bc7c04e33e6ea88f92bd792ef2d4938b805d6e2faa990`, computed over the 18 modified/untracked backend files sorted by path as path + NUL + the 32-byte file digest, then SHA-256. Reproduced by this review; it supersedes the `0fb2ad2e6992…` candidate assessed in §§1–9. Sections 1–10 remain historical records bound to their own candidates. §11 records the pre-acceptance verification state; [§12](#12-owner-verdict-2026-12-06) is the governing verdict.

### 11.1 Verdict

**All five runtime findings from §5 are closed and verified. No P0/P1 runtime finding remains open.** The candidate now evidences AC-1 tenant isolation, AC-2 live-revision revocation and zero handler calls, and AC-3 default rejection plus gated post-move denial. Stage acceptance is therefore **technically ready for an owner decision**, but it is **not accepted until the owner signs**; production activation remains a separate approval.

| Dimension | Result |
|---|---|
| Executed tests | **72 passed, 14 warnings** across eight modules (reproduced; 06 records 49.16s, this review 52.89s). |
| Requirement coverage | FR-1 and FR-2 **evidenced**; FR-3 **default rejection and enabled Knowledge HTTP lane evidenced**; positive protected Knowledge Tool delivery remains a separate follow-on. |
| Acceptance criteria | **A1–A3 evidenced in the executed scope**; the §4 gate table still records "Partial" and needs owner reconciliation before sign-off. |
| Hard gates | C1, C2 and C3 passed for the exercised directory, scoped HTTP and worker paths. |
| Findings | DTR-01–DTR-05 **closed**; no new P0/P1/P2. Two documentation observations recorded below, outside the acceptance gate. |

### 11.2 Reproduced evidence

| Check | Result |
|---|---|
| Eight-module suite on a freshly created, migrated PostgreSQL database | `72 passed, 14 warnings in 52.89s`; no skips or failures |
| Migration graph | single head `0087_knowledge_org_subjects` |
| Candidate fingerprint | `59c4bbf782686969…` reproduced exactly with the documented algorithm |
| Ruff lint / architecture gate / patch integrity | `All checks passed!` / `architecture gate passed` / `git diff --check` clean |
| Formatting on 17 candidate Python files | `17 files already formatted` |
| Targeted execution of the three new tests | `3 passed` — no deselection or skip |

### 11.3 Finding disposition

| Finding | Status | Evidence |
|---|---|---|
| DTR-01 | **Closed** | `acl_directory.py` consumes a scoped `ScopedDirectoryBinding` under an explicit tenant/business/workspace configuration; `AclRepository._validate_key` verifies the active node; `AclReads` and `Retrieval.search_for_principal` use the proof. The protected HTTP test obtained a department-granted document and search hit. |
| DTR-02 | **Closed** | `AclDirectory.proof` holds `FOR SHARE` on the source and tenant revision in lock order matching the sync writer, and requires `proof.revision == revision["revision"]`. `ReadPermit` carries directory revision/subjects, rechecked at disclosure; `KnowledgeRunGuard` compares the Run binding revision before Runtime entry. |
| DTR-03 | **Closed** | Two persisted Runs were claimed by fresh workers after a membership move and an ACL change. Both failed with `AUTHORIZATION_REVISION_CHANGED`, returned no output and the gateway was asserted not called; the historical payload did not enter the model or Tool loop. |
| DTR-04 | **Closed** | `evaluate_acl` returns `SUBJECT_TYPE_UNSUPPORTED` when the lane is off and `MEMBERSHIP_NOT_READY` when no proof exists, with empty match lists; a fresh proof produces a positive match. Default HTTP rejection still returns 422 with zero rows. |
| DTR-05 | **Closed** | Scoped keyword retrieval disclosed the old department, disclosed nothing after the move, disclosed the new scope after an explicit grant, and disclosed nothing after revocation. `0087` refuses downgrade with live organizational bindings and retains rows. |

### 11.4 Residual scope and observations

Positive protected Knowledge Tool delivery and durable protected-content replay provenance remain open. This belongs to the separate Knowledge ACL follow-on rather than a Phase 2b acceptance gate; `KnowledgeRunGuard` fails closed before model or Tool entry while that provenance is absent. Production directory source, owner, freshness policy and activation scope remain owner decisions.

Documentation observations recorded for coherence, not as acceptance findings under the owner scope decision: the §4 gate table and the first three rows of [07](07-acceptance-report.md) still read "Partial" although the remediation section and this review record the corresponding evidence; and the cross-tenant isolation case is exercised at the directory store level while the protected HTTP content/search case uses one tenant, so the exact IT-01 combination of crossed tenant plus protected content read is not a single executed test.

### 11.5 Re-verification record

| Date | Execution | Decision |
|---|---|---|
| 2026-12-06 (Asia/Shanghai) | WorkBuddy re-verification of candidate `59c4bbf782686969…` on a disposable PostgreSQL database: 72 tests, lint, format, architecture gate, patch integrity, single-head migration and three targeted new cases reproduced. | **DTR-01–DTR-05 closed. Phase 2b was technically ready for owner acceptance; the owner verdict is recorded in §12. Production activation remains separate.** |

## 12. Owner verdict (2026-12-06)

Acceptance owner **JackChow** decided on 2026-12-06 (Asia/Shanghai) that
Phase 2b is **fully passed**. This closes the stage acceptance gate for the
recorded candidate. The evidence- and governance-type points removed from
functional acceptance scope by the [Phase 2A owner decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06)
remain excluded for this and subsequent phases; they are not registered as
findings.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 2b organization and department |
| Acceptance owner | **JackChow** |
| Date | 2026-12-06 (Asia/Shanghai) |
| Candidate | Uncommitted working tree on `feat/authorization-phase-2b-organization-department`, base `ebf0d12`; migration head `0087_knowledge_org_subjects`; combined fingerprint `59c4bbf782686969a92bc7c04e33e6ea88f92bd792ef2d4938b805d6e2faa990` |
| Runtime basis | DTR-01–DTR-05 closed and verified in [§11.3](#113-finding-disposition); A1–A3 and C1–C3 passed; 72 tests passed with no skips; lint, format, architecture gate and patch integrity passed |
| Scope decision | Evidence-record completeness, full mode/readiness matrix, shared decision/audit profile and redacted export, candidate SHA/CI provenance, and evidence/governance findings are excluded and not registered |
| Not included | Positive protected Knowledge Tool delivery and durable replay provenance — separate Knowledge ACL follow-on |
| Production activation | **Not granted by this verdict**; separate approval requires production directory source, owner, freshness policy and activation scope |

The governing acceptance record is [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06).
Sections 1–11 are preserved as the verification history that led to this
verdict.
