# Phase 7 · One role directory — Requirements

> 2026-12-18 · Role definitions belong to a tenant. Renaming and retiring a definition affect every workspace. The action editor and membership changes apply to the selected workspace, except for the protected tenant administrator. A department selection carries its node ID and explicit member IDs through preview and commit. No department grants an implicit role.

> Final design · Created 2026-12-15 · [Goals](01-business-goals.md) G1–G6 · [Design](03-technical-design.md)
> Revised 2026-12-16 · Retain the five adopted decisions. See [console design](10-console-design.md).

## Adopted product decisions

**Confirmed.** Retain Admin, Operator and Viewer. Manage every role in one place. Remove separate role categories from creation, member assignment, filters, rule subjects, previews and audit labels.

**Adopted model.** Allow any combination of roles, including multiple built-ins. Show the resulting access before save. Built-in identity and baseline actions are protected. Membership and scoped rules are configurable. Custom roles support editable actions. No role is required as a prerequisite for another.

## User stories

- US-1 / G1 — An administrator can select existing roles and create a job from the same directory.
- US-2 / G2 — A member can work across scopes with an explanation for allowed and denied actions.
- US-3 / G3 — A delegated manager can assign approved rights within a workspace without gaining tenant administration.
- US-4 / G4 — An operator can prove upgrade equivalence and safely stop or revert a failed rollout.
- US-5 / G5 — A manager finds a colleague by department, adjusts a selected group and checks the result for one person.
- US-6 / G5 — An auditor distinguishes a policy edit from an access denial and returns to the original investigation.
- US-7 / G6 — A tenant administrator manages local teams without an external directory and keeps synchronized records intact.

## Functional requirements

| ID | Trigger and input | Required result | Failure behavior |
|---|---|---|---|
| FR-1 US-1 | First boot or restart | Seed three definitions per tenant. Assign only the initial administrator. Never manufacture operator or viewer accounts. | Roll back incomplete initialization. Retries preserve assignments. |
| FR-2 US-1 | Open Role management, search or edit | One list with name, origin, scope, members and status. Details show actions, menus, resources, members and effective access. Create empty custom roles and retire with impact preview. | Reject protected changes, ambiguous input and stale revisions. |
| FR-3 US-1/2 | Select member, scope and roles | Assign any eligible role set, including custom alone, to an enabled pending user. Apply explicit additions and removals together. | Preserve hidden selections and all unrelated scopes on failure. |
| FR-4 US-2 | Preview, sign in, request a resource or resume work | Use current assignments and exact resource rules. Report action sources, matching denies and scope. Recheck after revocation. | No applicable assignment means pending access. Disabled identities fail. |
| FR-5 US-3 | Delegate rights, change a role, disable a manager or recover | Check scope and delegation rights, guard the final administrator, log recovery separately. | Reject self-escalation and indirect expansion through shared roles. |
| FR-6 US-4 | Upgrade or reverse migration | Reconcile identities, role references, rules and machine access at the same effective time. | Halt on orphan records, unexpected changes or lossy downgrade. |
| FR-7 US-5 | Select directory source and department | Show direct members, children, existing scoped policies and distinct counts. | Missing or stale proof disables selection from that source. Preserve independent member lookup. |
| FR-8 US-5 | Filter members and select explicit IDs | Open a detail panel or preview one atomic batch of role deltas. Retain account controls. | Any invalid target cancels the batch. Reconfirm changed selections. |
| FR-9 US-1/2 | Inspect a role and verify access | Group actions, retain menu and resource editors, explain scope and link to affected members. | Lock protected actions and refuse incomplete replacements. |
| FR-10 US-6 | Filter changes or access decisions | Return permitted summaries, records and redacted details for one scope. | Hide unavailable measures and deny unauthorized exports. |
| FR-11 US-3/6 | Link sidebar and tabs, open old links, change scope or return | Preserve the investigation within scope and support resource-only managers. | Clear stale data and block unresolved subjects. |
| FR-12 US-7 | Create, edit, reparent or deactivate local departments, set a lead and add, remove or transfer members | Preview affected links and commit one audited tenant change. Keep explicit roles intact. | Reject synchronized writes, cycles, cross-tenant links, stale edits and deactivation with dependencies. |

## Nonfunctional requirements

Use server-verified scope, atomic writes and redacted audit. A committed revocation applies to the next request and subsequent task actions. No configuration switch may silently restore old rights. Preserve existing password policy, language support and tenant isolation.

## Acceptance criteria

| ID | Scenario | Pass condition |
|---|---|---|
| AC-1 FR-1/2 | Install and browse | Exactly three built-ins, one selector, no duplicates after restart. |
| AC-2 FR-2/3 | Assign, edit and retire | First assignment and mixed roles work. Changes affect only intended assignments. |
| AC-3 FR-4 | Evaluate and revoke | Both clients, API, preview and resumed actions agree for the same scope. |
| AC-4 FR-5 | Delegate and recover | No privilege expansion, cross-scope edit or administrative lockout. |
| AC-5 FR-6 | Upgrade and roll back | No unexplained changes for people or machines. All references accounted for. |
| AC-6 FR-7 | Select parent and child, then expire source | Counts follow direct membership. No implicit assignment or stale batch. |
| AC-7 FR-8 | Add a denying role to two people | Preview identifies losses. Only a confirmed, valid batch commits once. |
| AC-8 FR-9 | Filter actions, edit, verify X and Y | Hidden actions survive. Menu, scope and object results remain distinguishable. |
| AC-9 FR-10 | Investigate a change and a denial | Totals match filtered events, traces stay separate, restricted data stays hidden. |
| AC-10 FR-11 | Compare sidebar and tabs, replay bookmarks, switch scope, navigate by keyboard | Authorized tools remain reachable. No stale rows, focus loss or silent scope substitution. |
| AC-11 FR-12 | Start without sync, create a team, change lead and parent, transfer a member and retire the empty team alongside a synced namesake | Only local links change. No inherited role or ACL change. Invalid requests leave no partial state. |
