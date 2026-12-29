# Phase 5 · Test plan

> Created 2026-12-29 · Based on AC-1–4.

Use disposable PostgreSQL with synthetic owners and simulated runtime enqueue.

| Case | Expected | Trace |
|---|---|---|
| P5-IT-01 Three sources | Requests and receipts correlate to distinct conversations | AC-1 |
| P5-IT-02 Revocation, overlap and quota | No unauthorized admission | AC-2 |
| P5-IT-03 Corrupt receipt and capacity failure | Inserts roll back, same ID succeeds on retry | AC-3 |
| P5-CM-01 Worker modes, concurrent polls, disabled and wakeups | No duplicate deliveries or activation changes | AC-4 |

Run lint and architecture checks. Block on P0 data loss or leakage and P1 incorrect delivery.
