# Phase 8 · Design

> Created 2026-12-29 · Based on FR-1–4.

Migration 0125 adds nullable busy_policy to plans and occurrences, a monotonic admission order and merge audit link. Keep existing advisory and plan locks. Producers already serialize on the plan. Fold pending occurrences only after a successful insert. Distinct accepted events keep only the latest under explicit coalescing. Protect the one-shot clock from manual replacement.

The dispatcher and wakeup calculation use the same pending head filter. Wait 15 seconds between busy checks without consuming capacity retries. Preserve the 30-minute late-slot guard at materialization for waiting policies. Fresh-session parallel admissions still use normal runtime capacity and daily limits. Drain older workers before rollout. Guard downgrade if any explicit policies exist.

## Boundaries

The [API guide](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md#busy-policies) documents the full matrix. A plan lock serializes producers. Use the PostgreSQL identity on task_plan_runs for FIFO order because transaction start timestamps can precede acquisition of the plan lock. The task_plan_heads view is shared by metrics, the scan, the admission claim and deadline calculation. Backlogged followers cannot trigger a hot loop.

A one-off schedule can be combined with a later manual request. After the stored clock has fired and its cursor is empty, finish the plan only after the waiting backlog drains. Coalescing replaces pending intent without combining prompt text or cancelling admitted work. The merge link identifies the immediate successor. Pause, archive and edit continue to cancel pending occurrences.

Queued work may wait indefinitely for a predecessor. Capacity exhaustion still has a bounded retry schedule. Check stale wait counts and unconfirmed cancellations during operation. Explicit parallel admissions still use the shared PostgreSQL admission lock. Runtime work can overlap after those transactions commit.
