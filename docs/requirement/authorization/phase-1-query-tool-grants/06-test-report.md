# Phase 1 — Functional test report

> Status: Local verification complete; owner accepted the DTR follow-up candidate as a full pass on 2026-12-05.
> Date: 2026-12-05 (Asia/Shanghai)
> Basis: [Test plan](04-test-plan.md), [implementation breakdown](08-implementation-breakdown.md)
> Executor: Codex
> Candidate: `codex/authorization-phase-1` working tree based on integration `2ada9dd5c7918f1e521418bc8a870b52ca6c324f`.

> Candidate backend SHA-256: `23cfdd030a2d63fd85e5cc521cdec04591a2c4cbfd7b1000723053cf48a8b1b6`.

## Original candidate evidence

The next sections record the candidate independently reviewed in 10. See the final section for the updated candidate.

### Environment and traceability

Local macOS, Python from the backend uv environment, synthetic data, ASGI
clients and fresh PostgreSQL 17 databases on the existing isolated Docker instance.
The test database used a clean Alembic upgrade to the single
`0084_authorization_grants` head. No production seed or mode change was performed.

`phase1` below refers to `backend/tests/test_authorization_phase_1.py`;
`phase0` refers to `backend/tests/test_authorization_phase_0.py`.
A partial result means the named assertions ran and the remainder of the
planned scenario lacks evidence.

| ID | Result | Executed evidence and limits |
|---|---|---|
| P1-UT-01 | Pass | `phase1::test_exact_query_resource_rejects_invalid_candidates`, `test_reviewed_ticket_resource_resolves`, `test_resource_mapping_rejects_disabled_or_ambiguous`. Exact parsing, encoded/wildcard/malformed input, unavailable keys, version mismatch, disabled/ambiguous mappings. |
| P1-UT-02 | Pass through integration | `phase1::test_scoped_grant_lifecycle` on PostgreSQL. Anonymous and viewer denied, duplicate retains ID, expired ACTIVE replaced, USER DENY wins over ROLE ALLOW, scoped revocation increments revision. |
| P1-UT-03 | Partial | `phase0::test_query_policy_and_prehandler_ledger`, `test_query_missing_permission_denies_before_handler`, and `phase1::test_authenticated_seed_and_live_shadow`. Baseline permission/policy gates and internal enforce grant denial tested. Complete five-check and non-read matrices across all modes remain open. |
| P1-UT-04 | Partial | `phase1::test_authenticated_seed_and_live_shadow` verifies live role/grant revision and internal expiry. `phase0::test_http_authenticated_binding_and_spoof_rejection` verifies first Run baseline. Concurrent UI/resume and config/resource mutation matrix remains open. |
| P1-UT-05 | Partial | `phase1::test_shadow_comparison_taxonomy` covers five classifications with synthetic inputs. Deployed enforce readiness and fault-injection matrix remain open. |
| P1-UT-06 | Pass through integration | `phase1::test_scoped_grant_lifecycle` exercises wrong workspace with an otherwise matching binding. The internal enforce integration covers all three crossed dimensions and their decision records. |
| P1-IT-01 | Partial | Approved manifest byte-for-byte matches the server copy and the production mapping resolves. Resolver negatives were tested directly; the entire runtime mapping-failure matrix was not exercised. |
| P1-IT-02 | Partial | `phase1::test_authenticated_seed_and_live_shadow`, `test_scoped_grant_lifecycle`. Authenticated HTTP seed twice and revocation; authorization failure audited; CLI delivery and complete per-outcome audit field assertions remain open. |
| P1-IT-03 | Partial | Same test verifies shadow preserves baseline, internal enforce allows a matching grant and denies after revoke with no handler call. `phase0` protects zero-dispatch boundaries in off/shadow. |
| P1-IT-04 | Partial | Live role and grant revisions plus internal context expiration and baseline persistence. Full two-run/config/resource sequence pending. |
| P1-IT-05 | Partial | Shadow match and extra-deny logs have current revision and grant IDs. Ledger failures covered by Phase 0 regression; no deployed enforce readiness or Phase 1 cutover exercise. |
| P1-IT-06 | Pass with runtime seam | `test_authenticated_seed_and_live_shadow`: a crossed tenant, business or workspace denies before the handler; each decision records the attempted scope, no grant match, and no protected payload fields. |
| P1-CM-01 | Pass with runtime seam | `test_phase_one_clean_downgrade_and_reupgrade` and `test_scoped_grant_lifecycle`: empty downgrade/re-upgrade and populated refusal. Switching the tested dispatcher to off retains the revoked row and its audit while restoring the original Phase 0 outcome. |
| P1-CM-02 | Partial | Decision reasons, grant IDs, revision and representative management audit writes verified. Phase 0 RunView omits internal binding. Full per-outcome record content review remains open. |
| P1-CM-03 | Partial | `test_packaged_seed_matches_approved_manifest` and resolver cases cover the one reviewed resource. Live inventory and all-mode non-read coverage are still incomplete. |

## Findings

- The approved mapping is `ticket_lookup` v1 only. Phase 1 management uses
  HTTP endpoints; the planned CLI is still open.
- Production startup still rejects `enforce` with `ENFORCE_NOT_READY`.
  Enforce branch checks used the internal test seam. Shadow compares eligible
  baseline allows and preserves the baseline outcome.
- Role/enable and published-version mutations advance the revision. Complete
  resource/policy mutation coverage, readiness activation, and cutover/fault
  injection evidence are still open.

## Execution snapshot

Use a fresh isolated PostgreSQL 17 database with pgvector available, a fixture
role with CREATEDB, and a SQLAlchemy asyncpg URL in `TEST_DATABASE_URL`. Use
that same URL as `AGENT_DATABASE_URL` for the upgrade.

```sh
uv run --no-sync alembic upgrade head
uv run --no-sync pytest -q --tb=short \
  tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py \
  tests/test_access_control.py tests/test_runtime_postgres.py \
  tests/test_agent_execution_phase3_migration.py tests/test_agent_execution_phase4_migration.py \
  tests/test_routing_api.py tests/test_runtime_engine.py tests/test_tool_post.py
```

```text
127 passed, 20 warnings in 41.60s
```

Ruff lint, changed Python formatting, architecture, and patch whitespace
checks passed. Warnings were existing Starlette TestClient and Alembic
configuration deprecations. The candidate digest is SHA-256 of the binary
backend Git diff plus the sorted raw untracked backend paths and contents with
NUL separators. Documentation and local database setup are outside the digest.

## DTR follow-up (2026-12-05)

Backend candidate SHA-256: `87a6c3408bb1ebb403b34b1e65c5035bff793fe9225e4ca0b31cbe4861ab5027`, computed with the same method as
the original candidate. The nine-module command above ran again against a
fresh PostgreSQL 17 database at `0084_authorization_grants`.

```text
132 passed, 25 warnings in 46.62s
```

| Review item | New evidence |
|---|---|
| DTR-01 | `test_deployed_readiness_and_rollback` starts the actual ASGI lifespan. An unprepared reference fails startup, shadow preparation requires an authenticated admin and seeded scope, enforce starts and allows the tested query, clearing readiness blocks another query in the running process, and off restarts successfully. |
| DTR-02 | `test_shadow_faults_are_ledgered_and_enforce_blocks` injects a mismatched result scope and a bypass of a failed policy check. The ledger records `PRINCIPAL_SCOPE_MIXUP` and `BYPASS`; shadow preserves the baseline. |
| DTR-03 | `test_dispatch_matrix_preserves_query_only_boundary` tests off/shadow/enforce, IAM, policy, Profile, grant, ownership, and proposal/write/approval modes. Allowed and rejected cases are audited and a ledger fault blocks dispatch. Controlled fixtures exercise per-row behavior; Phase 0 owns handler-specific ticket data scope. |
| DTR-04 | `test_open_and_concurrent_first_messages_capture_independent_baselines` verifies UI-open timing, revision on publication, and separate durable bindings after concurrent messages. `test_authenticated_seed_and_live_shadow` exercises live role, grant and resource changes plus context expiry. Phase 0 retry covers restored bindings. |
| DTR-05 | `test_cli_routes_through_authenticated_api` checks seed/revoke HTTP transport with bearer authentication. Local ASGI tests exercise the backend endpoints and actual database mutation. |
| DTR-06 | Management rows are checked for actor, scope, action, resource, fields, outcome and timestamp on accepted/rejected outcomes. Decision samples check required fields and protected-field exclusion. Rejected revocations omit unknown values with explicit nulls. |
| DTR-07/08 | Corrected implementation paths, integration points and revision-contract capitalization in 03/08. |

Warnings are the existing Starlette TestClient and Alembic configuration
deprecations. No production credential, authorization seed, or config change
was used.
