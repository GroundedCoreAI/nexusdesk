# Phase 1 · Product requirements

> Draft · Created 2026-12-29 · Based on [G1–G3](01-business-goals.md).

## User stories

- US-1 · As a team task owner I want a reusable brief for a meeting now, a specific date, or every week (G1).
- US-2 · As the person accepting a deliverable I want an internal handoff draft without copying text (G2).
- US-3 · As the owner I need to see why work ran or stopped and prevent future runs (G3).

## Functional requirements

| ID | Trigger and input | Asynchronous outcome | Exception |
|---|---|---|---|
| FR-1 · US-1 | Save a named team template, instruction, timeout and optional schedule or acceptance event | Show data scope, executor, next three applicable times and a no-cost preview before enabling | Invalid zone, past one-off or ineligible member blocks enablement |
| FR-2 · US-1 | Run now on an enabled manual or timed template with a request UUID | Open occurrence then task link, keep timer unchanged | Repeat same request returns original, conflicting payload rejected |
| FR-3 · US-1 | Once, daily, monthly or selected weekdays at local time | Submit saved instructions to the pinned default executor | Skip overlapping runs and stale slots with reasons |
| FR-4 · US-2 | Owner accepts a manually originated same-team result after enabling the rule | Generate a checklist of commitments, owners and dates with unknowns flagged | Approval alone, replay, revoked access and automated descendants create no new task |
| FR-5 · US-3 | View, edit, pause, resume, archive or inspect history | Show source, planned and actual time, status, reason and task/result link | Concurrent edit prompts reload. Pause cancels pending occurrences only |
| FR-6 · US-3 | Revalidate at dispatch and enforce limits | Explain blocks and expose recovery action | Suspend invalid rules. Never silently substitute a different executor |

### Workspace experience

Future UI can save a plan from team dispatch and show its schedule preview in the selected zone. Event plans have no manual run button.

After a skip show the reason and next opportunity. After admission link to normal task controls for cancellation, retry and delivery review. Retrying execution retains the original lineage. A new run recomputes inputs. Archival is final and preserves history.

### Configuration and nonfunctional requirements

| Setting | Level | Default | Effect |
|---|---|---|---|
| task_automation_enabled | Global | false | Master switch including UI and writes |
| task_automation_events_enabled | Global | false | Additional event gate |
| Trusted scope and executor allowlist | Server | Empty | Deny unattended execution outside approved profiles |
| Rule status | Owner | Draft | Explicit enablement required |

Preserve existing submission and review behavior. Isolate tenant, business, workspace, team and actor. Bound reads and keep inference off request paths. Localize labels and reason codes. Do not store secrets or raw content in trigger logs.

## Acceptance criteria

| ID | Scenario | Expected |
|---|---|---|
| AC-1 | Save, preview and run twice with the same request ID | One task, unchanged schedule and correct preview |
| AC-2 | Advance through due times, restart and daylight changes | Deterministic time decisions and at most one task per slot |
| AC-3 | Approve, accept, replay and accept a derived result | Only the first eligible acceptance creates a handoff |
| AC-4 | Edit, pause, resume and archive while work exists | No stale pending dispatch, retained history, running work remains controllable |
| AC-5 | Revoke access, change team, exceed limits or remove input | No unauthorized work, explicit reason and recovery |
| AC-6 | Disable switches and roll back | No new automatic work, ordinary tasks and review still work |

> Backend revision 2026-12-29. See 03 for the generic instruction contract. Calendar plans do not require prior-day data. Preview returns dates. Only accepted-result plans consume source material. UI and data connectors are separate work.
