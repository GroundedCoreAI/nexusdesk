# Phase 4 — Governance: Acceptance plan

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md) and [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner may also execute verification. Reuse automated evidence, using a separate synthetic tenant and fixture data. Record candidate SHA, date, owner, execution evidence and disposition in 07 after execution. Stage acceptance does not authorize production activation.

## Functional acceptance

| Gate | Pass criterion | Evidence |
|---|---|---|
| A1 / AC-1 | Inspect returned rows, explicit export schema and scoped query plan; denied and nonexistent objects are externally indistinguishable. | P4-IT-01 |
| A2 / AC-2 | Confirm exact before/after counts and outcomes and that an old decision cannot be reused. | P4-IT-02 |
| A3 / AC-3 | Verify parity, cross-scope non-enumeration, and alert evidence per trigger. | P4-IT-03 |
| A4 / AC-4 | Require runbook drill, approved record, successful expiry and revoke, immutable evidence and independently recorded review. | P4-IT-04 |

## Hard gates and manual checks

- C1 Isolation and denied side effects. Reuse integration cases with crossed scope and verify applicable consumer captures.
- C2 Additive migration and safe rollback where applicable. Review executed state retention and confirm disabled behavior (P4-CM-01).
- C3 Audit and secret boundaries. Inspect one allowed and one rejected record (P4-CM-02).

Performance, capacity, real traffic and CI provenance are outside acceptance gates. Pass requires evidenced applicable A/C items and no open P0/P1. Missing evidence remains pending. Higher-risk rollout requires its separate approval.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

Verify scoped sub-administrator operations, denied escalation and distinct emergency approval using the delegation fixture in 04 before accepting governance access.
