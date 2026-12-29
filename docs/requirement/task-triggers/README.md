# Scheduled and proactive employee and team tasks

> Backend and Workspace center tested locally, authoring UI pending · Created 2026-12-29 · Based on integration 790050c and the task trigger request.

## Background

Workspace already submits individual requests through `frontend-workspace/src/features/dispatch/api.tsx`. The task inbox shows results and the owner can accept delivery. A recurring brief still needs a person to remember the time, collect fresh inputs and submit again. Acceptance also provides a useful business signal for a follow-up.

## Principles

- A rule describes intent. Each occurrence explains a decision. An admission creates a direct employee run or a team task.
- Keep the existing task inbox, actor boundaries and review flow. Use PostgreSQL for durable triggers.
- Ship one complete internal workflow before adding outside sources or destinations.

## Roadmap

| Phase | Scope | Value | Difficulty | Estimate | Directory |
|---|---|---|---|---|---|
| 1 | Run now, one-off and recurring schedules, accepted-result event | Repeatable briefs and handoffs | High | 3–4 weeks assuming one backend and one frontend engineer, existing trusted execution | [Team tasks](phase-1-team-tasks/) |
| 2 | Embedded and standalone scheduler | Independent production scheduling | Medium | T1–T8 | [Scheduler](phase-2-scheduler/) |
| 3 | Interval and five-field cron | Fixed elapsed periods and local calendars | Medium | T9 | [Recurrence](phase-3-recurrence/) |
| 4 | Transactional wakeups and deadlines | Prompt scheduling with durable recovery | Medium | T9.1 P0 | [Wakeups](phase-4-wakeup/) |
| 5 | Unified automation dispatcher | Consistent admission and delivery | Medium | T9.2 P0 | [Dispatcher](phase-5-dispatcher/) |
| 6 | Employee and team delivery | Direct and collaborative work | High | T9.3 | [Targets](phase-6-targets/) |
| 7 | Session policies | Workspace context continuity | High | T9.4 | [Sessions](phase-7-sessions/) |
| 8 | Busy policies | Backlog and concurrency control | High | T9.5 | [Busy policies](phase-8-busy/) |
| 9 | Invocation tracking | Execution progress and outcomes | High | T9.6 | [Invocations](phase-9-invocations/) |
| 10 | Guardrails and approvals | Bounded unattended work | High | T9.7 | [Guardrails](phase-10-guardrails/) |
| 11 | Workspace automation center | Find and operate personal plans | Medium | T10.1 | [Workspace center](phase-11-workspace-center/) |
| 12 | Authoring, delivery, history, approvals and monitoring | Operate plans safely | High | T10.2–T10.6 | [Automation workflows](phase-12-automation-workflows/) |

Read [goals](phase-1-team-tasks/01-business-goals.md), [requirements](phase-1-team-tasks/02-requirements.md), [design](phase-1-team-tasks/03-technical-design.md), [tests](phase-1-team-tasks/04-test-plan.md) and [acceptance](phase-1-team-tasks/05-acceptance-plan.md) in order. See the [test report](phase-1-team-tasks/06-test-report.md) and [backend self-check](phase-1-team-tasks/07-acceptance-report.md).

## Boundaries and review

Exclude arbitrary webhooks, autonomous external actions, chat reminders, cross-owner reporting and workflow graphs. Review whether personal scope covers the pilot, whether approved executors can be restricted to draft generation, and whether the missed-run window fits shift work. Future candidates include overdue reviews and knowledge expiry once each source has an authorized reader, freshness policy and cancellation condition.

Phase 2 evidence includes the [test report](phase-2-scheduler/06-test-report.md) and [backend self-check](phase-2-scheduler/07-acceptance-report.md).

Phase 3 includes the [recurrence design](phase-3-recurrence/03-technical-design.md), [test report](phase-3-recurrence/06-test-report.md) and [backend self-check](phase-3-recurrence/07-acceptance-report.md).

Phase 4 includes the [wakeup design](phase-4-wakeup/03-technical-design.md), [tests](phase-4-wakeup/06-test-report.md) and [self-check](phase-4-wakeup/07-acceptance-report.md).

Phase 5 includes the [dispatcher design](phase-5-dispatcher/03-technical-design.md), [test report](phase-5-dispatcher/06-test-report.md) and [backend self-check](phase-5-dispatcher/07-acceptance-report.md).

Phase 6 includes the [employee and team design](phase-6-targets/03-technical-design.md), [test report](phase-6-targets/06-test-report.md) and [backend self-check](phase-6-targets/07-acceptance-report.md).

Phase 7 includes the [session design](phase-7-sessions/03-technical-design.md), [test report](phase-7-sessions/06-test-report.md) and [backend self-check](phase-7-sessions/07-acceptance-report.md).

Phase 8 includes the [busy policy design](phase-8-busy/03-technical-design.md), [test report](phase-8-busy/06-test-report.md) and [backend self-check](phase-8-busy/07-acceptance-report.md).

Phase 9 includes the [invocation design](phase-9-invocations/03-technical-design.md), [test report](phase-9-invocations/06-test-report.md) and [backend self-check](phase-9-invocations/07-acceptance-report.md).

Phase 10 includes the [guardrails design](phase-10-guardrails/03-technical-design.md), [test report](phase-10-guardrails/06-test-report.md) and [backend self-check](phase-10-guardrails/07-acceptance-report.md).

Phase 11 includes the [Workspace center design](phase-11-workspace-center/03-technical-design.md), [test report](phase-11-workspace-center/06-test-report.md) and [acceptance report](phase-11-workspace-center/07-acceptance-report.md).

Phase 12 includes the [authoring and monitoring design](phase-12-automation-workflows/03-technical-design.md), [test report](phase-12-automation-workflows/06-test-report.md) and [acceptance report](phase-12-automation-workflows/07-acceptance-report.md).
