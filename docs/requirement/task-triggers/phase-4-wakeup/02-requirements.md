# Phase 4 · Requirements

> Created 2026-12-29 · Based on G1–3.

| Story | Requirement | Acceptance |
|---|---|---|
| US-1 Owner (G1) | FR-1 Notify on create, edit, state change and newly queued manual or accepted work in the writer transaction | AC-1 Only committed work emits a content-free hint |
| US-2 Operator (G2) | FR-2 Use earlier of plan due, pending retry and configurable fallback | AC-2 Wake early for deadlines, avoid tight loops under contention |
| US-3 Operator (G2) | FR-3 Subscribe before scanning and retain hints during work | AC-3 Rescan after disconnect and recover without notification |
| US-4 Owner (G3) | FR-4 Reuse the shared listener and transactional admission in both topologies | AC-4 No duplicate task, leaked subscription or change to disabled behavior |

Existing authorization and tenant scope apply on every claim. No secrets or business data in PostgreSQL payloads.
