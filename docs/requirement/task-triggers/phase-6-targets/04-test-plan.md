# Phase 6 · Test plan

> Created 2026-12-29 · Based on AC-1–4.

Use PostgreSQL and simulated model submission.

| Case | Expected | Trace |
|---|---|---|
| P6-UT-01 Invalid combinations | Schema rejects ambiguous or unsupported requests | AC-1 |
| P6-IT-01 Employee | Scoped history, replay and overlap | AC-1,2 |
| P6-IT-02 Team | Explicit steps and lead, legacy single unchanged | AC-3 |
| P6-IT-03 Revocation | No unauthorized submission | AC-4 |
| P6-CM-01 Migration and regression | Round trip compatible data, scheduler modes pass | AC-3 |

Block on data loss, leakage or incorrect delivery.
