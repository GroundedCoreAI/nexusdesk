# Phase 2 — Knowledge ACL: Technical design

> Status: Phase 2A fully accepted by owner JackChow on 2026-12-06; Phase 2B is a separate subsequent delivery. Production activation remains a separate approval.
> Revised: 2026-12-05; acceptance recorded 2026-12-06 in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06). Requirements review passed; development authorized.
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

### Evaluator contract (2026-12-05)

Pass the requested KB and the verified live access path to the evaluator.
Match active, unexpired rules on exact tenant/business/workspace, action, and
the trusted current USER or ROLE. A KB ALLOW is required on the selected path.
Apply a DENY on that KB or the linked document before considering allows.
A document ALLOW alone cannot establish a KB path. Return the matched IDs in
deterministic order for metadata-only audit. The persistence and request layers
must resolve live identity, scope and membership and record the decision before
disclosure. Use the architecture baseline for these boundaries while the shared
application profile is pending owner approval.

### ACL schema and revision

Allocate M-KNOWLEDGE-ACL through the register before creating Alembic files. Knowledge owns `knowledge_acl_bindings`, keyed by UUID with tenant/business/workspace, target kind KB/DOCUMENT and target UUID, canonical USER/ROLE subject, READ/SEARCH, ALLOW/DENY, ACTIVE/REVOKED/EXPIRED, optional expiry, actor IDs and created/updated/revoked timestamps. Validate target ownership and subject in the same trusted scope; partial uniqueness across scope, target, subject, action and effect for ACTIVE rows. Mutate matching ACL, Knowledge revision and audit transactionally. Keep Document and KB decisions out of the generic `resource_grants` and avoid registering each document centrally.

Protected vector reads require a bounded candidate budget and a scope filter token carrying KB, ACL revision and backend checkpoint. Proposed freshness rule: fail closed when backend checkpoint is behind the required ACL revision (zero tolerated revision lag for serving). Define bounded retries, queue lag observability and an owner-approved candidate cap before freeze; fixtures test a cap of 20, not a production value. PostgreSQL recheck remains mandatory even when checkpoint matches. Refresh metadata without re-embedding. pgvector plans must demonstrate filtering before ranking; Milvus needs corresponding filter and authorized recall comparison, or remains disabled.

### 2A repair implementation (2026-12-05)

Reserve `0085_knowledge_acl` against `0084_authorization_grants`. Use one row
per exact scope in `knowledge_acl_revisions` to serialize writes. Persist
create-operation IDs separately so a successful retry cannot recreate a
revoked binding. Keep activation state in `knowledge_acl_enrollments`, with
an evidence reference for each scoped KB. Initially no library is enrolled
by the migration and no production enrollment API is exposed. Synthetic
integration tests can seed enrollment rows in disposable databases.

The ACL repository validates a complete trusted principal scope and resolves
the live enterprise role. Direct route authorization checks scoped enrollment,
document membership and applicable rules before source, download, preview or
Markdown handling. A pathless request touching a protected library fails
closed. A protected explicit path requires a live enabled link. Direct
authorization uses the Knowledge mode and an enrollment reference. Off
stops the protected read lane, while legacy paths keep their baseline.
Persist decision metadata before content handling. Management audit and
revisions commit with the state mutation. Keep other inventory dispositions
pending until their own integration coverage exists. Until protected
retrieval is implemented, keyword queries exclude enrolled document links
before ranking and vector dispatch refuses an enrolled or mixed library
before embedding. Recheck document exclusion in the vector hydration query.
Shared content in mixed libraries is withheld while the 2B lane is closed.

### 2A post-review guard and shadow behavior

Keep legacy management, metadata, selectors and task operations closed to
enrolled libraries and libraries sharing enrolled documents. Apply the
predicate in the service transaction before returning data or scheduling
work. Hide affected entries from unfiltered task and review collections.
Scope rejection audits preserve the trusted partial scope in event details
and use the existing audit partition fallback; no ACL state is mutated.

In shadow mode the protected baseline stays closed. With a valid principal,
scope, membership and revision, compute a candidate decision and matched
IDs. Persist the candidate reason and comparison separately from the
baseline response decision. A candidate-only allow is flagged for review;
it cannot serve content. Off mode skips candidate evaluation.

### 2A completeness re-verification gaps (2026-12-06)

The re-verification in [11 §10](11-development-test-review.md#10-completeness-re-verification-2026-12-06)
found two runtime defects against this design. First, `Retrieval.search`
applies `require_legacy_libraries` unconditionally at the start of the search
transaction; a pre-existing unit test supplies no connection, so the guard
raises `AttributeError` and the backend suite regresses. The legacy-lane
predicate must be applied only on a real connection and must remain covered
by the existing threshold tests. Second, the selector and aggregate seams
named above are still unfiltered: `KnowledgeService.bases`,
`KnowledgeCenter.applications`/`overview` and the platform `bases` route
return enrolled library IDs or counts without a `LEGACY_LIBRARY` predicate.
A live probe confirmed that the enrolled library is returned by
`GET /api/v1/knowledge-bases`. Both defects must be closed and re-verified
before 2A acceptance; they are tracked as DTR-17 and DTR-18.

A fresh review round on 2026-12-06 added two more gaps recorded in
[11 §11](11-development-test-review.md#11-fresh-review-round-2026-12-06).
ACL mutation routes declare `Reader` instead of `Admin` (DTR-20), relying
only on the repository-layer admin check. More importantly, the ACL decision
transaction commits before the protected content read, so a revocation in
that interval is not detected and content is still disclosed (DTR-21).
The protected read must carry the recorded `live_revision` and recheck it
immediately before disclosure, or perform the decision and read in one
transaction. Architecture §12.2 requires stale state to be detected at
execution time.

### 2A disclosure binding and legacy aggregates (2026-12-06)

The protected decision ledger commits before content access. Carry the
authorized scope, principal, role, library/document, ACL revision and
earliest matched expiry into the content transaction. Revalidate the live
role, revision and enabled membership before fetching content, and hold
the ACL revision share lock through materialization. Once a decision is
stale, a new request must obtain a new decision. Preview results must
still identify the same authorized document. Legacy review diff uses a
single guarded statement for policy selection and version hydration.

Filter the legacy selector within the retrieval base query, leaving
protected bases unavailable. Filter applications that reference protected
libraries and remove protected documents, tasks, library rows and search
events from analytics. ACL management routes require the Admin dependency
and retain live repository authorization.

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
