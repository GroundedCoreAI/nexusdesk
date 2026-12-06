# Phase 2 — Knowledge ACL test report

> Status: Test exit criteria met under the owner's 2026-12-06 acceptance scope. Earlier rounds recorded a full-suite regression and a decision/disclosure probe; [§13](#13-third-review-remediation-2026-12-06) closes those runtime defects.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md), [test plan](04-test-plan.md), and [implementation breakdown](08-implementation-breakdown.md). Independently re-verified in the [development and test review](11-development-test-review.md).
> Executed by: Codex, 2026-12-05. Completeness re-verified by WorkBuddy, 2026-12-05 and 2026-12-06.
> Candidate: Local working tree on `feat/authorization-phase-2-knowledge-acl`, based on integration `db562793d14cdcf3ede24b4dd05ff597e20daa43`. Candidate commit pending.

## 1. Scope and environment

- Local Python 3.12 and existing locked project dependencies. Synthetic rule inputs and FastAPI route registrations covered the evaluator and inventory.
- PostgreSQL 17 with pgvector in local Docker. A disposable database was upgraded from empty to the parent head `0084_authorization_grants`; the existing regression tests used synthetic tenants. The separate Phase 2 migration was pending allocation.
- Real Milvus coverage was disabled by the existing opt-in test. The protected retrieval lane has no execution evidence.

## 2. Execution overview

| Check | Result |
|---|---|
| Evaluator, inventory, Phase 0/1, and Knowledge non-PostgreSQL selection | 43 passed, including 8 new tests |
| Phase 0/1 and Knowledge PostgreSQL selection | 27 passed, 1 skipped |
| Backend lint | Passed |
| Formatter on the three added Python files | Passed |
| Backend architecture check | Passed |
| Backend-wide format check | Found 52 existing files requiring formatting with locked Ruff 0.16.8. Existing files were outside change scope. |
| Alembic head | Single head, `0084_authorization_grants` |

## 3. Unit cases

| Case | Result | Location and observation |
|---|---|---|
| P2-UT-01 | Passed for the pure evaluator | `backend/tests/test_knowledge_acl.py::test_empty_protected_acl_denies_without_matches`. Empty policy returned `ACL_DENY` and no matched IDs. Four additional cases covered the multi-library path, link requirement, scope, active rule selection and expiry. |
| P2-UT-02 | Passed for the pure binding key | `backend/tests/test_knowledge_acl.py::test_canonical_subject_keys_reject_unapproved_subject_types`. Alternate UUID casing normalized to the same key. Unsupported subjects, invalid roles and malformed user IDs failed validation. Database idempotency is tracked under IT-02. |
| P2-UT-03 | Pending implementation | Candidate budget and stale projection fixture. |
| P2-UT-04 | Pending implementation | History validation fixture. |
| P2-UT-05 | Pending implementation | Tool and ACL composition fixture. |
| P2-UT-06 | Pending implementation | Enrollment disposition fixture. The empty-policy assertion is covered by UT-01. |

## 4. Integration cases

| Case | Result | Required execution |
|---|---|---|
| P2-IT-01 | Pending implementation | Scoped HTTP path, empty policy, path-local and document-wide deny, recorded decision. |
| P2-IT-02 | Pending implementation | Idempotent management mutation, revision advance and post-revoke HTTP response captures. |
| P2-IT-03 | Pending implementation | Approved retrieval backend, bounded candidate request and reranker capture. |
| P2-IT-04 | Pending implementation | Next-model-request capture, projection catch-up and embedding call count. |
| P2-IT-05 | Pending implementation | Matching Tool grant, ACL denial, ledger fault and rollback retention. |
| P2-IT-06 | Pending implementation | Populated migration, enrolled synthetic library, allowed principal types and legacy comparison. |

## 5. Common checks

| Case | Result | Location and observation |
|---|---|---|
| P2-CM-01 | Partial | The integration parent migrated in a clean disposable PostgreSQL database. Phase 2 additive schema, populated upgrade, mode transitions and rollback remain pending. |
| P2-CM-02 | Pending implementation | Decision and mutation records must be verified against the architecture audit fields. |
| P2-CM-03 | Partial | `backend/tests/test_knowledge_acl_inventory.py` matched 68 method/path/endpoint entries across four registered routers. A synthetic additional export was detected. Consumer binding and runtime enforcement checks remain pending. |

## 6. Regression selection

`backend/tests/test_authorization_phase_0.py`, `test_authorization_phase_1.py`
and `test_knowledge_workspace.py` ran in both applicable selections.
`backend/tests/test_knowledge_parse_limits.py` ran in the non-PostgreSQL
selection. The PostgreSQL skip was
`test_live_vector_publication_and_agent_retrieval` at
`backend/tests/test_knowledge_workspace.py:472`. It requires the opt-in
Milvus environment.

## 7. Findings and residual work

| ID | Finding | Disposition |
|---|---|---|
| D1 | Missing business/workspace could match synthetic incomplete rule data. | Added missing-scope denial before rule evaluation. The regression case failed before the guard and passed after it. |
| D2 | Initial PostgreSQL harness passed a plain PostgreSQL URL to app settings, causing 18 fixture errors. | Reran with `postgresql+asyncpg` for the app fixtures. Final result above. |
| R1 | Migration allocation and repository/route integration are open. | Close before running 2A integration and acceptance. |
| R2 | Additional legacy, open-platform and Skill entry points were located. | Apply or verify proposed dispositions before allowing any protected enrollment. See [inventory](content-entrypoint-inventory.md). |
| R3 | Protected retrieval, history and Tool remain outside current execution evidence. | Start these cases after 2A acceptance and their lane input decisions. |

## 8. Completeness re-verification (2026-12-05, WorkBuddy)

The local candidate was rechecked without changing code. It remains an uncommitted working tree on `feat/authorization-phase-2-knowledge-acl`; HEAD and the stated base are `db562793d14cdcf3ede24b4dd05ff597e20daa43`.

| Check | Re-verified result | Evidence |
|---|---|---|
| New evaluator and inventory tests | 8 passed | `test_knowledge_acl.py`, `test_knowledge_acl_inventory.py` |
| ACL module statement coverage | 51 statements, 0 missed, 100% | `pytest --cov=agent_platform.business_capabilities.knowledge.acl --cov-report=term-missing` |
| Phase 0/1 and Knowledge non-PostgreSQL regression | 43 passed, 28 deselected | `test_authorization_phase_0.py`, `test_authorization_phase_1.py`, `test_knowledge_workspace.py`, `test_knowledge_parse_limits.py`, plus the two new files; `-m 'not postgres'` |
| Phase 0/1 and Knowledge PostgreSQL regression | 27 passed, 1 skipped, 32 deselected | Same three regression files; `-m postgres` against a fresh database migrated to `0084_authorization_grants` |
| Lint and formatting | Passed; 3 files already formatted | Ruff on `acl.py` and the two new test files |
| Architecture gate | Passed | `scripts/check_architecture.py` |

The PostgreSQL rerun first exposed a stale local test database and a harness URL mistake. The final run used a newly created disposable database, `AGENT_DATABASE_URL` for Alembic and `TEST_DATABASE_URL=postgresql+asyncpg://...` for pytest; the resulting clean run is the result recorded above. The single skip remains the opt-in Milvus test.

### Completeness assessment

| Area | Status | Finding |
|---|---|---|
| FR-1 | Partial | Pure path/deny evaluator exists; no protected request integration, live scope resolution or persisted decision record. |
| FR-2 | Partial | Canonical binding-key validation exists; no ACL migration, repository, management API, transactional revision/audit or direct-read guard. |
| FR-3 | Not implemented | No protected retrieval integration or evidence. |
| FR-4 | Not implemented | No provenance/replay integration or evidence. |
| FR-5 | Not implemented | No Tool composition or evidence. |
| FR-6 | Partial | Static route inventory exists; no enrollment, populated migration or principal behavior. |
| Planned test cases | 2 passed / 2 partial / 11 pending | P2-UT-01 and P2-UT-02 pass; P2-CM-01 and P2-CM-03 are partial; all six IT cases, P2-UT-03…06 and P2-CM-02 are pending. |
| Acceptance criteria | 0 of 6 fully evidenced | A1–A6 remain pending. |
| Hard gates | 0 of 3 passed | C1–C3 remain pending. |

A repository-wide search for `evaluate_acl`, `AclBinding` and `knowledge_acl_bindings` finds no production caller outside `knowledge/acl.py`; the only consumers are the new tests. Alembic still has one head, `0084_authorization_grants`, and no Phase 2 migration exists. Therefore the passing tests establish evaluator correctness and route-inventory drift detection only, not runtime enforcement or phase acceptance. The independent [development and test review](11-development-test-review.md) reproduces this evidence and records the resulting findings and closure criteria.

## Appendix A. Local output

```text
43 passed, 28 deselected
27 passed, 1 skipped, 32 deselected, 19 warnings
All checks passed!
3 files already formatted
architecture gate passed
0084_authorization_grants (head)
```

The PostgreSQL run emitted Alembic configuration deprecation warnings. No CI
run is attached. Performance and real traffic are outside the stage gates.

## 9. Review remediation rerun (2026-12-05, Codex)

The earlier sections preserve the pre-remediation snapshot. This rerun used
the updated local working tree on the same branch and base SHA. Alembic has
one head, `0085_knowledge_acl`. Tests used a fresh Docker PostgreSQL 17
database with pgvector and synthetic data.

| Check | Result |
|---|---|
| Targeted non-PostgreSQL authorization and Knowledge selection | 43 passed, 31 deselected |
| Targeted PostgreSQL authorization and Knowledge selection | 30 passed, 1 skipped, 32 deselected; 20 existing-class Alembic configuration warnings |
| Backend Ruff lint, format of new ACL and test files, architecture check, patch whitespace | Passed |
| Skipped regression | `test_live_vector_publication_and_agent_retrieval`, requires opt-in Milvus |

The PostgreSQL run added three test nodes under
`backend/tests/test_knowledge_acl_{persistence,routes}.py`.
`test_empty_acl_schema_downgrade_and_reupgrade` verified an empty upgrade,
downgrade to `0084`, and re-upgrade. The repository test upgraded a database
containing a legacy library, and verified that a populated downgrade refused
to remove ACL state.

| Planned case | Current result | New evidence |
|---|---|---|
| P2-UT-01 | Pass | Pure empty policy and per-path evaluator cases remain green. |
| P2-UT-02 | Pass | Canonical keys and rejection of unsupported subject types remain green. |
| P2-UT-03 | Pending | Protected backend candidate budget/projection gate awaits 2B. |
| P2-UT-04 | Pending | Protected history revalidation awaits 2B. |
| P2-UT-05 | Pending | Protected Tool decision composition awaits 2B. |
| P2-UT-06 | Partial | Enrolled synthetic KBs without active grants deny. The enrollment control-plane fixture is pending. |
| P2-IT-01 | Pass | `test_acl_http_path_precedence_revoke_and_metadata_only_ledger` captured 404 for empty ACL, selected-path deny and document-wide deny. A separate authorized path returned only its authorized source. |
| P2-IT-02 | Pass | The same HTTP case exercised idempotent management create and source, download and preview before/after revocation. `test_scoped_create_retry_revoke_and_rollback_retains_rows` verified concurrent retry, conflict, scoped target rejection, revision advance and audit persistence. |
| P2-IT-03 | Pending | The HTTP case verified that protected vector and combined search are withheld. Candidate prefilter/reranker evidence awaits 2B. |
| P2-IT-04 | Pending | Next-model-request capture and projection recovery await 2B. |
| P2-IT-05 | Pending | Exact Knowledge Tool mapping, Tool ledger fault and rollback await 2B. |
| P2-IT-06 | Partial | Synthetic enrollment left a separate legacy KB unchanged and blocked the service caller. Apply-disposition and SSO coverage remain pending. |
| P2-CM-01 | Partial | Clean/populated schema upgrade, downgrade retention and fail-closed direct-read mode flips passed. Shadow parity, readiness transitions and other lane faults remain pending. |
| P2-CM-02 | Partial | PostgreSQL captured scoped ALLOW, DENY and mutation audits. The selected binding ID matched the allow. A forced ledger write error returned 503 before content. Shared-profile approval and export verification remain open. |
| P2-CM-03 | Partial | Route inventory test covers 70 registrations. The HTTP test verifies selected guards. The [inventory](content-entrypoint-inventory.md) records remaining consumer/disposition tests. |

The HTTP fixture initially returned 200 with enrollment and no read guard.
With the guard installed, the test progressed to checking the disclosure
paths. The download fixture was corrected to seed both the original bytes
and filename, consistent with stored uploads. The final regression rerun
passed.

## 10. Second review remediation (2026-12-05)

Scope is [DTR-13–DTR-16](11-development-test-review.md#new-findings-from-post-remediation-inspection).
The historical review remains bound to its original candidate. This round
ran against the local development working tree with the existing
`0085_knowledge_acl` head. The PostgreSQL fixtures used synthetic enrollment
and the existing temporary database harness.

The non-PostgreSQL selection passed 43 tests (36 deselected). The
PostgreSQL selection passed 35 tests (1 opt-in Milvus test skipped, 32
deselected, 25 Alembic configuration deprecation warnings), including Open
Platform integration regressions. The final focused PostgreSQL run passed
all four ACL persistence and HTTP cases. Ruff lint, format on 13 checked
files, architecture, migration head and patch whitespace checks passed.

| Finding / test plan | Executed evidence |
|---|---|
| DTR-13 / P2-CM-03 | `test_knowledge_acl_routes.py::test_acl_http_path_precedence_revoke_and_metadata_only_ledger` checks protected versions, audit, delete check, task list and document tasks, review list, draft, chunk edit, reprocess, preview task creation, retry/cancel, enrolled and mixed library copy, and unlink. Targeted calls deny, collections omit protected items, and no clone or task status change is written. `test_open_platform_and_skill_consumers_withhold_enrolled_library` verifies the public selector retains the authorized legacy KB. |
| DTR-14 / P2-CM-01 | The HTTP path fixture compares ledger rows for shadow candidate allow against a denied baseline, and candidate deny against a denied baseline. The HTTP response stays closed in both cases. Off/enforce and ledger failure remain covered. |
| DTR-15 / P2-CM-01/02 | `test_knowledge_acl_persistence.py::test_scoped_create_retry_revoke_and_rollback_retains_rows` rejects a past expiration, deterministically advances a fixture binding past expiry, creates a replacement, and verifies original/replacement states and both missing-scope rejection audit rows. |
| DTR-15 / P2-CM-03 | Route fixtures cover authorized preview-task content, cross-path and post-revoke denial, blocked ingestion list/pages, review diff, Open Platform sync list/write and the Knowledge Skill executor's blocked retrieval. |
| DTR-16 | Corrected the duplicate section number in [07](07-acceptance-report.md). |

These results extend the 2A subset of P2-CM-01/02/03. Applying an approved
enrollment disposition, the SSO pilot fixture, and remaining rollout and
audit profile checks remain open. Protected retrieval and replay are
tracked separately under 2B.

## 11. Completeness re-verification (2026-12-06, WorkBuddy)

Scope: the request to re-check and accept Phase 2 development/test
completeness after further local modifications. Sections 1–10 are preserved
as historical evidence. No repository code or committed tests were changed
by this round; the only added executable was a temporary probe outside the
repository (`/tmp/nd_probe/test_acl_selector_probe.py`).

### 11.1 Candidate and environment

- Uncommitted working tree, base `db562793d14cdcf3ede24b4dd05ff597e20daa43`
  (`db56279`); no candidate commit SHA, CI provenance or owner acceptance
  signature.
- Fresh disposable `pgvector/pgvector:pg17` database migrated to
  `0085_knowledge_acl`; `alembic heads` reports a single head.
- Real Milvus coverage remains disabled by the existing opt-in test.
- Combined backend fingerprint `7a7095f70a14…` (method and per-file digests
  in [11 §10.1](11-development-test-review.md#101-candidate-and-reproducible-identity)).
  The earlier `8b727d31…` fingerprint no longer matches this tree; five of
  nine per-file digests and the diff digest changed.

### 11.2 Executed checks

| Check | Command / method | Result |
|---|---|---|
| Alembic graph | `alembic heads` on the fresh database | `0085_knowledge_acl (head)` |
| Lint | `ruff check` on the 9 new/changed ACL files | `All checks passed!` |
| Format | `ruff format --check` on 19 changed/new backend Python files | `19 files already formatted` |
| Architecture gate | `scripts/check_architecture.py` | `architecture gate passed` |
| Patch integrity | `git diff --check` | clean |
| Unit + inventory | `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 0.80s` |
| PostgreSQL ACL suites | `pytest tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m postgres -q` | `4 passed, 2 warnings in 8.60s` |
| Pre-existing threshold test | `pytest tests/test_retrieval_thresholds.py -q` | **`1 failed, 3 passed`** |
| Full backend suite | `pytest -q --basetemp=/tmp/nd_pytest_tmp/full_recheck` | **`6 failed, 3317 passed, 15 skipped, 569 warnings in 622.46s (0:10:22)`** |
| Pristine `HEAD` comparison | Detached `git worktree` at `HEAD` with `PYTHONPATH` pinned to that tree; same six tests | `5 failed, 1 passed, 4 warnings in 7.54s` |
| Live selector probe | Temporary pytest probe with one enrolled and one legacy library | `PROBE bases contains protected: True contains legacy: True`; `applications items: 0`; `analytics status: 200` |

The full-suite run used `TEST_DATABASE_URL`, `AGENT_DATABASE_URL` and
`MIGRATION_TEST_DATABASE_URL` pointed at the fresh migrated database and a
clean `--basetemp` outside the sandbox-managed temporary directory. Without
that basetemp, the WorkBuddy `sitecustomize.py` `tmp_path` broker produces
`FileExistsError` setup errors unrelated to the candidate.

### 11.3 Regression adjudication

Five of the six full-suite failures are pre-existing/environmental:
`test_agent_execution_phase4_{orchestration,registry,runtime_host,sandbox}.py`
fail identically on pristine `HEAD`. The sixth,
`tests/test_retrieval_thresholds.py::test_thresholds_filter_raw_scores_and_preserve_keyword_channel`,
passes on pristine `HEAD` and fails on the modified tree. The cause is the
unconditional guard at `retrieval.py:71`:

```python
async with self.engine.connect() as c:
    await require_legacy_libraries(c, tenant, body.kb_ids)
```

The pre-existing unit test yields `None` as its connection, so
`require_legacy_libraries` -> `one()` raises
`AttributeError: 'NoneType' object has no attribute 'execute'`. This is a
genuine Phase 2 regression of an existing test and blocks the full-suite
exit criterion. It is recorded as DTR-17 [P1] in
[11 §10.3](11-development-test-review.md#103-new-findings).

### 11.4 Residual selector/aggregate exposure

A focused probe seeded one enrolled and one legacy library on a fresh
migrated database. `GET /api/v1/knowledge-bases` still returned the enrolled
library. Code inspection confirms no `LEGACY_LIBRARY` predicate on
`KnowledgeService.bases` (called by `platform_routes.py::bases`),
`KnowledgeCenter.applications` or `KnowledgeCenter.overview`. The
`applications` and `overview` responses had no seeded rows or counts in this
probe, so those are code-level gaps rather than demonstrated leaks. The
[inventory](content-entrypoint-inventory.md#selector-aggregate-and-disclosure-re-verification-2026-12-06)
records them; DTR-18 [P1] tracks closure.

### 11.5 Test-exit assessment

The 2A PostgreSQL suites and static gates pass, and the pre-existing
regression suite is green apart from the new DTR-17 failure. The full
backend suite is therefore **not green**. P2-UT-03…05, P2-IT-03…05,
P2-CM-02 shared-profile evidence, the enrollment apply-disposition, SSO
fixture, complete readiness matrix and 2B lanes remain open. No CI run,
candidate SHA or owner acceptance disposition exists. Test exit criteria
remain open.

## 12. Fresh review round evidence (2026-12-06)

A new review was requested against the latest code. The candidate fingerprint
was reproduced unchanged (`7a7095f70a14…`), so §11 remains the executed
full-suite record for this candidate. This round re-ran the gates and
targeted suites and added one focused probe.

| Check | Result |
|---|---|
| `alembic heads` | `0085_knowledge_acl (head)` |
| `ruff check src tests` | `All checks passed!` |
| `ruff format --check` (19 files) | `19 files already formatted` |
| `scripts/check_architecture.py` | `architecture gate passed` |
| `git diff --check` | clean |
| `pytest tests/test_knowledge_acl.py tests/test_knowledge_acl_inventory.py -q` | `8 passed in 0.63s` |
| `pytest tests/test_knowledge_acl_persistence.py tests/test_knowledge_acl_routes.py -m postgres -q` | `4 passed, 2 warnings in 8.80s` |
| `pytest tests/test_retrieval_thresholds.py -q` | `1 failed, 3 passed` — DTR-17 reproduced |

The focused probe `/tmp/nd_probe/test_acl_toctou_probe.py` seeded an enrolled
library with an ALLOW binding in `enforce` mode, wrapped `AclReads.require_document`
so the binding was revoked and the revision advanced after the decision
committed but before the content read, and issued `GET /documents/{did}/source`.
Result: `PROBE revoke-after-decision status: 200 content disclosed: True
revoke happened: True`. This is the evidence for DTR-21 in
[11 §11.3](11-development-test-review.md#113-new-findings). The probe was
temporary, outside the repository, and did not change repository code or
tests. Route-principal inspection for DTR-20 is recorded in the same section.

No full-suite rerun was performed in this round because the candidate digest
is identical to §11; the `6 failed, 3317 passed, 15 skipped` result remains
bound to that digest.

## 13. Third review remediation (2026-12-06)

The local working tree is based on `db562793d14cdcf3ede24b4dd05ff597e20daa43`.
Development Alembic head remains `0085_knowledge_acl`. Its backend candidate
fingerprint is `0ed6192313970bc057e6a5116299af78286135681826aa2a4c8c17d847e7b665`,
calculated using the [review hash procedure](11-development-test-review.md#101-candidate-and-reproducible-identity).
The prior review remains a historical record for its own fingerprints.

| Finding | Code and execution evidence |
|---|---|
| DTR-17 | Move the protected-library exclusion into the retrieval base query. `tests/test_retrieval_thresholds.py` went from 1 failure and 3 passes to 4 passes. PostgreSQL still rejects protected combined retrieval and Skill dispatch. |
| DTR-18 | The PostgreSQL HTTP fixture checks a seeded legacy and enrolled library, two Knowledge Applications, search audit events, and the platform library selector. Protected applications and library usage are omitted, document and search totals exclude protected inputs, and explicitly targeted protected analytics return 404. |
| DTR-19 | Recomputed the fingerprint above. Integration remains at `0084_authorization_grants` and the development tree at `0085_knowledge_acl`. |
| DTR-20 | Both HTTP mutations now declare `Admin` and keep the repository live-role guard. The HTTP fixture checks `403 insufficient_role` for both viewer operations with zero ACL management audit rows from those requests. |
| DTR-21 | After the protected decision commit, the test revokes the grant before fetching each of six response types. All six return 404 and exclude the content marker. Review diff now selects version content and the legacy protection predicate in one statement. |

The targeted unit, retrieval and inventory selection passed 12 tests.
The PostgreSQL ACL persistence and route selection passed 4 tests with
2 existing Alembic deprecation warnings. The expanded PostgreSQL Phase 0/1,
Knowledge Workspace and Open Platform regression passed 35 tests with one
opt-in Milvus skip and 32 deselected. Lint, changed-file formatting,
architecture, migration head and patch whitespace checks passed.

### Full backend regression

`pytest -q --tb=short -rs --basetemp <unique directory under /tmp>` ran
against the same candidate with a fresh Docker PostgreSQL 17/pgvector
database migrated to `0085_knowledge_acl`. The harness supplied the
application and migration test database settings. Result: **3,323
passed, 15 skipped, 562 warnings in 548.49 seconds.** The five
environmental failures in the previous review's run did not recur.
The skips include the opt-in Milvus test and the Linux-only sandbox
acceptance checks. Full-suite success supplies regression evidence for
this local candidate.

## 14. Owner acceptance decision (2026-12-06)

The acceptance owner, JackChow, removed evidence- and governance-type review
points from the functional acceptance scope. They are not registered as
findings and are not considered in code or function acceptance checks for
this or subsequent phases. This is a scope decision, not a claim that the
underlying artifacts were produced.

Runtime exit evidence is complete: the threshold regression, selector
disclosure, ACL mutation route principal and revocation/disclosure race were
closed and verified ([§13](#13-third-review-remediation-2026-12-06)), and the
full backend suite has no Phase 2 regression. The Phase 2A verdict is
**fully passed**, recorded with owner, date and scope in
[07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
Phase 2B is a separate delivery; production activation is a separate approval.
