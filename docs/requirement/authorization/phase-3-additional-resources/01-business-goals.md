# Phase 3 — Additional resource types: Business goals

> Status: **Phase 3 fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). All four slices (A1–A4) and applicable hard gates (C1–C3) passed in the synthetic scope. Production activation remains a separate approval.
> Revised: 2026-12-07. Recorded the owner's full stage acceptance; implementation and verification evidence is in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Current problem

Skill Library publication and application release snapshots exist, but neither proves a specific global execution path. Existing reporting and UI metadata do not establish a controlled Metric or Tab authorization contract.

## Entry conditions

Phase 1 authorization contract; each slice independently requires a reviewed immutable identity, server entry point and controlled runtime.

## Goals and success criteria

| Goal | Outcome | Evidence |
|---|---|---|
| G1 — Skill | Enable the Skill maintainer to authorize only a reviewed published Skill query adapter. | AC-1 |
| G2 — Metric | Enable the data owner to expose bounded aggregate queries. | AC-2 |
| G3 — Application and Tab | Enable the application owner to enforce the same authorization in discovery and API. | AC-3 |
| G4 — Assistant and Profile | Enable the runtime owner to authorize use of published Agent Config. | AC-4 |

## Scope boundary

Approve and ship each slice separately after inventory. Keep authorization attached to existing resource ownership, with a query-only reviewed allowlist version per slice.

Excluded: Generic execution, raw SQL, approval/write grants and a parallel Assistant configuration store.

## Approved business direction

The requester approved retaining per-resource, audience-specific activation and aggregate-only handling where metrics could expose individuals or small groups. No slice priority, audience roster or production disclosure threshold was supplied.
