# Phase 3 — Additional resource types: Implementation breakdown

> Status: T0–T4 complete; all four slices pass synthetic functional acceptance. **Phase 3 fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). Production activation remains a separate approval.
> Revised: 2026-12-07. Recorded the owner's full stage acceptance, the follow-on inventory and Metric disclosure increment.
> Revised: 2026-12-06. Refreshed merged Phase 2b baseline and recorded readiness candidates.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md), [design](03-technical-design.md), [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

## Dependency-ordered tasks

| Task | Deliverable | Gate | Trace |
|---|---|---|---|
| T0 | Recheck integration code and inventory entry points. Close the phase entry decisions in 03. | [09 requirements-review sign-off](09-requirements-review.md), review passed — development authorized 2026-12-05 (JackChow) | All FR |
| T1 | Inventory global publish/load; wire the reviewed Skill, release and Tool boundaries. Integration: skill_library/service.py; skill_library/testing.py; service_apps/runtime.py. | T0 and separate slice readiness | FR-1, AC-1, P3-IT-01 |
| T2 | Specify catalog, prove disclosure controls, then add grant resolution. Integration: platform_services/observability (inventory); proposed Metric Catalog and Query Service. | T0 and separate slice readiness | FR-2, AC-2, P3-IT-02 |
| T3 | Map identities, guard backing APIs, then filter navigation. Integration: service_apps/routes.py; service_apps/releases.py; frontend navigation and API clients. | T0 and separate slice readiness | FR-3, AC-3, P3-IT-03 |
| T4 | Derive resource views and bind version checks at publication and admission. Integration: agent_config/service.py; applications/platform_runtime/runtime_factory.py. | T0 and separate slice readiness | FR-4, AC-4, P3-IT-04 |

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `service_apps/runtime.py::ApplicationRuntimeResolver.resolve` | Application release runtime is distinct from global Skill library | Require path-specific mapping and simulation isolation. | JackChow (proposed document disposition owner; signature pending) |
| R2 | `authorization/resources.py::resolve_query_resource` | Current exact allowlist is Tool-only | Add per-slice adapters only after readiness. | JackChow (proposed document disposition owner; signature pending) |
| R3 | `business_capabilities/agent_config/service.py::AgentService.publish` | Existing publish model is authoritative | Assistant/Profile project existing versions; no new grant source. | JackChow (proposed document disposition owner; signature pending) |

Each slice has a separate readiness and acceptance record in [slice readiness](slice-readiness.md).

## T0 kickoff record (2026-12-06)

- Development branch `feat/authorization-phase-3-additional-resources` starts from `origin/integration` at `17f2355f5851e6c87569870d64181b8d7c03811e`. Phase 2b is present in the squash merge of PR #213. `uv run alembic heads` returned the single head `0087_knowledge_org_subjects`. M-RESOURCE-TYPES remains unallocated until an approved grant-backed slice needs it.
- The [readiness records](slice-readiness.md#candidate-contracts-for-owner-review) identify the current entry points, the proposed first implementation scope and decisions still needed. Assistant/Profile is the proposed first slice because it can reuse the existing Agent Config and IAM paths without new grant types or disclosure settings.
- RV3-01 is addressed by the dated correction in [09](09-requirements-review.md). RV3-03 inventory gaps are recorded in [03](03-technical-design.md). The shared decision profile remains draft guidance under the architecture baseline.
- `04` and `05` remain the feature test and acceptance plans. Baseline checks below only verify existing behavior at the kickoff SHA.

### Baseline verification

Ran locally with Python 3.12 and Docker PostgreSQL 17 with pgvector. `uv run alembic upgrade head` succeeded on a fresh, dedicated test database. The fixtures used synthetic tenants and the demo model backend. The initial non-database run had 43 passes and 37 database skips. The database-backed run supersedes that result for the overlapping cases.

From `backend/`, with `TEST_DATABASE_URL` and `AGENT_DATABASE_URL` pointing to the dedicated database:

```sh
uv run pytest -q -rs \
  tests/test_authorization_phase_0.py \
  tests/test_authorization_phase_1.py \
  tests/test_authorization_phase_2b_directory.py \
  tests/test_skill_library_contracts.py \
  tests/test_agent_config_execution_compat.py \
  tests/test_service_application_v2_contracts.py \
  tests/test_service_application_v2_services.py \
  tests/test_skill_library_api_postgres.py
```

Result: `145 passed, 68 warnings in 66.91s`, exit code 0. All warnings were from Alembic's existing `prepend_sys_path` separator deprecation. Relevant baseline nodes include `test_authorization_phase_0.py::test_skill_live_query_disabled_even_with_legacy_flag`, `test_authorization_phase_0.py::test_entrypoint_inventory_tracks_gateway_constructors_and_disabled_transport`, `test_authorization_phase_1.py::test_dispatch_matrix_preserves_query_only_boundary`, and `test_authorization_phase_1.py::test_reviewed_ticket_resource_resolves`. Phase 3 feature cases P3-UT-01–04, P3-IT-01–04 and P3-CM-01–02 were pending at kickoff. See the [Assistant/Profile test report](06-test-report.md) and [acceptance report](07-acceptance-report.md) for the first candidate's later evidence.

## T4 delivery (2026-12-06)

The requester selected Assistant/Profile first. The [technical design](03-technical-design.md#assistantprofile-first-implementation-2026-12-06) records the actual HTTP, Agent Config, run admission and Worker integration. The [test report](06-test-report.md) identifies the local candidate, checks the targeted regression set and documents the development review fixes. The [acceptance report](07-acceptance-report.md) records passed A4 and applicable C1–C3 gates for the synthetic scope. The remaining three slices keep their independent design and readiness prerequisites.


## Follow-on kickoff (2026-12-07)

The requester authorized starting T1–T3 on `feat/authorization-phase-3-additional-resources`. The branch carries the existing local Assistant/Profile candidate and its acceptance evidence. The latest inspected `origin/integration` (`4fed4ec`) adds the independent frontend workspace and does not change the inspected backend contracts.

- T1 — Inventory the current Skill publish selection and distinguish a global published Skill reference from release-local skill definitions. Record the typed adapter binding and dual Skill/Tool decision requirements before connecting the dispatch path.
- T2 — Implement and test the fixed-partition disclosure rule against synthetic data. Defer the source adapter, grant persistence and serving path until the defined source, audience and disclosure contract are ready.
- T3 — Map the published experience projection, draft editing and historical release APIs. Select a published-only consumer contract and establish actionable permission and alternate-response coverage before enforcing ACCESS.

The authorization migration register is unchanged. Each new grant pair still requires an exact adapter contract before the schema can permit that pair.

### Entry-point findings

- **Skill publication.** `SkillLibraryService.publish` requires a passed test for the exact draft revision. The current query simulator records `ENTRYPOINT_UNGATED`, so the first reviewed adapter needs an isolated contract simulator to reach publication through the supported path. Keep that fixture free of live Tool grants and provider calls. An application release builds its skills with `ApplicationReleaseService._skill_rows` and `_skill_from_row`; `ApplicationRuntimeResolver.resolve` reads those release-local keys. Preserve a typed global reference through both sides before connecting the reviewed Tool.
- **Application experience.** `ApplicationExperienceTab` calls `getApplicationExperience` without a version for editors. The same GET accepts historical versions and `GET /service-apps/{key}/versions` returns full release `config` via `_version_public`, including experience. Include that response, the app detail and previews in the boundary review so a Tab decision covers protected fields outside the primary GET.
- **Metric disclosure.** The first internal increment passed P3-UT-02 and the pure contract portion of P3-IT-02. The serving path and A2 remain open. See the [executed results](06-test-report.md#follow-on-results-2026-12-07).

## A1 code follow-up to overall acceptance (2026-12-07)

Implemented the scoped offline ticket lookup contract in the existing Skill Library test and publication workflow. The synthetic fixture uses the reviewed Tool argument model and records a contract outcome via the normal draft test endpoint. Release readiness recognises the approved built-in binding without invoking the registry or provider. The rollout setting remains unset by default. The integration case covers off, wrong workspace, wrong Tool, invalid input and result schema, immutable publishing and rollback.

OA-1 remains open for the exact active release resolver in the serving path, Skill grants, Tool authorization and dispatch evidence. OA-2 and OA-3 retain their source/audience and route/permission prerequisites. No new grant type or migration was introduced here.

## Round 2 remediation delivery (2026-12-07)

T1 now binds the reviewed Skill to the authenticated ReAct Profile Run and enforces independent grants at Worker dispatch. T2 serves the sealed synthetic partition through the governed Metric API. T3 derives Experience discovery and published release reads from the same server decision. The [migration register](../migration-allocation-register.md) records the three allocated revisions. The [test results](06-test-report.md#round-2-remediation-test-results-2026-12-07) and [acceptance record](07-acceptance-report.md#round-2-remediation-functional-acceptance-2026-12-07) cover all four slices and identify open owner decisions.
