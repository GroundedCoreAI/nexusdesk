# Phase 6 · Requirements

> Approved · 2026-12-12 · Based on [G1–G3](01-business-goals.md).

## User stories

US-1. As an administrator I can select a member or role and follow their rules to the relevant center.
US-2. As a connector owner I can see which parent and tool rules affect a call.
US-3. As an administrator I can allow or deny a console page for a member, business role or platform role and verify the result.

## Functional requirements

| ID | Trigger and input | Expected behavior | Failure handling |
|---|---|---|---|
| FR-1 | US-1, open a section or follow a subject | Show Members, Roles and permissions, Resource authorization. Keep workspace and subject context. Provide invitation, business role creation and grant creation as respective primary actions. | Clear invalid filters on scope change. Keep retry available. |
| FR-2 | US-1, select Knowledge, Skill or Connectors | Open the matching center in a new tab before Verify and Add grant in toolbar order. Preserve the originating view. | Suppress inaccessible shortcuts. |
| FR-3 | US-2, list, filter, verify, grant or revoke | Show connector and tool rules together with target labels. Retain exact authorization checks, independent tools and old links. | Reject unknown targets and mismatched parents. Confirm revocation against the exact rule. |
| FR-4 | US-3, search and select a menu leaf | List rules and allow admins to add allow or deny with optional expiry, inspect and revoke for all three subject types. Verify current access. | Reject invalid subjects, unsupported pages and cross-scope requests. Surface conflicts without losing input. |
| FR-5 | US-3, navigate or refresh | Apply server decisions before render. Matching deny beats allow, then inherit existing defaults when unmatched. Preserve administrator recovery and operation-level permissions. | Show access denied for blocked links and retry for unavailable decisions. |

## Nonfunctional constraints

Use existing scoped identity, audit, four locales and keyboard-accessible controls. Platform role membership remains tenant-level. A page grant to a platform role affects only its selected workspace. No new global setting.

## Acceptance criteria

| ID | Scenario | Expected outcome |
|---|---|---|
| AC-1 | FR-1, FR-2, follow subject and open centers | Correct context, four resource tabs, three destinations and retained filters. |
| AC-2 | FR-3, verify a connector and child tool | Combined results and unchanged allow, deny and revoke behavior. |
| AC-3 | FR-4, manage each subject type | Scoped rules and decision sources update on grant, expiry, retirement and revocation. |
| AC-4 | FR-5, open a restricted URL | Sidebar and direct access agree. No additional data privileges. Administrator can recover. |
