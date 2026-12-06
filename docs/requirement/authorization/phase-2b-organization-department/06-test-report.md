# Phase 2b — Organization and Department Test Report

> Status: Executed and accepted. The remediation candidate passed all 72 selected tests and the phase was fully accepted by owner JackChow on 2026-12-06; see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Production activation remains a separate approval.
> Created and executed: 2026-12-06 (Asia/Shanghai), Codex.
> Basis: [Test plan](04-test-plan.md), [design](03-technical-design.md), and [implementation breakdown](08-implementation-breakdown.md).
> Candidate: Local working tree on `feat/authorization-phase-2b-organization-department` based on `ebf0d122c5eee3b740f1e860bb2175fe84e6cb0e`, with Alembic head `0086_directory_projection`.

## Environment and results

The run used Python 3.12.13 and a dedicated PostgreSQL 17 database on the local
pgvector Docker container. The migration fixtures created independent databases.
Directory inputs, application users and endpoint payloads were synthetic.
The fixture advanced the application clock without waiting.

| Check | Result |
|---|---|
| Seven selected authorization and Knowledge test modules | **65 passed**, no failures or skips, 44.22 seconds. This includes eight Phase 2b tests and 57 regression tests. |
| Clean upgrade | Passed with `alembic upgrade head`. `alembic heads` returned the single head `0086_directory_projection`. |
| Ruff lint and architecture check | Passed. |
| Changed Python files | All four already formatted. Whole-source formatting flagged 52 existing files outside this change. |
| Warnings | 13 Alembic configuration deprecation warnings for `path_separator`. |

## Case-by-case results

Test node names below are in
[the Phase 2b test module](../../../../backend/tests/test_authorization_phase_2b_directory.py).
Status refers to the planned case. Passing assertions within a partial case
are recorded independently.

> This case-by-case table records the initial candidate. It is superseded by
> [Development review remediation](#development-review-remediation-2026-12-06),
> which records the accepted candidate's evidence, and by
> [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06).

| ID | Environment and evidence | Result |
|---|---|---|
| P2B-UT-01 | Python tests `test_directory_rejects_cycle_and_wide_external_id`. PostgreSQL fixture `test_tenant_identity_reporting_and_management_audit` exercised identical IDs, a missing local parent, a foreign manager and a reporting-only principal. | Pass. Distinct tenant UUIDs, invalid graph rejection and empty reporting-only membership were verified. |
| P2B-IT-01 | PostgreSQL `test_tenant_identity_reporting_and_management_audit`. Cross-tenant user and edges denied, rejected changes preserved the revision, and the tenant's scoped import audit matched the expected sequence. | Partial. Directory scope passed. A protected content read driven by organizational claims awaits the Knowledge consumer. |
| P2B-UT-02 | PostgreSQL `test_removal_duplicate_conflict_recovery_and_live_revision`. Two concurrent cursor-10 deliveries yielded one apply and one duplicate. Cursor 9 was ignored. The tombstone and revision remained 10 and 2 respectively. Conflict quarantined the stream and advanced revision to 3. | Pass. |
| P2B-IT-02 | PostgreSQL `test_removal_duplicate_conflict_recovery_and_live_revision`, `test_membership_expiry_and_live_user_status`, and `test_audit_write_failure_rolls_back_snapshot_and_revision`. A reconstructed repository resolved the current revision, denied stale proof and preserved the canonical subject across authoritative recovery. Expired and disabled users yielded no subject. An injected persistence fault rolled back cursor, nodes, audit and revision. | Partial. Directory restart and live proof passed. Worker-level replay, changed policy and zero handler dispatch remain to be exercised. |
| P2B-UT-03 | Authenticated HTTP/PostgreSQL `test_off_rejects_org_subjects_at_both_http_boundaries_without_rows` rejected both subject types at both routes. Freshness tests returned `MEMBERSHIP_STALE` with no organization subjects. | Partial. Default rejection is HTTP 422 from request validation. The planned enabled-lane evaluator and its distinct reasons remain open. |
| P2B-IT-03 | Authenticated HTTP/PostgreSQL `test_off_rejects_org_subjects_at_both_http_boundaries_without_rows`. Four HTTP 422 responses identified `body.subject_type`. Both binding tables had zero rows for the test tenant. | Partial. Default rejection and absence of binding side effects passed. A gated Knowledge read after a membership move and historical replay await T3. |
| P2B-CM-01 | `test_directory_revision_has_one_parent`, `test_directory_clean_reversible_and_populated_downgrade_guard`. Clean upgrade, empty downgrade, populated parent upgrade preserving an existing user, and downgrade refusal with directory state all passed. Mode faults covered at the directory store and default API boundaries. | Partial. Consumer startup, shadow comparison and live rollback remain open. |
| P2B-CM-02 | `test_tenant_identity_reporting_and_management_audit` asserted accepted and rejected import metadata. `test_audit_write_failure_rolls_back_snapshot_and_revision` verified atomic failure. | Directory audit passes for the exercised import events. Shared audit profile and export are evidence/governance scope exclusions under the [owner decision](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06). |

## Defects and disposition

| ID | Observation | Disposition and regression |
|---|---|---|
| D1 | The first implementation accepted a change from a department to an organization for the same external ID. Reusing a canonical ID across subject kinds would make existing bindings ambiguous. | A conflicting snapshot now leaves the accepted source and membership unchanged. The red assertion reproduced the defect and the final `test_membership_expiry_and_live_user_status` passed. |
| D2 | The Phase 2A empty-schema re-upgrade test migrated to `head` and compared it to the fixed old head. | It now compares to the migration graph head. Its downgrade and missing-binding-table assertions remain in place. The regression passed. |

## Remaining functional evidence

- R1. Prove organization-aware Knowledge disclosure, retrieval, history and
  dispatch under verified tenant, business and workspace scope. Assign to
  the Phase 2b and Knowledge implementation owners before full phase acceptance.
- R2. Verify real worker resume after a department move and after source or
  policy change. Assert that obsolete rights expose no content and cause no
  handler calls. Assign to the runtime and Phase 2b implementation owners
  before full phase acceptance.
- R3. The local fixture exercised a trusted server-side snapshot contract.
  A production directory provider, owner, freshness policy and enrollment
  remain pending. No production activation evidence was collected.

## Reproduction

From `backend/`, use a private environment file pointing to a dedicated
PostgreSQL role that can create test databases.

```sh
uv run alembic upgrade head
uv run pytest -q tests/test_authorization_phase_2b_directory.py \
  tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py \
  tests/test_knowledge_acl.py tests/test_knowledge_acl_routes.py \
  tests/test_knowledge_acl_inventory.py tests/test_knowledge_acl_persistence.py
uv run ruff check src tests migrations/versions/0086_directory_projection.py
uv run python ../scripts/check_architecture.py
```

The final test command reported `65 passed, 13 warnings in 44.22s`. The
four candidate Python files have the following SHA-256 checksums.

```text
4a37a8c01de0b08db751e3a3ca70bac041e1b416f4130a7e41aa281c871007fd  0086_directory_projection.py
6bf60e64370e220ee3da96ed7589ea02b868c3b4ac77b43b6fd958d8cf849425  directory.py
e66753b558dd34fb17a4834f36a86849eabd2d90d4ed612f06ec3cd1f0205a53  test_authorization_phase_2b_directory.py
d9eec2d1341537be52cd326c5ed080d478cd4ba0573e460e1bd8d0363bcbc82f  test_knowledge_acl_persistence.py
```

## Development review remediation (2026-12-06)

Candidate: local working tree based on `ebf0d12`, Alembic head
`0087_knowledge_org_subjects`. The combined SHA-256 of the 18 modified and
untracked backend files is
`59c4bbf782686969a92bc7c04e33e6ea88f92bd792ef2d4938b805d6e2faa990`.
For each file sorted by path, the input is the path, a null byte and the
32-byte SHA-256 file digest.

Re-executed on a freshly migrated PostgreSQL 17 test database with synthetic
directory and member fixtures. The candidate test run reported **72 passed,
14 warnings, 49.16 seconds**, with no skips or failures. All warnings are the
existing Alembic `path_separator` deprecation. Ruff lint, format on all 17
candidate Python files, architecture and patch checks passed.

| Review case | Executed evidence |
|---|---|
| P2B-IT-01 / DTR-01 | `test_tenant_identity_reporting_and_management_audit` verified cross-tenant rejection and reporting semantics. `test_directory_acl_disclosure_rechecks_membership_and_policy` exercised scoped organizational binding, direct HTTP content and keyword search. |
| P2B-IT-02 / DTR-02, DTR-03 | `test_directory_acl_disclosure_rechecks_membership_and_policy` moved the member between permit creation and materialization. HTTP returned 404 without content. A newly constructed worker refused the queued Run with retained content. An independently queued Run was refused by another fresh worker after a policy change. Both returned `AUTHORIZATION_REVISION_CHANGED` without preparing a Runtime model or Tool loop. |
| P2B-UT-03 / DTR-04 | `test_organization_rules_require_enabled_fresh_membership_before_matching` verified distinct disabled and stale reasons with no matched binding, and a positive match under a fresh proof. |
| P2B-IT-03 / DTR-05 | `test_off_rejects_org_subjects_at_both_http_boundaries_without_rows` verified default 422 responses and zero rows. The scoped PostgreSQL HTTP test proved a department move invalidated the previous searchable scope, an explicit grant made the new scope searchable, and revocation removed that result. Protected positive Tool delivery was not exercised. |
| P2B-CM-01 | `test_organization_acl_schema_retains_populated_bindings_on_rollback` verified empty downgrade and upgrade, refusal when a department binding existed, and row retention. |

From `backend/`, run the original reproduction command above and append
`tests/test_retrieval_thresholds.py` to the pytest file list. Use a new
dedicated database with `TEST_DATABASE_URL` and `AGENT_DATABASE_URL` set in
its private environment file.
