# Phase 7 · Unified roles — Acceptance plan

> 2026-12-18 · Check the existing Quickstart project on port 46437. Compare app environment keys before replacement and verify database and mock service IDs afterwards. Require head 0111_scoped_assignments, healthy services and an authenticated four-page walkthrough. See [acceptance evidence](07-acceptance-report.md).

> Acceptance plan · 2026-12-15 · [Goals](01-business-goals.md) G1–G6 · [Requirements](02-requirements.md) AC-1–11 · [Tests](04-test-plan.md)

> Revised 2026-12-16 · [Four-view walkthrough](10-console-design.md) included.

## 1. Scope and responsibility

One acceptance owner may run checks and record the result. Review R1–R4 before development. After implementation require applicable regression evidence, no open P0/P1 and a known build and migration head. No test or acceptance result is asserted here.

## 2. Environments

| Environment | Use |
|---|---|
| Isolated PostgreSQL and browser sessions | Empty install, two tenants, conflicting grants, emergency access, concurrency and reversible migration rehearsals. |
| Retained Quickstart https://127.0.0.1:46437 | After implementation, verify health, head, sign-in, roles and scoped decisions with designated test identities. Preserve data and dependencies. Never simulate lockout or downgrade here. |

## 3. Functional acceptance

Use P7 case IDs below. For each row retain the executor, date, environment, SHA, fixture, actual result and evidence link. Reuse existing test results when available.

| ID | Exercise | Pass criterion | Evidence |
|---|---|---|---|
| A1 / AC-1 | Restart and create a job. Find the same role in member and policy screens. | Admin, Operator and Viewer appear once each. One custom UUID resolves consistently everywhere. | UT-01, IT-01–02, CM-01 |
| A2 / AC-2 | Assign a pending user. Combine two built-ins and a custom role. Remove one and retire another. | First sign-in works. Unrelated assignments survive. Retirement removes all contributions of that role. | UT-02, IT-03–05, CM-02 |
| A3 / AC-3 | Compare X and Y with conflicting roles. Revoke mid-session and resume a task. | Deny source visible for X. Y unaffected. Clients, API and worker agree. No rejected action executes. | UT-03–04, IT-05–08 |
| A4 / AC-4 | Attempt self-escalation, scope expansion, concurrent manager removal and recovery replay. | Only delegated operations succeed. A manager remains available. Recovery cannot authorize ordinary calls. | UT-05, IT-01, IT-09–10, CM-02 |
| A5 / AC-5 | Compare both migration paths, machine decisions and rollback branches. | All original identities accounted for, no unexplained changes, unsafe rollback blocked. | UT-06, IT-11–13, CM-03 |
| A6 / AC-6 | Inspect parent and child, then invalidate the source. | Direct counts match, stale assignment blocked, no implicit roles. | UT-07, IT-14 |
| A7 / AC-7 | Preview B, force conflict and retry a confirmed batch. | Loss visible, atomic commit once, account actions preserved. | IT-15, CM-05 |
| A8 / AC-8 | Edit a filtered role, open linked members and verify X/Y. | Hidden keys unchanged, no write via scope summary, correct denial source. | UT-08, IT-16 |
| A9 / AC-9 | Open assignment history and inspect a denied decision. | Filtered totals reconcile, restricted data and exports protected. | UT-09, IT-17 |
| A10 / AC-10 | Open legacy links, navigate back and switch W1 to W2. | Correct view, accessible focus, no stale subject or draft. | IT-18, IT-21, CM-04–05 |
| A11 / AC-11 | Create and reorganize a local team without sync, introduce a synced namesake and retire the empty local team. | Local changes audited once. Synced edits, stale changes and implicit grants blocked. | UT-10, IT-19–20 |

## 4. Manual checks

1. A1 — A reviewer can assign any role without choosing a category first.
2. A2 — Confirm the preview identifies the tenant or workspace affected and explains the effect of retiring a shared role.
3. A3 — Verify that a reviewer can identify the exact source of a denied action and distinguish it from a hidden menu.

4. A6–A9 — Follow Li from Team 1 to X, inspect B and return from history. Verify that role overlap and the difference between a change and a request are clear.
5. A10 — At narrow width use the keyboard to cancel a dirty edit and return to the original row.

## 5. Mandatory gates

| Gate | Required evidence |
|---|---|
| C1 | IT-03, IT-09–10 show isolation, safe delegation and no permanent bootstrap privilege. |
| C2 | IT-05–08 and CM-02 show immediate revocation, atomic updates and redacted audit. |
| C3 | IT-11–13 and CM-03 show complete conversion, equivalent machine access and safe rollback. |
| C4 | IT-14–18 and CM-05 prove directory freshness, batch atomicity, audit isolation and safe scope switching. |
| C5 | IT-19–20 prove local and synced isolation, transfer integrity and lossless rollback protection. |

## 6. Decision record

Pass requires evidence for every A/C item and no P0/P1. A failed gate blocks acceptance. Missing environments remain pending_env and skipped cases remain pending. Conditional acceptance is limited to P2/P3 issues with an owner and deadline after all gates pass. Record results in 07-acceptance-report.md. Production rollout requires a separate decision.

| Owner | Executor | Date | SHA / head | A1–A11 | C1–C5 | Decision | Evidence and issues |
|---|---|---|---|---|---|---|---|
| — | — | — | — | Pending | Pending | Pending | — |
