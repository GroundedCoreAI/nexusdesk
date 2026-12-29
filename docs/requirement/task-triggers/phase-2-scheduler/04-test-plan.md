# Scheduler verification

> Phase 2 · Created 2026-12-29 · Based on AC-1–4.

Use a disposable PostgreSQL database, synthetic tasks, fake engine enqueue and local process checks. No live model calls.

| ID | Case | Expected | Trace |
|---|---|---|---|
| P2-UT-01 | Mode matrix and stop | Correct loop selection and interruptible idle | FR-1, AC-1 |
| P2-UT-02 | Config limits and fingerprint | Invalid values rejected, stable runtime | FR-3, AC-3 |
| P2-IT-01 | External process and standby | Health, independent progress and termination | AC-2 |
| P2-IT-02 | Concurrent consumers, failure, retry | No duplicate admission, rollback recovery | AC-4 |
| P2-IT-03 | Heartbeat and scan | Detect stale scan despite fresh heartbeat | AC-3 |
| P2-CM-01 | Deployment and architecture | Compose render, shell syntax, shared image, isolation | AC-1–4 |

Regress team dispatch, plans and settings. P0 data loss or isolation and P1 lifecycle or correctness failures block acceptance. Record lesser issues with owner and deadline. Verify disabled behavior.
