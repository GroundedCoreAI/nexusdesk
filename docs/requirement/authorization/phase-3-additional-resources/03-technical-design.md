# Phase 3 — Additional resource types: Technical design

> Status: **Phase 3 fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). All slice readiness decisions are closed for the accepted synthetic candidate; the development inventory is in [08](08-implementation-breakdown.md). Production activation remains a separate approval.
> Revised: 2026-12-07. Recorded the owner's full stage acceptance and closed slice readiness.
> Revised: 2026-12-06. Recorded the observed integration seams and the candidate review boundary.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Resource adapters negotiate exact identity and verb independently. The current grant store validates Tool INVOKE only and must not accept new types before the migration and adapter contract are approved.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Skill | Inventory only for global execution: `business_capabilities/skill_library/service.py` (`SkillLibraryService.publish`, `version`, `run_test`). Existing boundaries: `SkillTestExecutor._query`, `ApplicationRuntimeResolver.resolve`, `ToolGateway.execute`. | FR-1 |
| Metric | Inventory only: `core_platform/platform_services/observability/service.py::ObservabilityService.summary` and `applications/customer_service/platform_routes.py::summary`. A governed catalog/query adapter is proposed in [slice readiness](slice-readiness.md). | FR-2 |
| Application and Tab | `business_capabilities/customer_service/service_apps/routes.py::list_applications`, `get_application`, and candidate `get_application_experience`; `releases.py::ApplicationReleaseService`; `frontend/src/features/service-apps/detail/ApplicationDetail.tsx` consumes discovery. | FR-3 |
| Assistant and Profile | `business_capabilities/agent_config/service.py::AgentService.catalog`, `publish`, `snapshot`; `core_platform/agent_runtime/admission.py::RuntimeAdmission.submit`; runtime consumers are listed in [slice readiness](slice-readiness.md). | FR-4 |

### Exact resource contracts and schema

Use business-owned adapters/views with exact key/version resolution, no new standalone registry. Proposed keys: `skill:<namespace>.<slug>` + immutable release version, `metric:<namespace>.<slug>` + catalog version, `application:<uuid>`, `tab:<app-uuid>.<slug>` + application release ID. Namespace/slug use lowercase ASCII alphanumerics, underscores or hyphens, and UUIDs use lowercase canonical form. Exact grant pairs follow architecture §4.4: SKILL/USE, METRIC/QUERY, APPLICATION/ACCESS and TAB/ACCESS. ACCESS requires an underlying actionable permission. TOOL/INVOKE remains separate. Assistant/Profile derive discovery from existing actionable IAM and active Agent Config publish version; no L2 ACCESS grant.

`0084_authorization_grants` only supports TOOL/INVOKE/USER/ROLE. Reserve an additive resource-type/action migration per approved slice via M-RESOURCE-TYPES; define valid type/action pairs and retain exact scoped active uniqueness by type, key, version, action, subject and effect. Contract-test every active grant resolves to exactly one active resource/version, or fails closed. Update revision on publication, revocation and release change; invalidate the previous key/version, never follow it automatically.

### Decisions required before implementation

Approve each slice through [readiness and path inventory](slice-readiness.md). Skill means a reviewed query adapter only; general execution requires a separate scope/security approval. Metric disclosure proposal uses fixture k=5 and denies differencing against suppressed groups; approve actual metric IDs, measures, dimensions, numeric floor and cross-query policy in the named artifact before exposure. Approve server-owned Tab/route and release binding. None of the four slices are activated solely by this suite.

## Migration allocation

See [migration allocation register](../migration-allocation-register.md) for `M-RESOURCE-TYPES`. Proposed identifiers are work keys and cannot be used as Alembic revision IDs.

## Modes, audit and invalidation

| Lane | off | shadow | enforce |
|---|---|---|---|
| Skill query adapter (FR-1) | New Skill USE lane unavailable | Compare Skill/underlying Tool checks without opening new provider dispatch | Permit only reviewed versioned read query; separately require Tool INVOKE |
| Metric and Application/Tab (FR-2/3) | No new aggregate or Tab grant exposure | Compare scoped QUERY/ACCESS with existing discovery or trusted fixtures | Serve only reviewed aggregate or release-bound access after independent readiness |
| Assistant/Profile view (FR-4) | Existing Agent Config checks continue | Compare derived visibility against current behavior | Enforce actionable permissions and exact publish-version binding; never create independent L2 grants |

CM-01 tests readiness, mode transitions and failures for these lanes. CM-02 tests the [shared decision contract](../shared-decision-contract.md) against architecture §12.1. Recheck live revision before protected decisions.

## Approved business direction

The requester approved retaining per-resource, audience-specific activation and aggregate-only handling where metrics could expose individuals or small groups. No slice priority, audience roster or production disclosure threshold was supplied.


## Assistant/Profile first implementation (2026-12-06)

The requester approved Assistant/Profile first, using a synthetic tenant. The approved HTTP surface is published profile discovery at `GET /api/v1/assistant-profiles` and exact profile selection on the existing `POST /api/v1/runs` with optional `profile: {agent_id, version}`. Discovery returns only Agent Config identity, version and display name, paged by API request. Legacy Agent management, conversation pins, and run requests without a profile retain their existing paths. The first runtime contract covers the existing ReAct runtime and local/SSO admin and operator identities. Profile requests explicitly select the approved workspace using `X-Workspace-ID`. Non-ReAct configurations remain on their existing management and execution surfaces.

`business_capabilities/agent_config/profiles.py` derives eligibility from the authoritative Agent Config publish pointer, signed-in IAM and the exact configured tenant/business/workspace. Discovery and admission filter disabled model profiles and unavailable registered Tools using their current published state. Admission locks the current Agent row before the authorization revision, holds both while queuing the selected snapshot, and records its allow decision in the same transaction. A profile-only fingerprint marks these runs internally, so older workers fail before starting them. Rollout settings stay outside the legacy fingerprint. The composed worker guard rechecks that binding, current publish pointer, current user role and authorization revision before starting a marked run. Profile selection does not create a grant, change Tool resolution or confer Tool permissions.

A separate default-off profile mode and one exact scope in Settings control the lane. Shadow records candidate outcomes from explicit requests without exposing profiles or queueing runs. Enforce requires the existing Phase 1 Tool enforce readiness so an otherwise allowed Profile cannot run an ungranted Tool. Profile operations check readiness live. Switching off disables the new surface and refuses queued profile runs while preserving their existing data. The Profile slice reuses the existing schema and ledger, so M-RESOURCE-TYPES stays unallocated. Production activation still requires its own approval.


## Follow-on development contracts (2026-12-07)

The requester authorized starting the three remaining slices. The [readiness records](slice-readiness.md) distinguish implementation work in the synthetic scope from the later decisions needed to expose data or dispatch Tools.

For Metric, first implement the business-owned disclosure rule in `business_capabilities/customer_service/metrics.py`. The candidate accepts one scoped, sealed daily partition of five exhaustive Run statuses. Its query contract supports only `metric:runtime.run_count` catalog version `v1`, the snapshot's exact day, and count with either no dimension or the complete status partition. A caller cannot choose a subperiod, segment, alternative measure or independent filter. The rule rejects any positive group below five or a total below five, for both query forms. Both query shapes use the same disclosure decision for a given immutable snapshot. The test population counts Runs. A production disclosure contract must define the protected unit and bound contributions by that unit. The first increment has no HTTP, grant persistence or live data binding. A serving adapter still needs an authorized source and audience, stable period storage and a review of overlapping reports before it can release aggregates.

For Skill, the synthetic ticket adapter needs a server-owned binding from a scoped Skill Library key and publish version to the reviewed Tool version. `SkillLibraryService.version` retrieves a named historical version, while `publish` updates the current pointer in the same transaction. Require the exact current pointer and immutable definition at selection. A service application release currently contains application-local skill definitions, so it must carry a separately typed global Skill reference before the runtime can enforce both authorizations. `SkillTestExecutor._query` and the direct gateway continue to deny live generic query dispatch.

For Application/Tab, isolate the published read projection from draft editing. `get_application_experience` currently serves both draft and arbitrary historical versions via an optional version parameter. `ApplicationReleaseService.get_version` resolves history; the protected consumer must match the active release and read only the requested published tab payload. Enumerate sibling API responses that may contain the same published fields before marking server and discovery parity complete.

## A1 publication prerequisite (2026-12-07)

The overall acceptance review identified the full A1 serving path as open. The first code increment enables the normal publication workflow for one scoped synthetic query contract. The server selects the contract only for the persisted Skill Library key `ticket-lookup-query` in the explicitly configured tenant/business/workspace. The selected definition must declare exactly the reviewed business Tool `ticket_lookup` (`tool:customer.ticket.lookup` v1), a required string `ticket_id` and a JSON response. The contract has no additional model, knowledge or handoff dependencies.

The test executor validates input with the existing ticket Tool argument schema and validates a deterministic synthetic result against the Skill's declared output schema. It records a contract outcome with zero model, Tool or data-provider dispatch. Publication and rollback readiness use the same server-side selector and recognise the reviewed built-in Tool for this contract. Generic Skill tests keep the existing live-query denial. The scope setting is unset by default. This increment leaves application release binding, live `SKILL/USE`, dual authorization, and production activation pending.

### A1 current-version resolution (2026-12-07)

The existing Skill version endpoint accepts an explicit `current_query=true` selection for the approved synthetic query contract. This uses existing Skill read permission and returns a version only if the requested key resolves to the current, non-archived, scoped publication and its stored definition and digest match the reviewed contract. Historical version reads retain their existing semantics. A stale version on the explicit selection returns `RESOURCE_VERSION_MISMATCH`. Disabled scopes, unknown keys, unpublished or archived Skills and invalid definitions return `SKILL_NOT_READY`. This selection has no runtime dispatch or grant effect. The underlying resolver accepts an existing database transaction for later reuse by the authorization path.

### A1 governed Worker dispatch (2026-12-07)

The first execution surface is the existing authenticated ReAct Profile Run admission with an explicit `query_skill_version` for `skill:customer.ticket-lookup-query`. A separate default-off switch enables this synthetic lane in the already configured Skill scope. It requires live Phase 1 Tool enforce and the existing Profile admission path. The first Worker integration uses the existing ReAct dispatch path. An execution fingerprint distinct from the legacy and Profile fingerprints fences marked Runs on older workers. Application-local HTTP skills have no implicit binding to the global Skill.

An authenticated admin can create the `SKILL/USE` grant for the exact current immutable Skill version through the grant API. Reuse scoped USER/ROLE, deny precedence, expiry and revocation. The Run and grant carry the immutable publication UUID. Worker startup rejects a changed publication even if a recreated Skill uses the same version number. Before the reviewed handler runs, require independent Tool and Skill decisions from the same live authorization revision. Record the correlated Skill decision with the matched grant IDs in the existing ledger. Grant storage migration is `0088_skill_use_grants`, whose downgrade refuses to remove existing Skill grant records.

### A2 governed synthetic Metric route (2026-12-07)

A default-off, exact synthetic scope and day enable a sealed daily snapshot supplied by an authenticated admin. The snapshot has no live runtime source and its scope/day key is immutable. `POST /api/v1/metrics/run-count/query` requires existing `observability.read` and the independent `METRIC/QUERY` grant for `metric:runtime.run_count` v1. It applies both total and status requests to the same sealed population and records a metadata-only decision before returning an aggregate. The storage migration is `0089_sealed_metric_grants`. Production population, contribution limits and audience remain open.

### A3 governed published experience Tab (2026-12-07)

A default-off scope and application UUID identify the synthetic application. The server owns its experience Tab and resolves the current immutable release UUID. The application detail response carries discovery for the published Tab. The backing experience GET requires that same release UUID, the actionable experience-read permission, and both exact application and tab grants. Stale and denied published requests return the same unavailable response. Legacy draft experience and previews remain available to authorized editors. For other users, the configured application omits the experience payload from the list, detail and historical-version responses and denies preview alternate routes. Grant history keeps these protections in effect when serving is disabled and the activation target is cleared. The synthetic fixture remains detached from public channels or Open Platform targets. The UI uses the server's discovery decision and passes the release ID to the backing API.
