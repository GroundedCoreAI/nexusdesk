# Phase 3 — Additional resource types: Technical design

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Resource adapters negotiate exact identity and verb independently. The current grant store validates Tool INVOKE only and must not accept new types before the migration and adapter contract are approved.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Skill | `skill_library/service.py` · `skill_library/testing.py` · `service_apps/runtime.py` | FR-1 |
| Metric | `platform_services/observability (inventory)` · `proposed Metric Catalog and Query Service` | FR-2 |
| Application and Tab | `service_apps/routes.py` · `service_apps/releases.py` · `frontend navigation and API clients` | FR-3 |
| Assistant and Profile | `agent_config/service.py` · `applications/platform_runtime/runtime_factory.py` | FR-4 |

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
