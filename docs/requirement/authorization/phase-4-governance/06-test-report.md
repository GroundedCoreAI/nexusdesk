# Phase 4 — Governance test report

> **Status** — All targeted functional, regression and static checks passed. The candidate was **fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)**; see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08).
> **Executed** — 2026-12-08 (Asia/Shanghai) by Codex.
> **Basis** — [Requirements](02-requirements.md), [test plan](04-test-plan.md) and [approved T0 policies](03-technical-design.md#approved-t0-policies-2026-12-08).
> **Candidate** — Local `feat/authorization-phase-4-governance` working tree on `6f95a2540096ac3079e55a5ff0bc82d08b0e343e`. The final 41 changed or added backend and frontend files have content SHA-256 `68b34c02821bc5b8d98e8fdab14952093601c78bf123e7b3ee67f684cb4e9951` (Appendix A).

## 1. Scope and environment

| Environment | Configuration | Purpose |
|---|---|---|
| Local backend | macOS 27.0.1, Python 3.12.13, frozen backend dependencies | Contract tests, lint and architecture checks |
| Isolated PostgreSQL | Docker PostgreSQL 17.11 with pgvector, disposable randomly named databases, one Alembic head at `0095_governance_review` | Real database transactions, scoped FastAPI requests, migration and rollback checks |
| Local browser | Chromium via Playwright, Vite, synthetic API responses | Decision explorer visibility and scoped batch preview, confirmation and replay |
| Emergency drill | Three synthetic human identities, fixture step-up verifier, fixture clock and mandatory boundary | Approval integrity, use evidence, fault refusal, expiry, revocation and independent review |

## 2. Execution summary

| Check | Observed result |
|---|---|
| Focused Phase 4 final run | **20 passed**, no skips, in 22.82s |
| Targeted PostgreSQL regression | **111 passed**, no skips, in 90.97s, including the final Phase 4 case set. |
| Chromium | **2 passed** in 4.3s |
| Backend static checks | Ruff lint and the architecture gate passed. Formatting was evaluated as a local comparison. Current CI runs lint and the architecture gate. The base and candidate both report 51 existing source files, including the unchanged finding in `monitoring/service.py` cited in RV4-07. |
| Frontend checks | Typecheck, i18n and build passed. The dictionary check verified 4,235 keys across four locales. |
| Migration | Empty to head, populated legacy to head, downgrade with legacy decision rows retained, and refusal to discard emergency evidence. The populated `0094 → 0095 → 0094` case transferred the active quota and retained both older use events while guarding against new repeats. The clean-database upgrade/downgrade/upgrade test also passed in 4.12s. |

## 3. Unit cases

The original 13 scenario names were preserved. The node paths now follow the lane split.

- UT-01 and IT-01 are in [explorer](../../../../backend/tests/test_authorization_phase4_explorer.py).
- UT-02, IT-02 and the Knowledge delegation case are in [batch](../../../../backend/tests/test_authorization_phase4_batch.py).
- UT-03, IT-03 and collector coverage are in [simulation](../../../../backend/tests/test_authorization_phase4_simulation.py).
- UT-04 and IT-04 are in [emergency](../../../../backend/tests/test_authorization_phase4_emergency.py).
- CM-01, CM-02, HTTP rollout/delegation rolling-budget integration and the review migration are in [common](../../../../backend/tests/test_authorization_phase4_common.py).

| ID | Node and environment | Result and evidence |
|---|---|---|
| P4-UT-01 | `test_p4_ut01_explorer_limits_are_bounded`, Python. Cursor equivalence is exercised in IT-01 with PostgreSQL. | **Pass.** Rejected page limits 0 and 101. A valid foreign cursor and a nonexistent cursor returned the same unavailable result. |
| P4-UT-02 | `test_p4_ut02_preview_digest_preserves_order_and_canonical_fields`, Python. Transactional validation is exercised in IT-02. | **Pass.** Object-field ordering left the digest unchanged. Reversing operations changed it. A changed digest and an unconsumed preview from an earlier revision both denied before mutation. |
| P4-UT-03 | `test_p4_ut03_shared_grant_rule_preserves_explicit_deny`, Python. Paired reason codes and scope are exercised in IT-03. | **Pass.** ALLOW, DENY precedence and empty matches used the same function as live evaluation. |
| P4-UT-04 | `test_p4_ut04_step_up_is_fresh_and_exact_session`, Python. Workflow checks are exercised in IT-04. | **Pass.** A fresh assertion matched the exact session. A five-minute-old assertion and a different session were rejected. |

## 4. Integration cases

| ID | Node and environment | Result and evidence |
|---|---|---|
| P4-IT-01 | `test_p4_it01_scoped_cursor_export_and_legacy_backfill` and `test_p4_http_session_delegation_export_shadow_and_off`, PostgreSQL and ASGI | **Pass.** Three tied rows appeared in descending ID order over two pages without repetition. Missing, foreign and out-of-window targets were unavailable. Unmapped legacy scope was excluded. The scoped index appeared in the diagnostic plan with sequential scans disabled. CSV and workbench export used allowlisted metadata and `no-store`. An ordinary service credential was denied. |
| P4-IT-02 | `test_p4_it02_batch_fault_rolls_back_then_replays_once`, `test_p4_knowledge_batch_protects_delegation_and_uses_one_acl_revision` and the HTTP rollout case, PostgreSQL and ASGI | **Pass.** A real database fault on item two left zero grants and the original revision and wrote one failed audit outcome. Two parallel retries with the same replay key returned the same two IDs and one revision increment. A fresh evaluation observed the new ALLOW and revision. An active grant with a different validity period returned a conflict, and an identical grant returned a no-op with an unchanged revision. Old previews and Shadow previews were rejected. Knowledge created two bindings with one workspace revision increment, with foreign and revoked delegation denied. |
| P4-IT-03 | `test_p4_it03_revision_comparison_and_coalesced_alerts`, `test_p4_alert_collector_uses_the_live_sources_and_exact_scope`, PostgreSQL | **Pass for the reviewed v1 Ticket Lookup grant fixture.** Equal observations returned MATCH and changed observations retained both reasons and revisions. The simulator exercised only the grant evaluator and database. A crossed workspace probe was unavailable. Duplicate injections produced one alert per trigger. The live-source collector stayed quiet at four denials and alerted on the fifth across the coalescing-window boundary. It projected broad grant, readiness and the first rejected enrolled directory-stream event. The foreign directory stream was excluded. Emergency use exercised its transactional source in IT-04. |
| P4-IT-04 | `test_p4_it04_emergency_approval_use_review_expiry_revocation_and_immutability`, `test_p4_factory_registered_emergency_http_lifecycle` and the no-verifier HTTP case, PostgreSQL and ASGI | **Pass for the synthetic drill.** Self-approval, wrong version, approver self-review, expiry and revocation denied. An injected alert-store failure rolled back the use record. An exact successful use produced one durable alert and a correlated decision/audit pair. Independent review appended evidence. PostgreSQL rejected an update and refused a downgrade that would discard emergency history. With approved fixture adapters, application startup registered the service and authenticated HTTP sessions exercised request, approval, review and revocation. The same service handled use through the internal hook. Concurrent uses yielded one successful use and one `EMERGENCY_ALREADY_USED`. The no-service fallback denied all four HTTP endpoints and recorded zero emergency rows. |
| Delegation and console | HTTP and Knowledge cases above, plus [`frontend/tests/authorization-governance.spec.ts`](../../../../frontend/tests/authorization-governance.spec.ts) | **Pass.** The scoped caller could read and preview in the enrolled workspace. Crossed scope, self-delegation, a delegated attempt to grant access to the caller's own role, and revoked authority denied. Chromium verified hidden off-state UI, scoped requests, preview-before-confirmation and stable replay key on retry after a 503. |

## 5. Common checks

| ID | Node and environment | Result and evidence |
|---|---|---|
| P4-CM-01 | `test_p4_cm01_default_off_route_is_registered_and_closed`, HTTP rollout, IT-01 migration and IT-04 ledger guard, Python and PostgreSQL | **Pass.** Default Off closed the new surfaces. Shadow permitted only scoped batch preview, and Enforce could not consume that preview. Enforce startup without adapters was rejected with `EMERGENCY_GOVERNANCE_NOT_READY`. Disabled API behavior retained the decision rows. Empty and populated upgrades were exercised. Downgrade retained legacy evidence and refused removal of recorded emergency evidence. |
| P4-CM-02 | `test_p4_cm02_decision_schema_and_discovery_fails_closed`, IT-04 correlation, PostgreSQL | **Pass.** The one ALLOW and one DENY yielded scoped, allowlisted metadata. Evidence included real matched IDs, nullable schema fields, correct revisions and correlation. Export refused the audit-write fault. Separate pooled calls shared the 30-call discovery budget. A burst of 60 attempts spanning a minute boundary admitted 30, rejected the next 30, and recovered on the exact 60-second boundary. No request payload, prompt or credential appeared in the sampled decision/export evidence. |

## 6. Regression scope

The targeted PostgreSQL command exercised existing Phase 0 identity and runtime binding, Phase 1 query grants, Phase 2b directory and membership, Phase 3 grant migrations, sealed Metrics and Profile enforcement, and the Knowledge ACL HTTP routes. The suite reported the existing Alembic path-separator deprecation. Repository-wide suites and deployment CI are outside this local execution.

## 7. Defects found during verification

| ID | Observation | Disposition |
|---|---|---|
| D1 | The first directory alert implementation required a new column when an existing migration fixture ran the Phase 2b writer against its original schema. Four regression cases failed. | The directory writer preserves its old INSERT contract and attaches transaction-local source provenance. The new schema copies that provenance through a trigger. Old-schema directory cases and the governed collector can use the same writer. |
| D2 | The simulation test fixture created a grant effective after the database clock. | Moved the fixture effective time before the assertion, keeping the production clock and precedence rule intact. IT-03 now observes distinct revisions and reasons. |
| D3 | The first browser fixture returned an incomplete existing `/policy` response, so the access page threw before it could show the panel. The first Vite launch also lacked x64 optional binaries. | Completed the fixture contract and restored the matching cached binaries in ignored local dependencies. Chromium passed both cases and the frontend build completed. |
| D4 | Code review found a delegated organizational ACL-change path, a denial threshold missed across coalescing buckets, directory-stream attribution ambiguity, and silent reuse of a grant with a different validity period. | Restricted organizational ACL changes to administrators, counted denials in a rolling interval, recorded the actual directory source stream, and added explicit grant conflicts and per-operation change results. Added regression assertions to IT-02 and IT-03. |
| D5 | Live Ticket Lookup evidence left the resource type and version null despite resolving both. | The existing dispatch ledger writer supplies both values, and the Phase 0 regression asserts them on the real authorization ledger record. |

## 8. Residual scope

- The first simulator uses the reviewed exact v1 Ticket Lookup grant and revisions captured by this implementation. Broader policy-family simulation and pre-capture revision reconstruction have no local acceptance evidence.
- Emergency verification used a synthetic identity verifier and internal protected-use hook. Production adapter, assertion issuer, reviewer assignment and alert-destination validation belong to the separate release record.
- Physical decision purge and legal-hold integration remain unactivated. The scoped visibility interval and data retention on rollback were exercised.

## 9. Review remediation trace

| Review item | Resolution and evidence |
|---|---|
| RV4-01 | Factory injection and fail-closed startup. See `test_p4_enforce_refuses_startup_without_trusted_adapters`, the four-route fallback in the common HTTP test, and `test_p4_factory_registered_emergency_http_lifecycle`. Production activation still requires the live adapters in 07 L1. |
| RV4-02 | Strict rolling 60 seconds with at most 30 timestamps and one locked row per principal/workspace. `test_p4_discovery_window_releases_exactly_at_sixty_seconds` and `test_p4_database_discovery_budget_rejects_cross_minute_burst` verify the boundary and independent quotas. |
| RV4-03 | A single committed use per request. IT-04 races two calls and checks one use event. Failed alert persistence leaves the approval usable, and accepted use can be reviewed once. |
| RV4-04 | Single pilot retained. Crossed workspace denies, and 07 L4 records prerequisites for any expansion. |
| RV4-05 | The T0 update in [09](09-requirements-review.md) links the approved policy record and preserves the historical decision. |
| RV4-06 | Five test files retain the 13 scenario names. Seven additional cases cover factory behavior, rolling quotas, digest JSON types, the alert bucket and a populated review migration. The StepUpProof node also covers future, naive and wrong-user assertions. |
| RV4-07 | The local formatter comparison is documented in §2. The CI lint and architecture gates continue to run as configured. |

All seven review items were closed before the owner's verdict. The executed results above were independently reproduced and form the runtime basis for [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08).

## Appendix A — Reproduction

The content hash includes each changed or untracked backend/frontend repository-relative path in sorted order, a NUL byte and the binary SHA-256 of that file. It identifies the tested working tree without treating the base SHA as the candidate commit.

Run the following with the repository's PostgreSQL fixture role. `TEST_DATABASE_URL` and `MIGRATION_TEST_DATABASE_URL` should point to the isolated test environment. Migrate the dedicated regression database with `AGENT_DATABASE_URL` before running the test set.

```sh
cd backend
uv run --locked alembic upgrade head
uv run --locked alembic current
uv run --locked pytest -q --tb=short tests/test_authorization_phase4_*.py
uv run --locked pytest -q --tb=short \
  tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py \
  tests/test_authorization_phase_2b_directory.py tests/test_authorization_phase_3_grant_migrations.py \
  tests/test_authorization_phase_3_metric_disclosure.py tests/test_authorization_phase_3_profiles.py \
  tests/test_authorization_phase4_*.py tests/test_knowledge_acl_routes.py
```

```text
0095_governance_review (head)
20 passed in 22.82s
111 passed, 23 warnings in 90.97s (0:01:30)
2 passed (4.3s)
```

## Appendix B — PR CI follow-up

The first [PR CI unit job](https://github.com/GroundedCoreAI/nexusdesk/actions/runs/48094504475/job/147576930929) found that the monitoring scan required Phase 4 settings even when its caller supplied no governance configuration. The follow-up treats absent governance settings as Off, so the existing scan still closes its record after a collector error. The monitoring collector suite reproduced the failure and passed all five tests after the fix. Ruff and the architecture gate passed. The candidate fingerprint above continues to identify the owner-accepted development snapshot.
