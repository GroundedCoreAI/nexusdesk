# Phase 2 — Knowledge ACL: Business goals

> Status: Requirements baseline approved. Phase 2A fully accepted by owner JackChow on 2026-12-06; Phase 2B is a separate subsequent delivery.
> Revised: 2026-12-05; acceptance recorded 2026-12-06 in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Current problem

Knowledge Center owns Document ACL. Current retrieval filters by tenant and KB and may send excerpts to a reranker; the current Tool grant does not authorize document content.

## Entry conditions

Accepted Phase 1; Knowledge owner, AUTH-06 disposition, legacy migration and protected-principal policy approval.

## Goals and success criteria

| Goal | Outcome | Evidence |
|---|---|---|
| G1 — ACL semantics | Enable the Knowledge operator to resolve scoped USER/ROLE READ and SEARCH consistently. | AC-1 |
| G2 — Management and direct content | Enable the Knowledge administrator to maintain bindings with accountability. | AC-2 |
| G3 — Protected search | Enable the retrieval integrator to retrieve useful chunks under document ACL. | AC-3 |
| G4 — Revocation and history | Enable the conversation owner to prevent revoked text from being replayed. | AC-4 |
| G5 — Reviewed Tool exposure | Enable the runtime owner to run the reviewed knowledge query safely. | AC-5 |
| G6 — Enrollment | Migrate only explicitly reviewed libraries without changing the legacy lanes. | AC-6 |

## Scope boundary

Propose a KB request boundary and Document content check; Collection and folder permissions are deferred by [AUTH-06](adr-auth-06-collection-boundary.md). Existing unprotected libraries need explicit enrollment; unknown principals cannot access a protected library.

Excluded: Collection, organizational subjects, unreviewed runtime Tools and write delegation.

Freeze depends on [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).

## Approved business direction

The requester approved [AUTH-06](adr-auth-06-collection-boundary.md) and the first pilot policy. Individual pilot library IDs/ACLs, Knowledge owner assignment, supported retrieval backend and operational bounds are recorded separately before their relevant rollout gates.
