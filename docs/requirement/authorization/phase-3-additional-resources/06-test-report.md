# Phase 3 — Additional resources test report

> **Status** All Phase 3 tests executed and passing: the A1–A4 synthetic-scope suites and applicable C1–C3 gates, independently reproduced in [07 §Round 3](07-acceptance-report.md#overall-phase-3-acceptance-review--round-3-2026-12-07). Phase 3 was **fully accepted by owner JackChow on 2026-12-07**; see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). Production activation is a separate approval.
> **Date** 2026-12-06 (Asia/Shanghai); Round 3 reproduction and owner acceptance recorded 2026-12-07
> **Basis** [Phase 3 requirements](02-requirements.md), [test plan](04-test-plan.md), and [approved slice](slice-readiness.md).
> **Candidate** Branch `feat/authorization-phase-3-additional-resources` at base `17f2355f5851e6c87569870d64181b8d7c03811e` with the local backend delta identified in the appendix.

## Scope and environment

Executed in the local backend with Python 3.12, a dedicated Docker PostgreSQL 17 test database with pgvector, and the real FastAPI, persistence, Worker, Tool executor, IAM and grant paths. The database was migrated from empty to `0087_knowledge_org_subjects` and the head was checked again for the final run. HTTP tests used an ASGI client, synthetic local users and tenants, and a scripted model response. The provider boundary was stubbed during the Tool test. The test checked the actual Tool authorization decision and counted handler invocations.

The December 6 [Profile suite](../../../../backend/tests/test_authorization_phase_3_profiles.py) contained three pure tests and three PostgreSQL tests. The final run also exercised the affected Phase 0, 1 and 2b suites and existing Agent Config, Skill Library, Service Application and Tool Registry cases.

## Executed cases

### P3-UT-04 — Profile eligibility and version

**Passed.** `test_profile_contract_requires_exact_version_and_authorized_scope` exercised the current version, a stale version, a missing version, an operator, a viewer, a service credential and crossed tenant/business/workspace contexts. `test_published_profiles_and_runtime_tool_boundary` verified the database projection returns only the expected Agent ID, current version and display name. Draft, archived, unavailable and foreign Agents were absent. The response included `Cache-Control: no-store`.

### P3-IT-04 — Published version admission and Tool authority

**Passed.** `test_published_profiles_and_runtime_tool_boundary` used a real published Agent from a second tenant. Foreign, draft, archived and unavailable Agents returned the same 404 denial. The current Agent queued and completed a Run. The scripted model requested `ticket_lookup`. The Tool executor recorded `GRANT_DENY` with zero matching grants, and the Ticket handler was called zero times. PostgreSQL contained zero non-Tool grant rows. After v2 publication, v1 submission returned `RESOURCE_VERSION_MISMATCH` and a previously queued v1 Run failed before runtime construction. Disabling the model or a registered Tool removed the corresponding Profile from discovery and denied direct admission.

### P3-CM-01 — Readiness, behavior by mode and rollback

**Passed for Assistant/Profile.** `test_profile_enforce_requires_explicit_scope_and_tool_enforce`, `test_profile_rollout_preserves_pre_feature_fingerprint`, `test_off_mode_does_not_enable_explicit_profile`, `test_shadow_keeps_profile_closed_and_preserves_legacy_admission`, and `test_published_profiles_and_runtime_tool_boundary` verified:

- Default-off and Shadow discovery and selection deny uniformly. Legacy Run submission still queues in both modes. A pre-feature legacy fingerprint matches the current worker fingerprint.
- A synthetic Profile with an invalid or missing workspace, viewer credentials, cleared readiness, or an unavailable decision store does not queue a Run.
- A revision change before Worker start causes `AUTHORIZATION_REVISION_CHANGED`. Turning the Profile mode off preserves existing Run rows and stops a queued Profile before runtime construction. Profile Runs carry a fingerprint that cannot match a pre-feature Worker.
- The existing schema migrated from an empty test database. Assistant/Profile added no Alembic revision.

### P3-CM-02 — Decision audit and transactional failure

**Passed for Assistant/Profile.** `test_published_profiles_and_runtime_tool_boundary` inspected the scoped admission ALLOW, stale-version DENY, exact Profile restore decision, ungranted Tool denial and Agent publication audit. Assertions covered the selected Agent version, tenant/business/workspace, live and baseline revisions, correlation to Run, latency and credential/payload redaction. Records include the authenticated principal when available. Profile grant matches were empty. Faulting an admission audit returned `LEDGER_WRITE_FAILED` and rolled back the new Run and conversation. `test_shadow_keeps_profile_closed_and_preserves_legacy_admission` verified separate match and version-mismatch reasons in the ledger with a uniform external denial.

## Cases awaiting their candidates

- **P3-UT-01** Skill query evaluator and simulation.
- **P3-IT-01** Skill query publication, release binding and gateway boundary.
- **P3-IT-02** Metric API, grant and source integration. Internal complementary-disclosure and isolation assertions are recorded below.
- **P3-UT-03** Application/Tab route and release contract.
- **P3-IT-03** Application/Tab discovery, copied route and backing API.
- **P3-CM-01–02** Shared rollout and audit coverage for those three lanes.

## Development findings and residual items

- **D1, compatibility.** Initial Profile settings changed the legacy assembly fingerprint. The corrected implementation keeps rollout fields out of the fingerprint and marks only new Profile Runs with a separate fingerprint. The regression verifies both shapes.
- **D2, disclosure.** Initial Shadow version mismatch produced a different HTTP response. The regression checks uniform external denial and version-specific internal evidence.
- **D3, concurrency.** Review found a lock-order inversion with Agent publication. The version row now precedes the tenant revision lock in admission and restore, matching publication. Version replacement and revision drift were covered in the Worker tests.
- **D4, discovery.** Review found that a disabled model or Tool could leave an unusable Profile in discovery. Both conditions now have negative HTTP assertions.
- **R1, repository formatting.** The full source formatter flags 52 existing files on the base SHA and the candidate. Formatting passed for all ten changed Python files.
- **R2, rollout coverage.** The test lane used one application version, local-member sessions and a scripted model. SSO provisioning, mixed-version orchestration and production rollout were outside the December 6 test run. A Profile-specific fingerprint fails closed on any older worker, so deployed consumers must support it before enabling the new surface.

## Appendix — Reproduction and output

The December 6 Assistant/Profile candidate comprised 11 changed or new backend files and has content SHA-256 `b47726657e8ab32e3354a4438f77d1ba75e2d5c3a8bf4ccdac709409f6d245af`. The digest concatenates each sorted repository-relative backend path, a NUL byte and the binary SHA-256 of its file contents, then hashes that stream. The base commit is recorded above.

Run from `backend/` with `AGENT_DATABASE_URL` and `TEST_DATABASE_URL` set to the dedicated database.

```sh
uv run alembic upgrade head
uv run alembic current
uv run pytest -q -rs --maxfail=1 \
  tests/test_authorization_phase_3_profiles.py \
  tests/test_authorization_phase_0.py \
  tests/test_authorization_phase_1.py \
  tests/test_authorization_phase_2b_directory.py \
  tests/test_skill_library_contracts.py \
  tests/test_agent_config_execution_compat.py \
  tests/test_service_application_v2_contracts.py \
  tests/test_service_application_v2_services.py \
  tests/test_skill_library_api_postgres.py \
  tests/test_platform_postgres.py::test_registry_host_permissions_and_live_disable
```

The verification command reported the single Alembic head and the targeted pytest outcome below.

```text
0087_knowledge_org_subjects (head)
152 passed, 75 warnings in 76.76s (0:01:16)
```

`uv run ruff check src tests`, formatting for the changed Python files, the architecture gate and `git diff --check` passed. All pytest warnings were Alembic configuration deprecation warnings concerning `prepend_sys_path`.

## Follow-on results (2026-12-07)

The WorkBuddy-reviewed December 7 Metric follow-on candidate had 13 changed or new backend files and content SHA-256 `8e1652dc8e8ef3f62caae96ba9b8aa7f3bd0016be65548610b5248010ae380e5` under the appendix algorithm. This identifies the earlier follow-on results below. The review remediation candidate is recorded separately.

- **P3-UT-02 — Passed.** The [Metric disclosure tests](../../../../backend/tests/test_authorization_phase_3_metric_disclosure.py) exercised the minimum of five, small groups, exact day and catalog version, disallowed query shapes, and validation of an exhaustive and immutable status partition.
- **P3-IT-02 contract assertions — Passed in process.** The fixed partition with total 8 and groups of 5 and 3 denied both total and breakdown. Tenant, business and workspace mismatches returned `METRIC_QUERY_INVALID`. API, grant, ledger and sealed-source integration were outside this increment and remain open.
- **Metric and Assistant/Profile regression.** `uv run pytest -q -rs tests/test_authorization_phase_3_metric_disclosure.py tests/test_authorization_phase_3_profiles.py` on the dedicated PostgreSQL environment at `0087_knowledge_org_subjects` exited 0 with 26 passed in 9.44s. The six warnings match the Alembic configuration warning above.
- **Skill and Application baseline regression.** The Phase 0 Skill query and entry-point safety tests plus `tests/test_service_application_v2_contracts.py` exited 0 with 23 passed in 1.88s. These checks exercise existing contracts. The reviewed Skill adapter and protected App/Tab surface still require their own integration tests.
- Backend lint, formatting of the two new Python files and the architecture gate passed.

## Review remediation verification (2026-12-07)

The candidate contains 13 changed or new backend files and has content SHA-256 `798959fa42aa03f9c4375f7eccee8408f8d0c6d0c1f330a5db72532f60e38726` under the appendix algorithm. The only backend change since the reviewed `8e1652dc…` candidate is an added test in the Assistant/Profile test suite.

- **P3-IT-04 follow-up.** `test_sso_profile_pagination_engine_filter_and_role_change` passed against PostgreSQL. An enterprise identity received a real workbench session from the local SSO service. Requests returned two eligible profiles on separate pages, with `has_more` true on page 1 and false on pages 2 and 3. A seeded non-ReAct snapshot with a valid model binding was absent from all pages and returned `PROFILE_DENY` on explicit submission. Demoting the SSO operator after admission invalidated the session. The queued Run failed with `PROFILE_DENY` and made zero runtime-construction calls.
- **P3-CM-01 follow-up.** A temporary integration harness loaded `RuntimeWorker` directly from base commit `17f2355f5851e6c87569870d64181b8d7c03811e`, with its Knowledge guard and the legacy assembly fingerprint. It claimed a Profile Run and an ordinary Run from the same test queue. The old worker failed the Profile Run with `configuration_changed` before runtime construction. The ordinary Run completed with one scripted runtime call. This exercised the old worker implementation with the current repository and dependencies in one process.
- **Regression.** The appendix suite plus `tests/test_authorization_phase_3_metric_disclosure.py` and the temporary compatibility case completed on the dedicated PostgreSQL database at `0087_knowledge_org_subjects`. Result `174 passed, 79 warnings in 83.81s`. This comprised 173 repository tests and one temporary compatibility case. All warnings were the existing Alembic `prepend_sys_path` deprecation. Backend lint, formatting of the changed test file, the architecture gate and patch integrity passed.

The verification covered local SSO session issuance and acceptance. External identity-provider callbacks and full mixed-version deployment orchestration remain outside this verification.

## A1 publication code verification (2026-12-07)

The local 17-file backend candidate has content SHA-256 `edaa41151879196cb7d834d05c61cc79d3c1b3fcc43f5f67f0e5b86c5c12470a` under the appendix algorithm. It implements the A1 publication prerequisite in the [technical design](03-technical-design.md#a1-publication-prerequisite-2026-12-07).

- **P3-IT-01 publication portion — passed.** `tests/test_skill_library_api_postgres.py::test_reviewed_ticket_query_contract_is_offline_and_publishable` exercised the authenticated API. The default and wrong workspace remained blocked. The scoped ticket contract rejected a malformed UUID and an incompatible JSON output schema. Drafts using `propose_ticket` remained blocked. Two verified revisions published as v1 and v2, and rollback created v3. Gateway, retrieval, registry and Ticket handler captures were never awaited.
- **Regression — passed.** The appendix suite plus the Metric disclosure module ran against dedicated PostgreSQL at `0087_knowledge_org_subjects (head)`. Output `174 passed, 78 warnings in 81.18s`. This run contained repository tests only. The warnings were the existing Alembic configuration deprecation. Ruff lint, formatting for the changed Python files, the architecture gate and `git diff --check` passed.
- **Remaining P3-IT-01 evidence.** Exact active release binding on the Worker/application path, live `SKILL/USE` plus independent Tool authorization and their decision captures remain open.

## A1 exact current-version verification (2026-12-07)

The 18-file backend candidate has content SHA-256 `db8595244196917cb1a2d0be8a7bdb05dbdca4a2960e10320a47fb10bd67a38f` under the appendix algorithm. The updated publication test verified that explicit query selection returned the active v1, denied v1 with `RESOURCE_VERSION_MISMATCH` after v2 publication, and resolved v3 after rollback. The ordinary historical v1 read still returned the original version. Clearing the scope setting returned `SKILL_NOT_READY` for explicit query selection. The Skill API and contract suites plus the two Phase 0 Skill query and entry-point guard cases finished with `44 passed, 35 warnings in 19.51s` on the dedicated PostgreSQL database. Warnings were from the existing Alembic configuration. Backend lint, formatting for changed Python files, the architecture gate and the patch check passed.

This covers the publication and current-version selection portions of P3-IT-01. The scoped query adapter still needs Worker dispatch with independent Skill and Tool grant decisions.

## Round 2 remediation test results (2026-12-07)

**Candidate.** Local working tree on `feat/authorization-phase-3-additional-resources` at base `17f2355f5851e6c87569870d64181b8d7c03811e`. The 35 backend files have content SHA-256 `0ad0a92717d8e86b2beddf0df4c85ffd4888a20cdedeeffb3bc0e3cca9699839` using the appendix algorithm. Applying the same algorithm to all 40 backend and frontend files yields `c3e86ce9d2999e30b4641999a019d07bcbb09e21bca3e7dc8811bb1f2b2a2911`.

**Environment.** Dedicated Docker PostgreSQL with Alembic head `0090_application_tab_grants`, authenticated synthetic tenant and workspace, ASGI HTTP requests, and local Chromium. The A1 Worker used a scripted model response and captured calls at the reviewed ticket handler. The A3 browser test used controlled API responses. A separate PostgreSQL integration case exercised the real A3 API and decision store.

| Case | Exercise and observed result | Verdict |
|---|---|---|
| P3-IT-01 — Skill | Authenticated Skill draft test, publication and current-release selection remained scoped. Run admission and the Worker reached the reviewed Tool handler once with both grants. Missing Skill grant made zero model and handler calls. Tool denial and an authorization change between decisions made zero handler calls. Publishing v2 rejected a queued v1 Run. Recreating the Skill at the same numeric v2 gave a different publication UUID and preserved denial for the old queued Run and old grant. The correlated ledger held both grant IDs and omitted the ticket ID. Simulator and direct gateway negatives passed. | Pass for the reviewed synthetic ReAct Profile entry point |
| P3-IT-02 — Metric | The scoped HTTP seal/query path enforced the independent Metric grant. Default-off, missing scope, forbidden dimension, missing or revoked grant, and a duplicate seal were rejected. Both total and status reads denied disclosure for a 5+3 partition. For a 5+5 partition they returned 10 and the complete partition, respectively. Decision records omitted the returned counts and query dimension. | Pass for the sealed synthetic fixture |
| P3-IT-03 — Application/Tab | With an Application grant alone, discovery returned no release. Both grants revealed the same v2 release exposed by the backing GET. Old v1 and foreign-workspace reads returned no payload. Revocation or disabling serving hid discovery and denied the direct GET. Clearing configuration preserved the legacy route protections. Chromium verified that a copied console route hid the revoked Tab without fetching its protected payload, and that ordinary applications kept the existing tabs. | Pass for the synthetic application |
| P3-IT-04 — Assistant/Profile | PostgreSQL Profile regression covered admission of the exact current publish version, stale and foreign rejection, authorization after a role change, and zero Tool calls without an independent Tool grant. Profile grants remain absent. | Pass |
| P3-CM-01 — retained data and rollback | Upgraded a database containing a legacy Tool grant and downgraded with that grant intact. Invalid type/action pairs were rejected. Downgrades refused to remove populated Skill, Metric and Tab grant records. PostgreSQL refused updates and deletes on a sealed snapshot and retained it after refusing a downgrade even without Metric grants. | Pass in local PostgreSQL |
| P3-CM-02 — decision data | Checked allow and deny decisions. Skill audit excluded the ticket ID, Metric audit excluded the partition, and Tab audit recorded both correlated old-release denials without the Experience payload. Profile audit and ledger-failure cases remained green. | Pass in the exercised lanes |

Run the backend verification from `backend/` with the PostgreSQL fixture environment:

```sh
uv run alembic current
uv run pytest -q -rs --maxfail=1 \
  tests/test_authorization_phase_3_grant_migrations.py \
  tests/test_authorization_phase_3_metric_disclosure.py \
  tests/test_authorization_phase_3_profiles.py \
  tests/test_authorization_phase_0.py tests/test_authorization_phase_1.py \
  tests/test_authorization_phase_2b_directory.py \
  tests/test_skill_library_contracts.py tests/test_skill_library_api_postgres.py \
  tests/test_agent_config_execution_compat.py \
  tests/test_service_application_v2_contracts.py tests/test_service_application_v2_services.py \
  tests/test_platform_postgres.py::test_registry_host_permissions_and_live_disable
```

The final backend run exited 0 with **183 passed, 83 warnings in 100.37 s**. All warnings were the existing Alembic `prepend_sys_path` separator deprecation.

From `frontend/`, `npm run typecheck`, `npm run check:i18n` (4,208 translations in each of four locales) and `npm run build` passed. The build reported the Vite warning for chunks over 500 kB. With the local Vite server, `npm run test:e2e -- tests/service-apps.spec.ts -g 'governed experience|detail exposes only the seven'` passed both Chromium tests in 4.1 s. Backend Ruff lint, changed-Python formatting, the architecture gate and `git diff --check` passed.

**Coverage boundary.** The A1 case covers authenticated Profile Runs on the legacy ReAct path. Application-local Skill definitions and public execution paths were outside positive dispatch coverage. A2 used administrator-sealed synthetic counts with a test-only floor of five. It did not query operational data. The A3 fixture was detached from public delivery. These checks do not include rollout orchestration, external identity-provider callbacks or production traffic.
