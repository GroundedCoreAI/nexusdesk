# Phase 3 — Additional resource types: Acceptance plan

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md), [requirements](02-requirements.md) and [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner may also execute verification. Reuse automated evidence, using a separate synthetic tenant and fixture data. Record candidate SHA, date, owner, execution evidence and disposition in 07 after execution. Stage acceptance does not authorize production activation.

## Functional acceptance

| Gate | Pass criterion | Evidence |
|---|---|---|
| A1 / AC-1 | Compare reviewed entry inventory with provider and ledger captures; accept only the selected read adapter. | P3-IT-01 |
| A2 / AC-2 | Verify the approved disclosure artifact and captures; expect no individual or suppressed-group disclosure. | P3-IT-02 |
| A3 / AC-3 | Verify server responses and navigation agree; hide-only controls cannot pass. | P3-IT-03 |
| A4 / AC-4 | Confirm publish IDs remain authoritative and no separate Profile grants appear. | P3-IT-04 |

## Hard gates and manual checks

- C1 Isolation and denied side effects. Reuse integration cases with crossed scope and verify applicable consumer captures.
- C2 Additive migration and safe rollback where applicable. Review executed state retention and confirm disabled behavior (P3-CM-01).
- C3 Audit and secret boundaries. Inspect one allowed and one rejected record (P3-CM-02).

Performance, capacity, real traffic and CI provenance are outside acceptance gates. Pass requires evidenced applicable A/C items and no open P0/P1. Missing evidence remains pending. Higher-risk rollout requires its separate approval.

A1–A4 are distinct slice verdicts. Record each per [slice readiness](slice-readiness.md).

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.
