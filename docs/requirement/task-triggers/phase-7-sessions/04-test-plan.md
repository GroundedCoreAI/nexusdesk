# Phase 7 · Tests

> Created 2026-12-29 · Based on AC-1–4.

| Case | Evidence required | Trace |
|---|---|---|
| P7-UT-01 Input | Invalid policy, ID or team combinations rejected | AC-1 |
| P7-IT-01 Existing | Reuse verified in PostgreSQL, wrong owner or employee denied | AC-2 |
| P7-IT-02 Dedicated | Rollback, concurrent scans, edit, reuse and isolation | AC-3 |
| P7-IT-03 Decisions | Busy retry, closed destination and historical policy | AC-4 |
| P7-CM-01 Compatibility | Migrations, old plans and worker regression | AC-1 |

Use synthetic identities and local PostgreSQL. No live inference. Block on data loss, context leakage or misdelivery.
