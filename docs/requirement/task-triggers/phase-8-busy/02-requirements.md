# Phase 8 · Requirements

> Created 2026-12-29 · Based on G1–3.

US-1 An owner selects busy_policy for a plan. US-2 An operator can explain waiting and merged occurrences.

| Requirement | Acceptance |
|---|---|
| FR-1 / US-1 Omission preserves legacy behavior. Parallel requires new_session | AC-1 Reject unsafe combinations and keep quotas and permissions |
| FR-2 / US-1 Queue and skip handle active plans and occupied destinations | AC-2 FIFO survives retries and concurrent workers. Skip decides immediately |
| FR-3 / US-2 Coalesce pending work | AC-3 Retain newest work and explain replaced IDs. Replay changes nothing |
| FR-4 / US-2 Persist policy and wake only runnable heads | AC-4 Avoid retry exhaustion and hot polling. Pause cancels the backlog |
