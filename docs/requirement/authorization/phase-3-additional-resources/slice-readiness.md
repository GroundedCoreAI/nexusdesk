# Phase 3 independent readiness records

> Draft 2026-12-05. No slice is activated.

| Slice | Required identity and execution evidence | Current disposition | Independent report partition |
|---|---|---|---|
| Skill | Exact published query identity, global publish/load and application release resolver proof; simulation and direct gateway negative evidence | Pending; general execution excluded | 06/07 Skill (A1) |
| Metric | Catalog identity, bounded Query Service and approved disclosure profile | Pending | 06/07 Metric (A2) |
| Application/Tab | Exact server route/Tab contract and immutable release validation | Pending | 06/07 Application/Tab (A3) |
| Assistant/Profile | Exact Agent Config publish-version view and actionable permission derivation | Pending; no L2 grant source | 06/07 Assistant/Profile (A4) |

Each partition records candidate, enabled scope, tests, applicable hard
gates, owner and separate decision. Passing one provides no readiness for another.

## Skill entry-point inventory

| Route | Evidence point | Expected disposition | Test |
|---|---|---|---|
| Simulation | business_capabilities/skill_library/testing.py | Never call live provider or consume grants | P3-IT-01 |
| Global published load | business_capabilities/skill_library/service.py; exact live runtime symbol pending | Disabled until immutable adapter verified | P3-IT-01 |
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
