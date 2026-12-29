# Phase 3 · Recurrence goals

> Approved T9 scope · Created 2026-12-29 · Based on phase 2 and the interval and cron request.

## Problem and goals

The existing calendar supports one time per day. An operator needs checks every few hours and a shift owner needs several local times on specified weekdays.

| Goal | Baseline | Target |
|---|---|---|
| G1 Stable intervals | No elapsed-time rule | Poll delays never accumulate into the next slot |
| G2 Flexible calendar | Separate plans for multiple times | One validated expression and consistent preview |
| G3 Safe rollout | Durable UTC cursor | Preserve one decision per stored slot in both topologies |

## Scope and risks

Reuse the existing quota, recovery and runtime. High frequency can exhaust the 20 admissions per owner/workspace per UTC day. Exclude new UI, second-level timers, holiday calendars, event types and quota changes.
