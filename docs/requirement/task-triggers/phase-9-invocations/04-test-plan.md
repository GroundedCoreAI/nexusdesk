# Phase 9 · Test plan

> Created 2026-12-29 · Based on AC-1–4.

| Case | Expected | Trace |
|---|---|---|
| P9-UT-01 State precedence | Distinguish retry, cancel, timeout, missing and failed work | AC-1,3 |
| P9-IT-01 Direct and detail | Owner-only results, preserved history contract | AC-1,2 |
| P9-IT-02 Team | Steps before lead, completion and coordinator failure | AC-3 |
| P9-IT-03 Controls | Live approval and input, stale turn ignored | AC-4 |
| P9-CM-01 Regression | Prior scheduler and admission behavior retained | AC-1 |

Use synthetic data in local PostgreSQL. No live inference. Block on leakage, lost work or incorrect states.
