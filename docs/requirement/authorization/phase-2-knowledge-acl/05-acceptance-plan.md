# Phase 2 — Knowledge ACL: Acceptance plan

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md) and [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner may also execute verification. Reuse automated evidence, using a separate synthetic tenant and fixture data. Record candidate SHA, date, owner, execution evidence and disposition in 07 after execution. Stage acceptance does not authorize production activation.

## Functional acceptance

| Gate | Pass criterion | Evidence |
|---|---|---|
| A1 / AC-1 | Inspect decision and response captures: empty policy and applicable parent DENY disclose zero content; run the cross-link rule only after owner approval. | P2-IT-01 |
| A2 / AC-2 | Compare grant inventory and audited mutations, and inspect raw responses for absence of source, preview and metadata on denial. | P2-IT-02 |
| A3 / AC-3 | Inspect actual backend request and reranker capture; unsupported backends stay closed and authoritative results agree across enabled adapters. | P2-IT-03 |
| A4 / AC-4 | Verify no revoked text in next request, stale lane is withheld, and projection recovery has timestamped evidence. | P2-IT-04 |
| A5 / AC-5 | Inspect model trace, exact mapping report and rollback row counts before accepting Tool exposure. | P2-IT-05 |
| A6 / AC-6 | Verify disposition artifact against DB inventory; legacy behavior remains as recorded and only enrolled, approved principals reach protected checks. | P2-IT-06 |

## Hard gates and manual checks

- C1 Isolation and denied side effects. Reuse integration cases with crossed scope and verify applicable consumer captures.
- C2 Additive migration and safe rollback where applicable. Review executed state retention and confirm disabled behavior (P2-CM-01).
- C3 Audit and secret boundaries. Inspect one allowed and one rejected record (P2-CM-02).

Performance, capacity, real traffic and CI provenance are outside acceptance gates. Pass requires evidenced applicable A/C items and no open P0/P1. Missing evidence remains pending. Higher-risk rollout requires its separate approval.

Freeze depends on [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.
