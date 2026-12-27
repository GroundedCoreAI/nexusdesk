# Phase 2b — Organization and department: Business goals

> Status: Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Production activation remains a separate approval.
> Revised: 2026-12-06 (Asia/Shanghai). Refreshed after development review.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Current problem

Enterprise identity and local access control resolve users and roles. Existing records do not establish an authoritative organizational membership or reporting hierarchy.

## Entry conditions

Separate identity project approval; designated authoritative integration source and identity owner. Knowledge ACL extension depends on Phase 2.

## Goals and success criteria

| Goal | Outcome | Evidence |
|---|---|---|
| G1 — Authority model | Enable the identity owner to map organization and department to stable tenant-scoped identities. | AC-1 |
| G2 — Synchronization | Enable the directory administrator to synchronize authoritative memberships reliably. | AC-2 |
| G3 — ACL integration | Enable the Knowledge owner to enforce verified memberships on content paths. | AC-3 |

## Scope boundary

Separate organizational membership from IAM admin and reporting authority. Define organizational parent/child hierarchy and stale source behavior. Organization and department are L2 subjects only; L3 remains user/business/workspace. Record these rules before adding subject types.

Excluded: Directory vendor selection, implicit reporting-line grants and general ABAC.

## Approved business direction

The requester approved prompt removal of obsolete membership-derived access on the next protected decision after the authoritative change is applied. Reporting relationships grant no automatic authority. Source choice, source delay/freshness policy and activation evidence remain pending.
