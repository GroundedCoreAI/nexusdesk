# Phase 3 — Additional resource types: Implementation breakdown

> Status: Draft for requirements review. Implementation and verification have not started.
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
