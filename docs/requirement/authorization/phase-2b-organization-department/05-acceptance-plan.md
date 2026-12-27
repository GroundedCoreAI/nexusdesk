# Phase 2b — Organization and department: Acceptance plan

> Status: Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Production activation remains a separate approval.
> Revised: 2026-12-06 (Asia/Shanghai). Refreshed after development review.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md) and [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner may also execute verification. Reuse automated evidence, using a separate synthetic tenant and fixture data. Record candidate SHA, date, owner, execution evidence and disposition in 07 after execution. Stage acceptance does not authorize production activation.

## Functional acceptance

| Gate | Pass criterion | Evidence |
|---|---|---|
| A1 / AC-1 | Verify tenant-local identifiers and independent reporting/membership lists, plus scoped access captures. | P2B-IT-01 |
| A2 / AC-2 | Inspect new decision and cursor/tombstone state after restart; neither stale nor concurrent Run reuses obsolete authority. | P2B-IT-02 |
| A3 / AC-3 | Confirm the default rejection at both boundaries, then accept only the separately enabled Knowledge path. | P2B-IT-03 |

## Hard gates and manual checks

- C1 Isolation and denied side effects. Reuse integration cases with crossed scope and verify applicable consumer captures.
- C2 Additive migration and safe rollback where applicable. Review executed state retention and confirm disabled behavior (P2B-CM-01).
- C3 Audit and secret boundaries. Inspect one allowed and one rejected record (P2B-CM-02).

Performance, capacity, real traffic and CI provenance are outside acceptance gates. Pass requires evidenced applicable A/C items and no open P0/P1. Missing evidence remains pending. Higher-risk rollout requires its separate approval.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.
