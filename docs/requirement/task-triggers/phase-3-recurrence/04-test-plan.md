# Phase 3 · Test plan

> Created 2026-12-29 · Based on FR-1–4 and design 03.

Use deterministic time inputs and synthetic data on disposable migrated PostgreSQL. Keep the engine enqueue boundary mocked.

| ID | Case | Expected | Trace |
|---|---|---|---|
| P3-UT-01 | Elapsed intervals, late and exact scans | Stable phase with strict future cursor | FR-1 |
| P3-UT-02 | Local cron, leap day, gap and fold | Correct UTC instants without duplicate folds | FR-2 |
| P3-UT-03 | Bad bounds, impossible dates and combinations | Validation error | FR-3 |
| P3-IT-01 | Preview, create, transition, forced due, concurrent polling, manual run | UTC cursor and one admission per due occurrence | AC-1–4 |
| P3-CM-01 | Existing plans, settings, role selection and isolation | No regression, no new migration | AC-4 |

Block on data loss or cross-owner leakage (P0), incorrect schedule or broken controls (P1). Track P2/P3 issues with owner and due date. Require applicable tests and focused regressions to pass.
