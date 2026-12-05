# Phase 2b — Organization and department: Technical design

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Tenant-local Directory projection is a new identity capability. Runtime must check its revision at use, independently from Role/USER grant storage.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Authority model | `platform_services/identity` · `proposed organization membership store` | FR-1 |
| Synchronization | `platform_services/identity` · `proposed source adapter and sync service` | FR-2 |
| ACL integration | `knowledge/acl.py (Phase 2 dependency)` · `knowledge/retrieval.py` | FR-3 |

### Membership store and freshness

Allocate M-ORG-IDENTITY through the register; Knowledge subject expansion is a separate entry. Store organizations/departments with tenant-local UUIDs and unique (tenant, source_namespace, external_id); proposed grammar for external IDs treats them as opaque UTF-8 capped at 128 bytes, never parsed from model text. Separate hierarchy, reporting and membership edges, with tenant-scoped foreign keys and validity. Persist (tenant, source, stream) cursor, source observed_at, health and tombstone; authoritative higher cursor wins, duplicates are idempotent, equal-cursor conflicts quarantine the stream. Update the shared tenant authorization revision in the membership transaction and track source checkpoints separately. The owner must approve the source, freshness duration and stale policy. Protect with a deterministic clock fixture (e.g. 60 seconds); configured bound exceeded or source unknown means MEMBERSHIP_STALE.

L2 may use verified memberships only in independently enabled Knowledge ACL; L3 stays existing user/business/workspace predicates. A separate follow-on migration would extend Knowledge ACL subject constraints and preserve active uniqueness after Phase 2 acceptance and sync proof. The `0084` generic Tool grant CHECK stays USER/ROLE unless an independently approved expansion explicitly migrates it. Both APIs default-reject organizational subjects. Compare membership and policy revisions before evaluation and every Tool call; worker restart or resume cannot restore stale authority.

### Decisions required before implementation

Record authoritative source and identity owner, opaque ID/hierarchy/reporting choices, freshness and quarantine policy, and separately the ACL subject activation scope. Identity sync can ship independently; ACL activation depends on accepted Phase 2 plus proven T02 sync.

## Migration allocation

See [migration allocation register](../migration-allocation-register.md) for `M-ORG-IDENTITY`. Proposed identifiers are work keys and cannot be used as Alembic revision IDs.

## Modes, audit and invalidation

| Lane | off | shadow | enforce |
|---|---|---|---|
| Directory identity and sync (FR-1/2) | No membership-based authority; read-only fixture/sync preparation is separate | Compare fresh projection against existing authorized behavior | Check source freshness and membership revision before every protected decision/call |
| Knowledge subjects (FR-3) | Both provisioning APIs deny organization/department | Compute candidate membership in ready test scope; leave USER/ROLE outcome unchanged | Allow only separately approved Knowledge ACL subjects with fresh memberships; generic Tool grant API remains USER/ROLE |

CM-01 tests readiness, mode transitions and failures for these lanes. CM-02 tests the [shared decision contract](../shared-decision-contract.md) against architecture §12.1. Recheck live revision before protected decisions.

## Approved business direction

The requester approved prompt removal of obsolete membership-derived access on the next protected decision after the authoritative change is applied. Reporting relationships grant no automatic authority. Source choice, source delay/freshness policy and activation evidence remain pending.
