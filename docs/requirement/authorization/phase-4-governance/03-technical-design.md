# Phase 4 — Governance: Technical design

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Current decision scope is JSONB, so explorer fields and indexes need a migration. UI and alert consumers call scoped backend interfaces.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Decision explorer | `platform_services/observability/service.py` · `core_platform/authorization/ledger.py` | FR-1 |
| Grant and ACL administration | `customer_service/grant_routes.py` · `Phase 2 Knowledge ACL management API (future dependency)` · `admin settings UI (consumer only)` | FR-2 |
| Simulation and alerts | `authorization/shadow.py` · `authorization/repository.py` · `core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration)` | FR-3 |
| Emergency workflow | `authorization/repository.py` · `grant_routes.py` · `core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration)` | FR-4 |

### Decision schema and internal APIs

Proposed M-DECISION-INDEX: add nullable typed business/workspace columns to `authorization_decision_records`, index (tenant, business, workspace, created_at DESC, id DESC), backfill only validated JSONB scope and exclude unresolved legacy scope from scoped search. Write the full shared decision schema on new events, retaining only actual matched IDs. Join management audit to decision records by server-generated operation correlation ID when explicitly linked. Use a field allowlist CSV/JSON metadata export with expiry and retention policy; the owner/legal retention decision must specify duration, legal hold and delete versus access expiry. Test with a fixed clock and synthetic 30-day fixture, not a production retention mandate.

Explorer and simulation are internal authenticated, ownership-checked backend contracts. Admin UI is a narrowly scoped consumer, with no model/general policy endpoint. Rate-limit per actor/scope and use identical missing/foreign external errors. Reuse the pure rule evaluator for simulation; `shadow.py` may classify differences, but cannot supply an authoritative evaluator or live transport.

Proposed atomic bulk path: take the current tenant revision lock and compare signed/opaque preview ID, canonical batch hash and TTL; mutate all rows and increment the revision/row policy versions atomically. Roll back all rows and revision on any mutation failure and record the non-sensitive failure after rollback. Reject stale cache state at the next decision. Emergency authorization is separate, off by default, with strong authentication, distinct approver, time/intent binding, immutable audit, alerts and independent review.

### Decisions required before implementation

Record authorized operator roles, legal retention/export owner and periods, atomic bulk semantics approval, and emergency approval/authentication/expiry rules. Define event coalescing thresholds before rollout. No production decisions are implied by the proposed values.

## Migration allocation

See [migration allocation register](../migration-allocation-register.md) for `M-DECISION-INDEX`. Proposed identifiers are work keys and cannot be used as Alembic revision IDs.

## Modes, audit and invalidation

| Lane | off | shadow | enforce |
|---|---|---|---|
| Audit explorer and simulation (FR-1/3) | New endpoints closed; existing audit boundary unchanged | Compare filters and rules on authorized fixtures only | Authenticated scoped metadata only; simulation never dispatches Tools |
| Bulk management (FR-2) | Existing single-operation management only | Validate preview/revision without mutating grants | Commit only approved batches and invalidate stale decisions |
| Emergency access (FR-4) | Closed independently | Run synthetic approval/expiry drills without elevation | Separately approved exact intent and scope, with strong authentication, immutable audit and alerts |

CM-01 tests readiness, mode transitions and failures for these lanes. CM-02 tests the [shared decision contract](../shared-decision-contract.md) against architecture §12.1. Recheck live revision before protected decisions.

## Approved business direction

The requester approved administrator or delegated sub-administrator handling of governance. Sub-administrators operate only within explicit delegated scopes and actions. Emergency requests need a different authorized approver and expire automatically. Retention periods, emergency duration and operational approvals remain pending.
