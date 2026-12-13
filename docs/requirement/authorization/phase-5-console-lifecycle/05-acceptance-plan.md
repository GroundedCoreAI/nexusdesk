# Phase 5 · Authorization console lifecycle — Acceptance plan

> Status: Pending implementation and acceptance. Created 2026-12-12. Basis: AC-1 through AC-4.

One acceptance owner can execute the checklist or reuse automated evidence. Use an isolated standard Quickstart environment and record its version, affected workspace, actor and decision evidence.

| ID | Browser acceptance | Pass criterion |
|---|---|---|
| A1 | Sign in, invite two members, create a business role and assign one member | The new role starts with zero resource rules. Role and assignment persist across reload. |
| A2 | Create and protect a library, add documents and policies, compare member results | The permitted member can access the permitted document. The unassigned member and denied document are withheld. |
| A3 | Create Tool INVOKE and published Skill USE rules and execute with the member | Positive control succeeds, Skill revocation denies the next Run, and an explicit Tool deny takes precedence over the seeded Operator allow. |
| A4 | Remove a rule or assignment and retry in the original session | Access is withdrawn on the next operation. Audit history is still queryable. |

Scope and administrative boundary checks, migration compatibility and real runtime enforcement are required. Record the actual result of each case and any blocker. Acceptance requires browser configuration throughout A1–A4.

> Revision: 2026-12-12, registered workspace selector and independent Connector grants.

## Workspace and connector refinement

| ID | Scenario | Pass criterion |
|---|---|---|
| A5 | Open the workspace authorization page | Select from registered workspaces and inspect each resource's own bindings. |
| A6 | Authorize a reviewed Tool through its Connector and change the Connector rule | Invoke with both grants, then deny after revocation or explicit denial. Existing Tool denials are preserved. |
