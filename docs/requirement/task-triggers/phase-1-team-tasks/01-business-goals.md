# Phase 1 · Business goals

> Proposed MVP · Created 2026-12-29 · Based on the [roadmap](../README.md) and integration 790050c. Estimate 3–4 weeks with trusted team execution.

## Problems

1. The workspace composer submits a single task. A shift lead repeating the same request can accidentally reuse yesterday’s data or miss a shift.
2. The accept transition in `backend/src/agent_platform/business_capabilities/agent_config/teams.py` records a decision. The owner still has to prepare the next handoff manually.

## Goals

| ID | Outcome |
|---|---|
| G1 | The owner can run a saved brief on demand or by the local clock with fresh scoped facts. |
| G2 | An accepted source result can produce one internal handoff draft with traceable provenance. |
| G3 | Owners can explain missing or duplicate work, stop future work and retain completed results. |

## Indicators

| Metric | Baseline | Pilot target |
|---|---|---|
| Manual submissions for a configured recurring brief | One per requested run through the composer | Zero per eligible slot after setup |
| Accepted automated deliveries / completed automated deliveries by source | Unmeasured | Establish a pilot baseline and inspect returned drafts before expansion |
| Duplicate team tasks for one occurrence | Unmeasured | Zero, verified by replay tests |

## Scope, risks and constraints

Include personal, same-team, single-executor internal drafts. Exclude automatic approval, outbound contact, financial actions, attachments, multi-step assignments and organization-wide data. Stale permissions can expose content, so recheck before dispatch. Repeated calls can consume quota, so cap automated work and surface skips. Existing tasks require no rule or data rewrite.
