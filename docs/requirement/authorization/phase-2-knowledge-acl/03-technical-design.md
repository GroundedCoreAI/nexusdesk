# Phase 2 — Knowledge ACL: Technical design

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Direct source/preview and retrieval converge on one Knowledge evaluator. Existing vector calls are tenant/KB filtered only; SQL ACL and consumer replay are new integrations.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| ACL semantics | `knowledge/workspace.py` · `proposed knowledge/acl.py` | FR-1 |
| Management and direct content | `knowledge/routes.py` · `knowledge/workspace.py` · `customer_service/platform_routes.py` | FR-2 |
| Protected search | `knowledge/retrieval.py` · `knowledge/vector_store.py` · `knowledge/vector_backends.py` | FR-3 |
| Revocation and history | `knowledge/semantic.py` · `agent_runtime/worker.py` · `agent_runtime/engine.py` | FR-4 |
| Reviewed Tool exposure | `knowledge/tools.py` · `integrations/business_tools/platform_tools.py` | FR-5 |

### ACL schema and revision

Allocate M-KNOWLEDGE-ACL through the register before creating Alembic files. Knowledge owns `knowledge_acl_bindings`, keyed by UUID with tenant/business/workspace, target kind KB/DOCUMENT and target UUID, canonical USER/ROLE subject, READ/SEARCH, ALLOW/DENY, ACTIVE/REVOKED/EXPIRED, optional expiry, actor IDs and created/updated/revoked timestamps. Validate target ownership and subject in the same trusted scope; partial uniqueness across scope, target, subject, action and effect for ACTIVE rows. Mutate matching ACL, Knowledge revision and audit transactionally. Keep Document and KB decisions out of the generic `resource_grants` and avoid registering each document centrally.

Protected vector reads require a bounded candidate budget and a scope filter token carrying KB, ACL revision and backend checkpoint. Proposed freshness rule: fail closed when backend checkpoint is behind the required ACL revision (zero tolerated revision lag for serving). Define bounded retries, queue lag observability and an owner-approved candidate cap before freeze; fixtures test a cap of 20, not a production value. PostgreSQL recheck remains mandatory even when checkpoint matches. Refresh metadata without re-embedding. pgvector plans must demonstrate filtering before ranking; Milvus needs corresponding filter and authorized recall comparison, or remains disabled.

### Decisions required before implementation

Apply the approved [AUTH-06 ADR](adr-auth-06-collection-boundary.md) for Collection deferral, path precedence and pilot principals. Record actual library IDs and initial grants in [library dispositions](library-enrollment-disposition.md). Choose the supported backend, query budget and projection freshness bound before retrieval rollout. Accept 2A (ACL store, enrollment and direct reads) before 2B (protected retrieval/history and Tool exposure).

## Migration allocation

See [migration allocation register](../migration-allocation-register.md) for `M-KNOWLEDGE-ACL`. Proposed identifiers are work keys and cannot be used as Alembic revision IDs.

## Modes, audit and invalidation

| Lane | off | shadow | enforce |
|---|---|---|---|
| KB/Document and enrollment (FR-1/2/6) | Preserve explicitly legacy paths; protected enrollment stays unavailable | Evaluate approved enrolled scope without changing the authorized baseline | Require live scoped ACL before metadata or bytes; protected empty ACL denies |
| Retrieval and historical replay (FR-3/4) | No new protected search; stop already protected lanes that cannot safely run | Compare eligible candidates without returning new content | Require prefilter, live PostgreSQL recheck and provenance; stale lanes deny |
| Knowledge Tool (FR-5) | Unavailable | Record candidate parity; Tool remains unavailable to callers | Permit reviewed query dispatch only after Phase 2B and exact mapping readiness, with all existing checks |

CM-01 tests readiness, mode transitions and failures for these lanes. CM-02 tests the [shared decision contract](../shared-decision-contract.md) against architecture §12.1. Recheck live revision before protected decisions.

## Approved business direction

The requester approved [AUTH-06](adr-auth-06-collection-boundary.md) and the first pilot policy. Individual pilot library IDs/ACLs, Knowledge owner assignment, supported retrieval backend and operational bounds are recorded separately before their relevant rollout gates.
