# Personal work plans

The Workspace and Console can use the same endpoints under `/api/v1/task-plans`. Only authenticated local or SSO owners can see their plans in the selected tenant, business and workspace. Reading requires `team.task.read`. Writes also require `team.task.submit`. There is no admin impersonation.

## Setup

Apply Alembic through `0126_automation_guardrails`. Demo and Quickstart run the scheduler inside the API. Production uses the dedicated scheduler-worker process. No extra queue service is needed. Use consistent deployment settings across replicas.

| Setting | Default | Meaning |
|---|---|---|
| AGENT_EMBEDDED_WORKER | true locally, false in production Compose | API owns polling only when true |
| AGENT_SCHEDULER_POLL_SECONDS | 30 | Maximum idle wait in seconds, 1–60. A schedule, retry or notification can wake the worker earlier |
| AGENT_SCHEDULER_BATCH_SIZE | 50 | Per-scan cap on due plans and separately on admissions, 1–500 |
| AGENT_TASK_AUTOMATION_ENABLED | false | Allow personal plans and polling |
| AGENT_TASK_AUTOMATION_EVENTS_ENABLED | false | Additionally allow accepted-result triggers |
| AGENT_TASK_AUTOMATION_EXECUTORS | {} | JSON map from approved agent UUID strings to integer published versions |

Only approve trusted restricted agents. The allowlist pins identity and version. Existing engine, worker, tool and approval policies still apply. This module does not sandbox tools. Review tool access before approving any unattended use. Revoke the version on all replicas to prevent further admissions. Disabling polling leaves pending work in storage. On restart, on-time work already queued with queue or coalesce can still run after 30 minutes. Pause plans before maintenance if no catch-up is desired.

## Example

POST a draft to the collection with an existing eligible team ID.

```json
{
  "name": "Morning brief",
  "team_id": "00000000-0000-4000-8000-000000000001",
  "instruction": "Prepare an internal brief from authorized resources.",
  "timeout_minutes": 30,
  "schedule": {"kind":"weekly","timezone":"Asia/Shanghai","at":"09:00","weekdays":[1,2,3,4,5]}
}
```

| Method and relative path | Body or query | Result |
|---|---|---|
| POST /preview | Schedule object only | Up to three UTC dates, no run |
| POST / | Plan as above, use collection URL without trailing slash | Draft with id and revision |
| GET / or /{id} | List accepts literal case-insensitive name search `q` (up to 120 characters) and exact `state` before offset and size (1–100) | Own plans or detail |
| PUT /{id} | revision and full plan under plan | Pin current published versions and return to draft. Target ID and type are immutable |
| POST /{id}/state | revision and action (enable, pause, archive) | Updated plan and new revision |
| POST /{id}/runs | revision and request_id UUID | 202 with occurrence. Reuse request_id on uncertain response |
| GET /metrics | None | Own enabled and overdue plan counts, oldest due and ready times, pending and retrying counts and UTC-day triggers, failures and skips. Failures include blocked admission, not later inference failures |
| GET /{id}/runs | offset and size | Admission, current invocation state, team progress and runtime references |
| GET /{id}/runs/{occurrence_id} | Occurrence ID from history | Same fields plus step metadata and authorized final output |

## Invocation tracking

Use the occurrence `id` returned by run now or history as `occurrence_id`. The ID stays stable during admission retries. Both reads are owner-scoped within the current tenant, business and workspace. An inaccessible plan or a mismatched occurrence returns 404.

- `status` retains the durable admission decision. `admitted` means the dispatcher handed off work.
- `invocation_status` describes the current state of that occurrence across the queue and runtime.
- `execution_status` is the raw state of the direct employee or lead run. It can be null while contributors work.
- `delivery` is the separate team review state. Completed work may still await review.

| invocation_status | Interpretation |
|---|---|
| pending, waiting, retrying | A new request, a blocked FIFO follower or occupied destination, or a scheduled admission retry |
| skipped, blocked | Admission ended without creating work. See reason and coalesced_into_id |
| queued, running | Runtime work is queued, running or between team steps |
| waiting_approval, waiting_input | A live command or file approval, or a live input request. Approval takes precedence |
| cancelling, cancelled | Cancellation is in progress or confirmed. Plan changes may also cancel pending occurrences |
| completed, failed, timed_out | A result, failure or timeout. Unconfirmed cancellation is reported as failed |
| unavailable | No authorized runtime evidence remains for the admitted result |

`started_at` uses the earliest visible step start. `finished_at` uses the final run's end if present. `error_code` describes the outcome. Collaborative `steps_total` includes the lead synthesis step. Single executions have zero collaboration steps. Detail `steps` follow assignment order with the lead last. Each step contains a scoped run ID, status and error code. Use the existing authorized runtime interaction API to inspect or respond to a live request.

Only detail can return `output`. Team results follow team task read access. Direct employee results require `runtime.read` as well as plan read access. Incomplete, missing or restricted results return null. Lists omit output and step bodies. No contributor output, control payloads or internal configuration are returned. These reads project current state from existing records. They do not retain a full transition log or produce a separate result archive.

## Target selection

Supply exactly one of `agent_id` and `team_id`. A direct employee needs no team membership. The owner also needs `conversation.write` and `runtime.run`. Use a work-enabled, published ReAct or eligible Codex employee. Employee sessions use the ordinary Workspace runtime timeout. Omit `timeout_minutes`. Use a manual or time-based schedule. Acceptance events require a team.

```json
{
  "agent_id": "00000000-0000-4000-8000-000000000002",
  "name": "Daily summary",
  "instruction": "Summarize open items I can access.",
  "schedule": {"kind":"cron","cron":"0 9 * * MON-FRI","timezone":"Asia/Shanghai"}
}
```

Team plans default to `mode=single` with the team's default employee and a 60-minute task deadline. For `serial` or `parallel`, assign 1–10 distinct members. The default employee synthesizes the result. Pin every participant in the deployment allowlist, including the lead. The server adds a version per assignment. Only send agent ID and instruction when editing. Versions are checked on admission and before starting additional steps. Revocation stops further automated steps. Running steps retain normal runtime controls.

```json
{
  "team_id": "00000000-0000-4000-8000-000000000001",
  "name": "Weekly review",
  "instruction": "Prepare the weekly review.",
  "mode": "parallel",
  "assignments": [
    {"agent_id":"00000000-0000-4000-8000-000000000003","instruction":"Summarize incidents."},
    {"agent_id":"00000000-0000-4000-8000-000000000004","instruction":"Review outstanding requests."}
  ],
  "schedule": {"kind":"weekly","weekdays":[5],"at":"16:00","timezone":"Asia/Shanghai"}
}
```

## Session delivery

| session_policy | Request conversation_id | Result |
|---|---|---|
| new_session (default) | Omit | Start fresh for every delivery. Required for teams |
| existing_session | Workspace conversation UUID | Continue one authorized employee conversation |
| dedicated_session | Omit | Create a private conversation on first successful admission and reuse it for this plan |

For example, use the following body with POST /api/v1/task-plans to follow an incident in an existing employee chat.

```json
{
  "name": "Incident follow-up",
  "agent_id": "00000000-0000-4000-8000-000000000002",
  "session_policy": "existing_session",
  "conversation_id": "00000000-0000-4000-8000-000000000005",
  "instruction": "Review the previous update and summarize what changed.",
  "schedule": {"kind":"interval","interval_minutes":60}
}
```

For a dedicated journal, set `session_policy` to `dedicated_session` and remove `conversation_id`. Read the assigned ID from plan detail after admission. A plan edit retaining dedicated_session keeps the binding. Pause and resume also retain it. Switching away detaches the binding without deleting the conversation. A dedicated conversation remains unavailable to other plans while bound, including when archived. The owner retains normal Workspace access. To change a plan with PUT, send the full intended policy. Omitting it selects new_session.

Reuse requires `conversation.read` in addition to the employee permissions. Only a bot-mode Workspace employee conversation in the same tenant, business and workspace with the same owner, employee and compatible pinned version can receive a turn. Application, personal assistant, unowned and closed conversations are excluded. The API returns 404 for an inaccessible destination. A lost binding during dispatch blocks the occurrence and pauses the plan. No substitute conversation is created.

By default, same-plan overlap retains the existing skip rule. Another queued or running turn, or unconfirmed cancellation in the destination, causes `session_busy` retries after 30, 120 and 300 seconds. Continued contention fails that occurrence. No new queue service is involved. Occurrence history preserves the policy used at trigger time. A successful employee occurrence has its own run ID even when several share a conversation. Context retention follows the normal runtime history and model limits.

## Busy policies

Set `busy_policy` on a plan. This controls overlap between occurrences. The team `mode` controls contributor execution within a single occurrence. Omission or null on create or full replacement keeps legacy behavior. History records the selected policy even after edits.

| busy_policy | Same plan already active | Bound session occupied |
|---|---|---|
| omitted or null | Skip with overlap | Retry after 30, 120 and 300 seconds, then fail |
| queue | Wait in insertion order per plan | Wait until available |
| skip | Skip with overlap | Skip with session_busy |
| coalesce | Wait with the newest pending request only | Wait with the newest pending request only |
| parallel | Allow independent execution | Rejected at validation, requires new_session |

For a journal that must retain every update, POST this plan and enable its returned revision.

```json
{
  "name": "Hourly incident journal",
  "agent_id": "00000000-0000-4000-8000-000000000002",
  "instruction": "Append a short update on unresolved incidents.",
  "schedule": {"kind":"interval","interval_minutes":60},
  "session_policy": "dedicated_session",
  "busy_policy": "queue"
}
```

Queue and coalesce wait for a predecessor using a 15-second recheck. A waiting occurrence stays pending with `waiting_overlap` or `waiting_session`. Only a FIFO head can compete for admission. Later entries are durable and wake when they reach the head. Waiting consumes no capacity attempt. A clock slot already more than 30 minutes late when recorded is skipped. A timely queued entry may wait beyond that window. Inspect long waits, especially after unconfirmed cancellation. Pause the plan to cancel its backlog.

Coalescing happens on insertion, even if several requests arrive between scans. A replay is idempotent. A superseded occurrence is skipped with reason `coalesced` and `coalesced_into_id` pointing at its successor. The latest pending input wins, including across manual and clock sources on the same revision. Distinct acceptance events keep only the newest pending result. Choose queue for workflows that require every accepted result. Admitted work is untouched.

The metrics endpoint counts waiting heads and FIFO followers in `waiting`. The `coalesced_today` count is included in skipped_today. All policies retain live authorization, executor checks, UTC quota and runtime capacity limits.

## Schedule kinds

Choose manual, accepted, once (on YYYY-MM-DD), daily, weekly (ISO weekdays 1–7), monthly (day 1–31), interval or cron. Only once, daily, weekly and monthly require `at` in HH:MM. The timezone defaults to UTC. Skip missing month dates and DST gaps. Pick the earlier repeated instant. Invalid one-off local times are rejected. Run now leaves the cursor alone. Accepted plans cannot run manually. Only the first approval-to-acceptance transition of an eligible ordinary root task can enqueue a follow-up. Attach up to 3,500 characters of accepted text as untrusted input. Collaborative prompts cap the combined text at 5,000 characters.

## Wakeup and recovery

The API sends an empty PostgreSQL notification on `task_plan_work` within the transaction that saves, replaces, enables, pauses or archives a plan, or inserts a manual or accepted-result occurrence. A rollback sends nothing. A repeated request ID returns the original occurrence without an extra notification. Scheduled slots are consumed in the current scan.

A worker subscribes before scanning. It selects the earliest enabled plan or pending retry using the database clock and limits the wait to 30 seconds by default. A new notification interrupts that wait. Multiple hints can share one scan. Due work left by a batch or locked team gets a 250 ms backoff. The worker reattaches after a disconnect, and checks the durable queue even if LISTEN is unavailable. A wakeup carries no work or authority. Existing scope, revision, executor and duplicate checks run on admission.

The maximum wait does not guarantee a start time. A stored overdue slot older than 30 minutes is skipped, then the cursor advances to the next future slot. Runtime capacity errors retry after 30, 120 and 300 seconds. Reaching the per-owner/workspace ceiling of 20 daily admissions (UTC) skips further work. Permission or executor changes block dispatch and pause the plan. Pausing, replacing or archiving cancels pending work. An admitted occurrence indicates submission only. For teams, follow task_id via GET /api/v1/ai-teams/{team_id}/tasks/{task_id}.

### Interval

For a check every two hours, POST this object directly to `/api/v1/task-plans/preview` or use it as the `schedule` field when creating a plan.

```json
{"kind":"interval","interval_minutes":120}
```

The value must be an integer from 1 to 525600. Multiply hours by 60. Enabling or resuming starts a full interval from that instant, including seconds. Preview simulates enabling now. Existing plans return their actual next_due_at. Intervals measure elapsed time in UTC, including across DST. Running manually never resets the timer.

If a 10-minute plan is due at 09:00 and scanned at 09:21, only the stored 09:00 occurrence is considered. The next due time is 09:30. Missed intermediate slots do not create a burst. The same 30-minute expiry applies to the stored occurrence.

### Cron

For two weekday briefs at 09:00 and 17:00 Shanghai time, use this schedule.

```json
{"kind":"cron","cron":"0 9,17 * * MON-FRI","timezone":"Asia/Shanghai"}
```

| Position | Field | Allowed values |
|---|---|---|
| 1 | Minute | 0–59 |
| 2 | Hour | 0–23 |
| 3 | Day of month | 1–31 |
| 4 | Month | 1–12 or JAN–DEC |
| 5 | Day of week | 0–7 or SUN–SAT, Sunday is 0 or 7 |

Use five fields, up to 128 characters. Names are case insensitive. Use `*`, comma lists, ascending inclusive ranges and positive steps such as `*/15` or `9-17/2`. A step is bounded by its field width. When neither day field begins with a wildcard, matching either is sufficient. Otherwise both must match. For instance `0 9 1 * MON` includes the first day of each month and every Monday. Weekdays follow the calendar, ignoring public holidays. Local gaps are skipped and repeated wall minutes run once at the earlier instant. Seconds, years, commands, macros and Quartz extensions are unsupported. Invalid expressions return 422.

**Quota**. The default 20 admissions per UTC day is shared across this owner's plans in the workspace, including manual runs. A 30-minute schedule has 48 possible slots on a full day. After the limit additional slots are recorded as skipped. Review history and metrics for quota, overlap and expiry decisions.

**Rollout**. Drain old schedulers, migrate through 0126 and upgrade all API and worker replicas before enabling guardrails or creating employee or collaborative plans. A previous scheduler can ignore queue order, start a fresh session or submit collaborative work to the lead alone. Downgrade to 0124 refuses explicit busy policies in plans or history. Downgrade to 0123 refuses session-bound plans or occurrence history. Downgrade to 0122 refuses incompatible plans, including archived ones. Keep the current schema and use a compatible build if such plans exist.

## Automation delivery

Both scheduler modes call `applications/platform_runtime/task_automation.poll`. It materializes due slots and calls `automation_dispatcher.dispatch_next` once per ready occurrence, up to the batch limit. Manual and accepted-result triggers also enter through the pending table. New trigger producers should enqueue a durable occurrence and leave team submission to the dispatcher.

The dispatcher locks and rechecks the occurrence, reconstructs current owner access and applies executor, overlap and quota checks. A team admission stores the occurrence ID as the task ID. Collaborative runs initially expose only the task ID. The lead run and conversation become available after contributor completion. A direct employee admission stores the runtime ID in `direct_run_id` and leaves `task_id` null. Read `run_id`, `conversation_id` and `execution_status` from occurrence history for either target. An incomplete receipt rolls back submission and defers retry by one minute. Execution and review continue through the existing runtime and team services.

## Optional plan guardrails

Include this object in a plan on create or replace. Omitted policies retain legacy defaults on create. Replacing a guarded plan requires an explicit `guardrails` object. Use `{}` to remove restrictions. Editing a plan with per-run approval or setting this mode requires `approval.process`.

```json
{
  "guardrails": {
    "approval_mode": "each_run",
    "ends_at": "2027-12-31T16:00:00Z",
    "max_runs": 30,
    "max_consecutive_failures": 3,
    "run_timeout_seconds": 600,
    "token_budget": 200000,
    "cost_budget_cny": "50.00",
    "allowed_tools": [],
    "allowed_skill_ids": [],
    "allowed_knowledge_base_ids": []
  }
}
```

- Each allowlist restricts the corresponding published resources of every participant. Empty lists deny that category. Omitted lists inherit existing controls. Dynamic global resource selection is incompatible with allowlists. A mismatch blocks delivery. Native tool approvals and sandbox policies still apply.
- Approval defaults to `inherit`. With `each_run`, the owner with submit and approval rights sends `POST /api/v1/task-plans/{pid}/runs/{occurrence_id}/approval` with `{"revision":2,"decision":"approve"}` or `"reject"`. Check the current revision and the pending occurrence first. The review window is 30 minutes from enqueue. Existing lateness rules still apply. Duplicate or stale decisions return 409. Approval wakes the scheduler for authorization and delivery checks. This is owner confirmation, with no independent second reviewer.
- End time and lifetime admitted count finish the plan. Consecutive failures since enable and cumulative usage thresholds pause it. Inspect `stop_reason` and occurrence history. Pending entries are cancelled on automatic stop. Already admitted work continues. The timeout applies per runtime run and can only shorten the platform limit.
- With `runtime.read`, use `GET /api/v1/task-plans/{pid}/usage` for integer `tokens`, decimal `cost_cny`, `missing_tokens` and `missing_cost`. The runtime ledger supplies effective token totals and gateway billing supplies CNY amounts. A missing required measurement for a completed run pauses further admission. Re-enable after correcting evidence or adjusting the limit.
- Budget checks run before admission and on scheduled checks every 30 seconds while enabled. Budgets exclude parallel occurrence delivery. A running task, multiple team members or delayed billing can exceed a threshold. These limits do not reserve provider funds.
- Drain old schedulers and upgrade all API and worker replicas together. Migration 0126 indexes gateway calls by run. Schedule a maintenance window for large billing tables. Downgrade to 0125 refuses plans with stored restrictions, stop reasons or occurrence approval history.

## Workspace and Console

Workspace exposes personal plans at `#/automations`. Editing a plan replaces its full configuration, preserves its target and returns it to draft. Enabling, pausing, manual triggering and permanent archival require explicit confirmation. A scheduled delivery estimate uses the selected timezone. History shows local timestamps. A manual trigger can remain pending until reviewed.

| Read endpoint under /api/v1/task-plans | Required access | Scope and response |
|---|---|---|
| GET /approvals | Authenticated personal owner with team.task.read, team.task.submit and approval.process | Current enabled revision and pending unexpired occurrences, earliest deadline first. Use offset and size (1–100). Review against the returned plan_id, id and revision. |
| GET /monitor | audit.read | Deployment configuration and workspace totals, scoped executor names and allowed vs. published versions, newest 30 event IDs, actions and timestamps. Available while plan execution is disabled. |

The Console automation monitor is a read-only tab under observability. It reports the configured scheduler topology. It does not probe worker liveness. Failure counts include blocked or failed admissions in the previous 24 hours. Runtime errors after admission belong to the owner's execution history. No instructions, results, actors or audit payloads are returned by the monitor.
