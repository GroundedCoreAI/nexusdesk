# Phase 3 — Additional resource types: Acceptance plan

> Status: **Acceptance plan executed and fully passed by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). All A1–A4 functional gates and applicable C1–C3 hard gates passed in the synthetic scope. Production activation is outside this verdict.
> Revised: 2026-12-07. Recorded the owner's full stage acceptance decision.
> Revised: 2026-12-06. Profile decision and evidence mapping.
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

## Assistant/Profile first slice (2026-12-06)

Evaluate A4 against the Profile HTTP discovery and explicit Run submission paths in [03](03-technical-design.md#assistantprofile-first-implementation-2026-12-06). For C1, use the second tenant fixture, a viewer, an archived Agent and a stale publication. Verify denial has zero protected provider or Tool handler calls. For C2, verify the baseline migration and retain the Run and decision rows across Profile shutdown. For C3, inspect redacted allow and deny records, a publication audit, and mandatory ledger failure. Record the verdict as a functional self-acceptance for A4 and its applicable C gates before continuing to any other slice.
