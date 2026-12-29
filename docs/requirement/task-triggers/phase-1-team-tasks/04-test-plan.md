# Phase 1 · Test plan

> Planned · Created 2026-12-29 · Based on FR-1–6, AC-1–6 and the technical design.

## Scope and environment

Use fake instants, synthetic owners and a dedicated PostgreSQL test database. Mock the engine submission boundary. Cover existing task behavior with switches off. UI and real engine execution follow separately.

## Unit, integration and common checks

| ID | Case | Expected | Trace |
|---|---|---|---|
| P1-UT-01 | Calendar and malformed plans | Local dates handle gaps, folds, month ends and invalid combinations | FR-1,3 |
| P1-IT-01 | Create, preview, replay manual run | One occurrence and unchanged cursor | AC-1 |
| P1-IT-02 | Race two clock workers and retry admission | One slot and atomic task link | AC-2 |
| P1-IT-03 | Eligible acceptance, duplicate and derived result | Only one eligible source | AC-3 |
| P1-IT-04 | Pause, stale edit, archive | Pending cancelled and history retained | AC-4 |
| P1-IT-05 | Revoke rights, scope mismatch, executor drift | No dispatch | AC-5 |
| P1-CM-01 | Upgrade, downgrade, upgrade | Single reversible head | AC-6 |
| P1-CM-02 | Switches, redaction, baseline | Fail closed and unchanged team contracts | AC-5,6 |

## Regression and exit

Run team dispatch tests, lint, format and architecture checks. Block on P0 (isolation or data loss), P1 (incorrect execution or switches) or failed cases. Track P2 quality and P3 wording issues with owner and deadline.
