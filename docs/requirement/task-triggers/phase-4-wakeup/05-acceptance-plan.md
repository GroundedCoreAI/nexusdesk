# Phase 4 · Acceptance

> Created 2026-12-29 · Based on AC-1–4 and 04.

One acceptance owner reviews isolated backend evidence. No live delivery.

| ID | Step and criterion | Trace |
|---|---|---|
| A1 | Check commit notifications and rollback silence | AC-1 / IT-01 |
| A2 | Verify deadline ordering and bounded delay | AC-2 / IT-02 |
| A3 | Terminate listener, confirm recovery and missed-hint fallback | AC-3 / IT-03 |
| A4 | Check lifecycle cleanup and existing authorization and replay | AC-4 / UT-01, CM-01 |

C1 preserve privacy and identity, C2 preserve durable atomic decisions, C3 preserve topology and disabled behavior. Review payload manually. Require applicable A/C evidence and no open P0/P1. Record owner, executor, date, SHA, evidence, conclusion and pending checks once. Production activation remains separately authorized.
