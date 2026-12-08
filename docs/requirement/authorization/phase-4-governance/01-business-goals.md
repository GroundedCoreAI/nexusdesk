# Phase 4 — Governance: Business goals

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Current problem

Phase 1 includes authenticated management and decision records. Existing audit browsing does not provide a scoped decision explorer, safe bulk impact preview or emergency grant lifecycle.

## Entry conditions

Stable authorization record contracts; approve administrative roles, retention and tenant rollout. Break-glass requires separate approval.

## Goals and success criteria

| Goal | Outcome | Evidence |
|---|---|---|
| G1 — Decision explorer | Enable the audit operator to inspect scoped decision reasons without exposing payloads. | AC-1 |
| G2 — Grant and ACL administration | Enable the grant administrator to preview and run bounded bulk changes safely. | AC-2 |
| G3 — Simulation and alerts | Enable the policy operator to explain and monitor changes without executing Tools. | AC-3 |
| G4 — Emergency workflow | Enable the incident administrator to apply exceptional access with a traceable expiry. | AC-4 |

## Scope boundary

Build ordinary observability and administrative surfaces first. Keep simulation read-only and emergency mode independently gated and disabled by default.

Excluded: Operational Tool writes and sandbox credentials, cross-tenant audit export, automatic emergency elevation.

## Approved business direction

The requester approved administrator or delegated sub-administrator handling of governance. Sub-administrators operate only within explicit delegated scopes and actions. Emergency requests need a different authorized approver and expire automatically. Retention periods, emergency duration and operational approvals remain pending.
