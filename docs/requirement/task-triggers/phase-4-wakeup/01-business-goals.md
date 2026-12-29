# Phase 4 · Scheduler wakeups

> Created 2026-12-29 · T9.1 P0 · Based on phase 3 and approved next development step.

## Problem and goals

A fixed delay postpones new work even when the next deadline is known. G1 makes committed work visible to waiting schedulers. G2 reduces empty polls while keeping database recovery. G3 protects existing admission, activation and deployment rules.

| Indicator | Baseline | Target |
|---|---|---|
| Idle behavior | Fixed five-second delay | Wait until a notification, deadline or bounded recovery scan |
| Recovery | Polling | Reattach and rescan without losing committed work |

## Scope and risks

Cover existing plan writes, manual dispatch and accepted results. No new event sources, dispatcher, session policy, cron dependency, UI or external execution. A disconnected listener may miss hints. PostgreSQL retains all decisions.
