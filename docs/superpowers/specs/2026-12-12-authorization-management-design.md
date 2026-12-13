# NexusDesk authorization management

> Status: Approved. Created 2026-12-12. Basis: the authorization console lifecycle and the user's selection of the unified navigation design.

## Workflow

System Management has one **Authorization management** entry. Administrators use three peer tabs in this order: **Members**, **Roles and permissions**, and **Workspace authorization**. The page header shows the selected workspace. The shared toolbar, table, status tags and drawers follow the existing NexusDesk administrative layouts.

| Tab | Responsibility | Common next action |
|---|---|---|
| Members | Invite and manage tenant accounts, show the platform role and display business role memberships for the selected workspace | Assign a business role or open that role in Roles and permissions |
| Roles and permissions | Create, rename and retire workspace business roles and manage their members. Show the built-in platform matrix in a read-only subtab. | Open Workspace authorization filtered to the selected business role |
| Workspace authorization | View and maintain Knowledge, Tool, Skill and Connector rules. Each resource tab also provides the existing check for the signed-in user. | Review a binding, add or revoke a rule, or check a real call |

Business roles is the default Roles and permissions subtab. Existing invitation, credential, session and account status actions stay with the member details. Keep the primary list action visible in the toolbar and move per-record editing into the existing right-hand drawer pattern. Workspace authorization keeps the four resource tabs and uses a shared filter bar, rules table and per-resource actions. New-rule forms and authorization checks open in drawers so the current list and filters remain visible upon return.

## Navigation and scope

- Use the existing workspace authorization route as the shared entry. Preserve existing member, role, workspace authorization and verification bookmarks through route aliases. Old links that target a role, selected workspace, or verification must still open the corresponding view.
- Encode the active tab, selected workspace and linked role or member in the route where they are needed for bookmarking and browser history. Show a removable filter or selection after following a cross-tab link. Changing workspace clears workspace-specific selections, rule filters and open forms before consuming results from the new scope.
- Member accounts and their platform roles remain tenant-wide. The workspace selector controls only the displayed and editable business role memberships and resource policies. A member drawer labels the workspace in the business roles section.
- Administrators can manage accounts, membership and rules under the existing server permissions. Members see the four verification tabs and submit checks as themselves. The UI never treats a selected member or role as the verification identity. Verify the member's effective access by signing in as that member.

## Data and controls

- Reuse the existing business role assignment and removal operations from both member and role drawers. Add a workspace-scoped, administrator-only membership read for the members on the current list page and the current drawer. Resolve membership through the trusted tenant, business and workspace. Refetch membership after any write.
- Filter rules by exact subject and resource on the server before pagination. A linked role shows direct rules for that role. Other roles, direct user grants and inherited ACLs can still affect the live decision. Preserve resource version, action, effect, rule status and expiry in the list and drawer.
- Keep Knowledge enrollment, Tool and Skill release eligibility, and Connector runtime eligibility as currently enforced. In the four verification drawers, preserve query examples and show results and existing decision codes from real searches or runs.
- Handle empty membership and empty rule lists with the appropriate available action. Missing or retired linked roles get a recoverable message and a route back to the list. Show failed requests near the relevant control and preserve unsaved form values. Confirm retirement and revocation and update the list only after the server confirms the write.

## Acceptance

1. An administrator can navigate from a member to a business role and then to that role's resource rules without reselecting the workspace.
2. Assigning or removing a role from either drawer updates the other tab after navigation. Changing the workspace clears selections from the old workspace and displays the new scope while retaining tenant-wide account management.
3. Adding or revoking a rule refreshes the scoped list. A rule elsewhere in the same workspace cannot appear in the selected subject or resource filter.
4. Operators and viewers can open the shared entry and see the existing checks according to their permissions. Member and role management requests remain protected. A live verification runs with the signed-in identity.
5. Old bookmarks, browser Back and Forward, direct refresh, keyboard navigation and small-screen drawers work. The full administrator-to-member authorization flow can be repeated through standard Quickstart.

Review the role and membership changes in PostgreSQL integration tests and the cross-tab and role-specific behavior in browser tests. After implementation, deploy the tested changes to the retained local Quickstart on port 46437 by recreating the application service and retaining the database and its volumes.
