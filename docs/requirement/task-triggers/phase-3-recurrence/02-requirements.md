# Phase 3 · Requirements

> Draft for implementation · Created 2026-12-29 · Based on G1–3.

| User story | Functional requirement | Acceptance criterion |
|---|---|---|
| US-1 Operator (G1) | FR-1 interval_minutes is an integer 1–525600. First run after a full interval from enable or resume | AC-1 Delayed scans maintain the stored phase across DST and skip intermediate slots |
| US-2 Shift owner (G2) | FR-2 Five cron fields in IANA time, numeric lists, ranges, steps, month and weekday names | AC-2 Preview up to three future UTC instants, skip gaps and choose the earlier fold |
| US-3 Editor (G2) | FR-3 Reject invalid, impossible and conflicting inputs before persistence | AC-3 Return 422 without a plan or occurrence |
| US-4 Owner (G3) | FR-4 Use existing edit, pause, run-now, concurrency and expiry behavior | AC-4 New kinds persist, dispatch once, and retain their cursor on manual execution |

Bound expression length and search. Do not change scope checks, per-day limits or deployment switches. Cron uses Sunday 0 or 7. A restricted month day and restricted weekday match by union.
