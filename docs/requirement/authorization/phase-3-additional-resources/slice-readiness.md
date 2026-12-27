# Phase 3 independent readiness records

> Draft 2026-12-05. Inventory and candidate contracts updated 2026-12-06 against integration `17f2355`. All four slices passed functional acceptance in the synthetic scope on 2026-12-07. **Phase 3 was fully accepted by owner JackChow on 2026-12-07**; slice readiness decisions are closed for the accepted candidate — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). Production activation remains a separate approval.

| Slice | Required identity and execution evidence | Current disposition | Independent report partition |
|---|---|---|---|
| Skill | Exact published query identity, global publish/load and application release resolver proof; simulation and direct gateway negative evidence | Scoped publication and ReAct Profile Worker dispatch passed with both live grants; application-local generic dispatch retains its existing denied boundary | 06/07 Skill (A1) |
| Metric | Catalog identity, bounded Query Service and approved disclosure profile | Sealed synthetic HTTP serving, grants and complementary disclosure passed; production source and policy are a production-activation input, not an acceptance blocker | 06/07 Metric (A2) |
| Application/Tab | Exact server route/Tab contract and immutable release validation | Published API and console navigation passed in the synthetic application; legacy editor reads remain restricted | 06/07 Application/Tab (A3) |
| Assistant/Profile | Exact Agent Config publish-version view and actionable permission derivation | Synthetic A4 passed on 2026-12-06; production activation pending | [Test report](06-test-report.md), [acceptance report](07-acceptance-report.md) |

Each partition records candidate, enabled scope, tests, applicable hard
gates, owner and separate decision. Passing one provides no readiness for another.

## Skill entry-point inventory

| Route | Evidence point | Expected disposition | Test |
|---|---|---|---|
| Simulation | `SkillLibraryService.run_test` invokes `SkillTestExecutor.execute`; `_query` returns `ENTRYPOINT_UNGATED` | Keep the proposed query simulation local with zero live calls or grant consumption; the existing executor also serves other skill kinds | P3-IT-01 |
| Global published load | `SkillLibraryService.publish` writes immutable `skill_versions`; `version` reads those records; no global query dispatch consumer was identified | Require a reviewed runtime resolver binding exact published identity before dispatch | P3-IT-01 |
| Application release | business_capabilities/customer_service/service_apps/runtime.py::ApplicationRuntimeResolver.resolve | Independently reviewed query and Tool checks | P3-IT-01 |
| Direct gateway | core_platform/tool_gateway/service.py::ToolGateway.execute | No legacy bypass | P3-IT-01 |

Enumerating contract test validates active route/dispatch registration against
approved inventory, checks exact version and requires behavior evidence for
all reachable paths. Unknown paths fail.

## Metric disclosure artifact

Approval must name catalog keys, immutable versions, allowed dimensions and
measures, grouping minimum, complementary-query release model and data owner.
Synthetic profile uses minimum 5: total 8, group A 5, group B 3. Releasing
both total and A would reveal B, so deny or suppress one. A production
threshold and permitted query families are pending separate owner approval.

## Application/Tab route contract

A server-owned (method, route template) inventory resolves a stable
Application/Tab key, action ACCESS and release ID. Example fixture maps
GET /applications/A/tabs/summary to tab:A.summary under published release R2,
with an explicit backing data endpoint mapped to the same decision.
UI discovery lists only actionable entries. Wrong release, unstated method,
missing permission and foreign scope return non-enumerating denial. Enumerate
real router symbols and supported methods before activation; the example is
a test contract, not an existing endpoint.

## Candidate contracts for owner review

### Skill / A1

Review one synthetic, customer-service ticket-lookup query Skill first. Pin its exact Skill Library key and active immutable version to the already reviewed Tool `tool:customer.ticket.lookup` at `v1`. A new runtime mapping must verify the scoped Skill Library identity before any model dispatch path can consume it. `ApplicationRuntimeResolver.resolve` currently consumes release snapshot skill entries, so an application-local skill key alone cannot stand for the global version. Require both `SKILL/USE` and `TOOL/INVOKE` with `ticket.read`. The owner decision must name the Skill key, version, binding and permitted synthetic audience after the runtime paths are reviewed. Production audience approval remains separate.

### Metric / A2

Consider `metric:runtime.run_count` at synthetic catalog version `v1` with `count` as the measure and one fixed, non-overlapping period and status partition. Prototype the existing k=5 test fixture by suppressing all sibling results and the total whenever a populated child is below the floor. Restrict callers to that fixed partition and canonical period so alternate filters, intersecting periods, repeated partial releases and the existing reporting endpoint cannot disclose a complementary result. Treat `ObservabilityService.summary` as source inventory and review its audience overlap before exposure. The owner decision must name the production source, approved query families, disclosure floor, complementary-release policy and data owner. The synthetic proposal supplies none of those production values.

### Application/Tab / A3

Consider `tab:<application-uuid>.experience` for a synthetic application. The console's `ApplicationDetail` currently defines this tab locally and the backing handler is `GET /service-apps/{key}/experience` (`get_application_experience`). The same handler can read versioned experience data or draft data, so an approved contract must explicitly delimit the published read path. Resolve the tenant-scoped application slug to its UUID and require the request to identify its current immutable release before accessing the published representation. Apply the same actionable permission and `APPLICATION/ACCESS` and `TAB/ACCESS` decisions in discovery and the backing API. Review indirect returns from `list_applications`, `get_application`, previews and release or delivery responses before accepting the route contract. The owner decision must approve the exact method/route mapping, which permission backs it and how existing editors retain valid draft workflows.

### Assistant/Profile / A4

Proposed first implementation is a synthetic-scope published Assistant/Profile view derived from `AgentService.catalog`, `publish` and `snapshot`. `platform_routes.agent_catalog` currently serves a general catalog, including draft or archived records when requested. `RuntimeAdmission.submit` is the existing authenticated run seam through `runtime_routes.start_run`. Begin with published-only discovery and the explicit profile-admission branch of that path. Derive discoverability from the existing ability to submit a Run in the trusted scope (the current run entry admits admin and operator). Require the exact active `(agent ID, published version)` before queuing. Test stale, archived and foreign versions and prove that an allowed profile still cannot dispatch an ungranted Tool.

`AgentService.snapshot` currently supports historical version pins. Existing Application, Channel, Open Platform and evaluation consumers use agent snapshots, so applying a global current-version condition there would change their established behavior. Inventory those consumers and keep the proposed profile check scoped to its approved admission contract. `RuntimeFactory.prepare_instructions` uses a persisted snapshot and can provide runtime evidence, but it is downstream of admission. The requester approved this scope first on 2026-12-06. See the [implementation contract](03-technical-design.md#assistantprofile-first-implementation-2026-12-06) and the [local A4 verdict](07-acceptance-report.md). The implementation uses the existing grant store and Agent Config.


## Follow-on decisions in development (2026-12-07)

- **Skill.** Draft the exact mapping from one synthetic Skill release to `tool:customer.ticket.lookup` v1. Skill Library history, current published versions and application-local releases are distinct inputs. Production use needs the exact Skill key and version, approved audience and enumerated runtime evidence.
- **Metric.** Use synthetic `metric:runtime.run_count` v1 over one sealed daily status partition. Select k=5 for the test fixture. A source owner must confirm the production population, immutable time granularity, measures, threshold, exposure audience and visibility of related observability aggregates.
- **Application/Tab.** Inventory the experience Tab under `ApplicationDetail` and the versioned branch of `get_application_experience`. Existing editor and version-history routes expose other representations. The published read contract needs a server-owned active release binding, an actionable permission and coverage of alternate representations. The existing experience GET uses the generic `Reader` principal dependency. The IAM catalog has no service-application or experience read permission, so the protected contract must choose or define a permission with the correct meaning before applying ACCESS.
