# Phase 2 — Knowledge ACL: Requirements

> Status: Requirements baseline approved. Phase 2A fully accepted by owner JackChow on 2026-12-06; Phase 2B is a separate subsequent delivery.
> Revised: 2026-12-05; acceptance recorded 2026-12-06 in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Functional contracts

### FR-1 — Evaluate protected KB and Document access

| Field | Contract |
|---|---|
| Trigger | Protected content request |
| Trusted inputs | authenticated principal ID, tenant/business/workspace, KB ID, Document ID, READ/SEARCH |
| Output and state | For the requested KB, require an independent scoped ALLOW; a deny on that path blocks it. A deny on another KB path does not block an independently authorized path. A document-wide DENY blocks all paths. No applicable ALLOW denies. |
| Denial and audit | ACL_DENY; ACL_SCOPE_MISSING; record matched ACL IDs and reason before disclosure |
| Trace | US-1, G1, AC-1 |

### FR-2 — Manage ACL and guard direct reads

| Field | Contract |
|---|---|
| Trigger | Admin mutation or content endpoint |
| Trusted inputs | trusted admin ID and scope, canonical subject, target ID, action, effect, idempotency key |
| Output and state | Write ACL, revision and management audit atomically; every reviewed content route uses the evaluator before output. |
| Denial and audit | ADMIN_REQUIRED; ACL_SUBJECT_INVALID; audit rejection with no grant mutation |
| Trace | US-2, G2, AC-2 |

### FR-3 — Filter protected retrieval

| Field | Contract |
|---|---|
| Trigger | Keyword/vector/hybrid search |
| Trusted inputs | trusted scope, KB, query, backend scope token, candidate limit, projection checkpoint |
| Output and state | Bounded prefilter and candidate budget; return only text hydrated after authoritative PostgreSQL recheck, including before rerank. |
| Denial and audit | ACL_PREFILTER_UNAVAILABLE; ACL_PROJECTION_STALE; deny protected retrieval, never fall back unfiltered |
| Trace | US-3, G3, AC-3 |

### FR-4 — Revoke and revalidate history

| Field | Contract |
|---|---|
| Trigger | ACL revoke, projection replay or message rebuild |
| Trusted inputs | document/version provenance, current ACL revision, conversation/run IDs, worker checkpoint and trusted principal |
| Output and state | Make revoke visible to next authoritative check; selectively omit/rebuild stale summaries and history; advance projection without re-embedding. |
| Denial and audit | ACL_REPLAY_UNVERIFIED; ACL_PROJECTION_STALE; audit omissions and expose projection checkpoint/lag |
| Trace | US-4, G4, AC-4 |

### FR-5 — Gate the knowledge query Tool

| Field | Contract |
|---|---|
| Trigger | Reviewed Tool call |
| Trusted inputs | trusted run binding, exact key/version, approved backend, IAM, policy, Profile and Tool grant |
| Output and state | Apply Phase 0/1 boundaries before Knowledge ACL; return authorized content only. |
| Denial and audit | RESOURCE_UNAVAILABLE; ACL_DENY; LEDGER_WRITE_FAILED; write metadata only and block dispatch on required ledger failure |
| Trace | US-5, G5, AC-5 |

### FR-6 — Enroll libraries explicitly

| Field | Contract |
|---|---|
| Trigger | Admin enrollment or legacy migration |
| Trusted inputs | reviewed per-KB disposition, approved seed binding IDs, scope, authenticated principal class |
| Output and state | Review and apply enrollment per library; leave explicit legacy behavior for unprotected entries. Protected empty ACL denies. Only trusted bound USER principals qualify by default proposal. |
| Denial and audit | ACL_ENROLLMENT_NOT_READY; ACL_PRINCIPAL_UNSUPPORTED; no silent conversion or service/channel impersonation |
| Trace | US-6, G6, AC-6 |

## User outcomes

- **US-1** — Readers can open only documents allowed for their selected library.
- **US-2** — Administrators can revoke document access and explain the change.
- **US-3** — Search results and reranking exclude documents I cannot read.
- **US-4** — A resumed conversation does not reuse material I can no longer access.
- **US-5** — A trusted assistant can query only the approved Knowledge content.
- **US-6** — A legacy library is migrated only when its owner approves enrollment.

## Cross-cutting requirements

Use the architectural baseline in §§6.3, 10.3 and 12.1–12.3. The [shared decision contract](../shared-decision-contract.md) is a draft traceability profile; phase-specific lane behavior is specified in [03](03-technical-design.md).

## Acceptance criteria

ACL-PATH also verifies A allows and B denies for the same document, then both deny after a document-wide DENY.

| ID | Outcome | Trace |
|---|---|---|
| AC-1 | ACL-EMPTY: protected KB A and linked D have no active ALLOW; GET source returns 404 and its decision is ACL_DENY. Applicable parent DENY produces the same result. | G1, US-1, FR-1 |
| AC-2 | ACL-REVOKE: two identical creates return one active binding ID; after revoke the revision advances and source/download/preview return no content. | G2, US-2, FR-2 |
| AC-3 | ACL-RANK: one allowed and two denied chunks yield exactly the allowed ID in the response and reranker capture. A stale or unsupported backend yields no vector dispatch. | G3, US-3, FR-3 |
| AC-4 | ACL-REPLAY: revoke D at r2 while projection is r1; the next model request contains zero excerpts from D and refresh makes zero embedding calls. | G4, US-4, FR-4 |
| AC-5 | ACL-TOOL: matching Tool grant plus Document DENY returns ACL_DENY and no excerpt; an unavailable required ledger yields zero Tool handler calls. | G5, US-5, FR-5 |
| AC-6 | ACL-ENROLL: legacy A is unchanged; enrolled B with empty ACL denies both source and search, and an unbound service caller obtains no protected result. | G6, US-6, FR-6 |

Freeze depends on [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).

## Approved business direction

The requester approved [AUTH-06](adr-auth-06-collection-boundary.md) and the first pilot policy. Individual pilot library IDs/ACLs, Knowledge owner assignment, supported retrieval backend and operational bounds are recorded separately before their relevant rollout gates.
