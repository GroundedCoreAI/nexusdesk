# Phase 7 · Permission management console

> 2026-12-18 · Show the actual workspace next to scoped assignments and the tenant label on Admin. Show affected workspaces before rename or retirement. Display the action registry with read-only, assignable and delegable capabilities distinguished. Evidence in a preview describes matching rules. Final resource access also depends on the requested object and version.

> Final design · Created 2026-12-16 · [Requirements](02-requirements.md) FR-7–12 · [Contracts](03-technical-design.md)

## 1. Follow one decision

Start with the person, keep the workspace visible and answer “why” at the point of change. Use the following example throughout. Names, times and counts in the four reference images are illustrative. The specifications below govern behavior.

| Step | What the administrator sees | Next action |
|---|---|---|
| Organization | W1 › R&D › Team 1 · Li | Open Li’s row without resetting the tree. |
| Members | Li · role A · library X · READ allowed | Stage role B alongside A. |
| Preview | W1 · X · READ · Allowed → Denied · B denies, A allows. Y stays allowed. | Inspect B read-only or cancel. Confirm loss to apply. |
| Roles | B › Resources › X · matching version and validity | Verify Li against X and Y after commit. |
| Audit | Assignment change, then a separate decision if recorded | Return to Li. Removing B would restore access and requires delegation. |

Use one reusable explanation strip in details, preview and verification. Read left to right as **scope → subject → object / action → result**. Expand below it to show the action prerequisite, winning rule, other matches, version and evaluation time. Missing authority to inspect a rule yields “Restricted source”. Label simulations “Preview” and never imply that a request ran.

## 2. Shared layout and visual system

Keep the NexusDesk shell and workspace control. Expand **Organization & permissions** in the sidebar into Organization, Members, Roles and Audit. Mirror the same permitted items in order as tabs below the compact shield, title and scope. A click, bookmark, refresh or Back updates both highlights from the same route. Expand the active group on entry. On narrow screens close the navigation drawer after selection and scroll the active tab into view. Canceling a dirty navigation leaves both selections unchanged.

| Content width after shell padding | Organization / Roles | Members / Audit |
|---|---|---|
| ≥1240 px | 272 px index · fluid center · 264 px summary, two 16 px gutters | Table and 380 px member panel. Audit spans full width with four equal metrics. |
| 880–1239 px | 240 px index, summary behind Details | Details overlay up to 420 px, metrics 2 × 2. |
| <880 px | One pane, index opens first, Back restores selection | Full-screen details, filters in a sheet, secondary columns in row details. |

- Map scoped Ant Design tokens to ink #14233F, canvas #F4F7FC, surface #FFFFFF, divider #DCE4F0, accent #1759D3 and selection #EAF2FF. Echo the navy navigation in headings. Mark selection with a 3 px leading line and a check. Reserve green, amber and red for labeled outcomes. No color-only meaning.
- Use the console typeface with PingFang SC / Noto Sans CJK SC fallback, 24/32 semibold title, 18/26 section heads, 14/22 body, 12/18 metadata, tabular numbers. Use 8 px spacing increments, 12 px panel radius, 40 px controls, 48 px rows or 60 px with a second line. Pin table headers and the edit footer within their pane. Reserve shadows for overlays.
- One primary action per active pane. In edit mode use “Preview changes” and “Cancel”. Slide details in over 160 ms, skip movement for reduced motion. Maintain visible focus, keyboard tree and tab navigation, labeled icon buttons, Escape to close clean panels and focus return. Announce counts, losses and errors. Use i18next for labels, dates and plurals. At 200% zoom allow local table scrolling only.

## 3. Organization · FR-7 / FR-12

![Organization reference / 组织架构参考图](references/organization.png)

**Index.** Search Local and authorized Synced branches separately. Label both sources even for matching names. Expand matching ancestors and retain previous expansion on clear. Show direct distinct members of each active node. Parent totals exclude child-only members. Multiple departments may contain the same user. Never sum the tree to obtain the tenant count.

**Center.** Show breadcrumb and tabs for Members, Children and Existing policies. Open a member, drill down or inspect an existing organization/department knowledge rule with its subject, effect, action, expiry and source. Keep membership display separate from the evaluator’s actual subject proof. The batch action targets a frozen list of people. Later joiners receive nothing from that batch.

**Summary.** Show source, parent, sync time and direct count. Replace the ring chart with sorted horizontal bars showing distinct direct members per active role. Label overlap. Hide absent manager, title and creation data. Show last sync only for external nodes. An unavailable, stale or quarantined feed disables only its branch. Show reason, Retry and member search.

**Local departments.** Start with “Create department” even without a feed. The form takes name, optional parent (top level by default) and optional lead from direct members. Assign the first lead after adding members. Edit opens the same form with the current path. Exclude self and descendants from parent choices. Show the old and new subtree paths before moving.

**People.** Add an existing tenant member, remove only this link or transfer to another local department. Preview source, destination, retained memberships and unchanged role assignments. A lead must be cleared or replaced before removal. Keep “Assign roles” separate with an explicit workspace. A transfer never transfers a synchronized membership.

**Deactivate.** Show child and member counts with links to resolve blockers. Confirm only when empty and without a lead. Hide inactive departments from pickers, retain history. Synced departments display a lock and “Managed by source” in place of structural controls.

## 4. Members · FR-8

![Members reference / 成员管理参考图](references/members.png)

Search by supported identity fields. Combine department, role, account and assignment filters with AND. Reset returns to the first page. Show identity, department, two role chips plus overflow, account state, assignment state and actions. Suppress absent email and activity. Use “Disabled”, “Pending assignment” or “Assigned” for account and assignment information. Only a concrete check can report allowed or denied.

Row selection opens **Roles and permissions / Resources / Data scope / History**. The checkbox selects for batch only. Chips open the role, removal opens the assignment editor. A single picker stages additions and removals. Keep invite, edit, enable/disable and local password reset under the existing identity restrictions. Display temporary secrets once, outside history. No new roster export.

Select all applies to the current page. Retain explicit IDs across pages with a visible count and a review list. Confirm clearing selection on filter change. Show unchanged, gaining and losing members before commit. A person can gain and lose different rights. Invalid targets block the entire batch. Cancel leaves the saved state untouched. After success refresh the table, details and counts, then offer “Verify access” and authorized history.

## 5. Roles · FR-9

![Roles reference / 角色管理参考图](references/roles.png)

**Left.** Search and facet by All / Built-in / Custom, with retired roles behind a status filter. These filters never constrain the assignment picker. Create an empty custom role. Skip copying rules or assignments. Labels use Admin, Operator and Viewer consistently.

| Center tab | Interaction |
|---|---|
| Functions | Module → action, description and selected/total. Expand all, selected only and search affect visibility. A mixed parent selects eligible children with explicit count. Disable group changes during filtering. Built-ins show the product version and lock reason. |
| Resources | Menu, knowledge, skill, connector and tool. Filter by target, version, subject and state. Inspect prerequisites, allow/deny, validity and revocation. Open the full rule manager for other subjects or verification. |
| Data scope | Read-only tenant and workspace contributions. Show metadata inheritance separately from local rules. Choose a member and action to verify. Never infer “all data” from a role. |
| Basic information | Name, code, origin, status, revision and available provenance. Tenant-wide rename and retirement require impact review across all affected scopes. |

**Right.** Show distinct contributed action codes, active rule IDs grouped by effect and distinct current assignees in scope. Label these as configuration. “View all” opens Members filtered by UUID. No summary may imply effective object access. Edit one form at a time. An unsaved draft survives read-only inspection. Leaving requires discard or stay.

## 6. Audit · FR-10

![Audit reference / 授权审计参考图](references/audit.png)

**Changes.** Four cards count total, organization and member changes, role definition/action changes and resource/menu rules. Count each visible committed event once. Include department edits, transfers, accounts and assignments in the organization and member category. A batch is one event with a separate affected count. Filter by interval, operation, target and actor. Default to the last 30 calendar days including today in the displayed timezone. Query applies filters, Reset restores defaults. Cards follow the whole filtered set. Omit trends, partial success and speculative failures.

Show time, actor, operation, object, short delta and recorded outcome. Open a read-only before/after drawer with scope, reason if available and authorized links. Deleted objects retain a redacted historical label. A member history link filters by affected member, not actor. No one-click undo.

**Access decisions.** Replace cards and change filters with correlation search, cursor navigation and existing authorized export. Show time, resource type, action, result, reason code and policy version where available. Keep absent fields unknown. Never match a change to a denial by time proximity. Separate loading, no matches, no permission and service failure. Retry retains applied filters. A failed summary leaves the rows usable.
