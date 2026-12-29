# Phase 8 · Test plan

> Created 2026-12-29 · Based on AC-1–4.

Use disposable PostgreSQL, synthetic identities and the runtime queue.

| Case | Evidence | Trace |
|---|---|---|
| P8-UT-01 Contract | Defaults, supported values and unsafe parallel rejection | AC-1 |
| P8-IT-01 Concurrency | Two scans, FIFO, skip, independent conversations | AC-1,2 |
| P8-IT-02 Merge | Pending replacement, replay, surviving run | AC-3 |
| P8-IT-03 Waiting | Busy destination, wake deadline, cancellation | AC-4 |
| P8-CM-01 Compatibility | Migration guards, sessions and scheduler regression | AC-1,4 |

Block on data loss, unintended admission or cross-owner disclosure.
