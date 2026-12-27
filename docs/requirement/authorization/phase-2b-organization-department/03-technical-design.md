# Phase 2b — Organization and department: Technical design

> Status: Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Protected Runtime/Tool disclosure remains a separate Knowledge ACL follow-on; production activation remains a separate approval.
> Revised: 2026-12-06 (Asia/Shanghai). Rechecked the merged Knowledge ACL baseline and recorded the T1/T2 proposal for owner disposition.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Tenant-local Directory projection is a new identity capability. Runtime must check its revision at use, independently from Role/USER grant storage.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Authority model | `core_platform/platform_services/identity/access.py::principal` resolves the existing user. The proposed directory store would live under the same identity package. | FR-1 |
| Synchronization | Propose a trusted server-side source adapter calling a sync service in the identity package. Reuse the tenant revision table used by `core_platform/authorization/repository.py::GrantRepository.evaluate`. | FR-2 |
| ACL integration | `business_capabilities/knowledge/routes.py::create_acl_binding`, `acl.py::evaluate_acl`, and `acl_reads.py::AclReads.require_document/disclosure` are the existing management and direct-read seams. Protected retrieval and replay require separate integration through `retrieval.py::Retrieval.search` and `core_platform/agent_runtime/engine.py::RuntimeEngine.run`. | FR-3 |

### Membership store and freshness

Allocate M-ORG-IDENTITY through the register; Knowledge subject expansion is a separate entry. Store organizations/departments with tenant-local UUIDs and unique (tenant, source_namespace, external_id); proposed grammar for external IDs treats them as opaque UTF-8 capped at 128 bytes, never parsed from model text. Separate hierarchy, reporting and membership edges, with tenant-scoped foreign keys and validity. Persist (tenant, source, stream) cursor, source observed_at, health and tombstone; authoritative higher cursor wins, duplicates are idempotent, equal-cursor conflicts quarantine the stream. Update the shared tenant authorization revision in the membership transaction and track source checkpoints separately. The owner must approve the source, freshness duration and stale policy. Protect with a deterministic clock fixture (e.g. 60 seconds); configured bound exceeded or source unknown means MEMBERSHIP_STALE.

L2 may use verified memberships only in independently enabled Knowledge ACL; L3 stays existing user/business/workspace predicates. A separate follow-on migration would extend Knowledge ACL subject constraints and preserve active uniqueness after Phase 2 acceptance and sync proof. The `0084` generic Tool grant CHECK stays USER/ROLE unless an independently approved expansion explicitly migrates it. Both APIs default-reject organizational subjects. Compare membership and policy revisions before evaluation and every Tool call; worker restart or resume cannot restore stale authority.

### Decisions required before implementation

Record authoritative source and identity owner, opaque ID/hierarchy/reporting choices, freshness and quarantine policy, and separately the ACL subject activation scope. Identity sync can ship independently; ACL activation depends on accepted Phase 2 plus proven T02 sync.

### T1/T2 proposal for owner disposition

- Start with a trusted server-side import adapter and synthetic fixtures. Bind the tenant, source namespace and stream in trusted configuration. Admit member edges only for existing users in the same tenant. A production directory binding requires the authoritative provider and identity owner to be recorded.
- Treat external identifiers as opaque UTF-8 strings up to 128 bytes. Carry explicit parent, membership and reporting edges. Reject foreign references and hierarchy cycles atomically. Reporting and hierarchy edges alone yield no membership-derived authority.
- Use one ordered cursor per tenant, source and stream. Use event identity and a canonical payload digest to distinguish a retry from a conflict. Drop older events without changing state or freshness. Quarantine on a conflicting equal cursor and retain the last accepted cursor and tombstones. Require an authoritative resync to restore readiness. Apply data changes and the tenant authorization revision in one transaction.
- Use a deterministic 60-second freshness bound for synthetic fixtures. Evaluate source health and freshness on use, including before dispatch and when resuming a run. Missing, expired or quarantined source proof cannot authorize an organization or department. A production freshness bound remains an owner decision.
- Keep organizational ACL activation behind the existing T3 gate. Any future Knowledge activation must recheck the membership and policy revisions at the disclosure boundary. Generic Tool grants retain the existing USER/ROLE subject model.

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

## Implemented slice contract

The requester directed development to continue on 2026-12-06. Use the
server-side import interface with synthetic data and leave production
integration pending. Within a trusted binding, each cursor describes a full
snapshot. Omission deactivates a node and revokes a membership; reappearance
preserves the canonical node UUID. One stream owns each tenant/source
projection, so independent streams cannot overwrite the same identities.
Stream recovery requires an explicitly designated authoritative snapshot
with a strictly higher cursor. Lower cursors and exact retries do not refresh
freshness. A single database transaction locks the stream, applies graph and
membership changes, records metadata-only audit, and advances the shared
tenant revision. Reads require an explicit binding and an enabled tenant user.

Implementation files for T1/T2 are
`backend/migrations/versions/0086_directory_projection.py`,
`backend/src/agent_platform/core_platform/platform_services/identity/directory.py`
and `backend/tests/test_authorization_phase_2b_directory.py`. The directory slice preserves the original grants boundary. The subsequent
review remediation extends Knowledge subjects in a separate migration. Do not expose an HTTP ingestion route from fixture configuration.

## Review remediation scope (2026-12-06)

Use an explicit tenant/business/workspace and directory-stream binding for
organizational Knowledge subjects. The setting is unset by default. A
separate migration expands only Knowledge subject types. Management checks
source freshness and a live canonical subject under the same transaction as
the ACL revision update. Direct reads match live claims and compare both
directory and ACL revisions before materialization. When the directory gate
is disabled or its proof is unavailable, a path with organizational rules
fails closed, including rules with a DENY effect. Generic Tool grants remain
USER/ROLE. This development candidate leaves production enrollment unset.

The review implementation uses `0087_knowledge_org_subjects`,
`knowledge/acl_directory.py` and the existing ACL repository and disclosure
guards. A protected keyword query validates at most 100 enrolled document
paths before ranking or loading content. Each permit keeps its Knowledge ACL
and directory revision. Both are revalidated under database locks during
disclosure. Protected vector search, reranking and mixed protected/legacy
requests are rejected in this lane.

Knowledge policy mutations also advance the shared tenant revision for scopes
with organizational bindings. The application wires
`applications/platform_runtime/knowledge_run_guard.py` into Worker restore.
A stale membership or policy revision terminates a restored Run before it
can start a model or Tool loop. A current revision alone cannot prove the
provenance of persisted text and summaries. The worker therefore refuses
Runs targeting enrolled libraries in the scoped lane, including Runs with a
current revision. The existing Knowledge Tool mapping remains closed for
protected libraries until durable provenance and pre-dispatch revalidation
can be verified.
