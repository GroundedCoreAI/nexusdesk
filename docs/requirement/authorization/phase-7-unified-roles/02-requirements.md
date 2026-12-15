# Phase 7 · One role directory — Requirements

> Draft · Created 2026-12-15 · [Goals](01-business-goals.md) G1–G4 · [Design](03-technical-design.md)

## Product decision and proposals

**Confirmed.** Retain Admin, Operator and Viewer. Manage every role in one place. Remove separate role categories from creation, member assignment, filters, rule subjects, previews and audit labels.

**Proposed for review.** Allow any combination of roles, including multiple built-ins. Show the resulting access before save. Built-in identity and baseline actions are protected. Membership and scoped rules are configurable. Custom roles support editable actions. No role is required as a prerequisite for another.

## User stories

- US-1 / G1 — An administrator can select existing roles and create a job from the same directory.
- US-2 / G2 — A member can work across scopes with an explanation for allowed and denied actions.
- US-3 / G3 — A delegated manager can assign approved rights within a workspace without gaining tenant administration.
- US-4 / G4 — An operator can prove upgrade equivalence and safely stop or revert a failed rollout.

## Functional requirements

| ID | Trigger and input | Required result | Failure behavior |
|---|---|---|---|
| FR-1 US-1 | First boot or restart | Seed three definitions per tenant. Assign only the initial administrator. Never manufacture operator or viewer accounts. | Roll back incomplete initialization. Retries preserve assignments. |
| FR-2 US-1 | Open Roles and Permissions, search or edit | One list with name, origin, scope, members and status. Details show actions, menus, resources, members and effective access. Create empty custom roles and retire with impact preview. | Reject protected changes, ambiguous input and stale revisions. |
| FR-3 US-1/2 | Select member, scope and roles | Assign any eligible role set, including custom alone, to an enabled pending user. Apply explicit additions and removals together. | Preserve hidden selections and all unrelated scopes on failure. |
| FR-4 US-2 | Preview, sign in, request a resource or resume work | Use current assignments and exact resource rules. Report action sources, matching denies and scope. Recheck after revocation. | No applicable assignment means pending access. Disabled identities fail. |
| FR-5 US-3 | Delegate rights, change a role, disable a manager or recover | Check scope and delegation rights, guard the final administrator, log recovery separately. | Reject self-escalation and indirect expansion through shared roles. |
| FR-6 US-4 | Upgrade or reverse migration | Reconcile identities, role references, rules and machine access at the same effective time. | Halt on orphan records, unexpected changes or lossy downgrade. |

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
