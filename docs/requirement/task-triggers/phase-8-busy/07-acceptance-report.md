# Phase 8 · Acceptance report

> Backend self-check passed · 2026-12-29 · Owner and executor Codex · integration 790050c plus working tree · Based on 05 and 06.

A1 and C3 passed for schema, legacy defaults, scheduler topology and migration. A2 passed for FIFO, skipping and isolated parallel admissions. A3 and C2 passed for merge links, replay and one-shot completion. A4 passed for wake deadlines and cancellation. C1 passed through authorization and scope regressions. See [test evidence](06-test-report.md).

No open P0/P1 identified in scope. Evidence covers admission, without live inference or production load. Queue and coalesce have no automatic timeout for an unresolved busy predecessor. Monitor waiting counts and pause a plan to cancel pending work. Upgrade schedulers and API together before enabling explicit policies.
