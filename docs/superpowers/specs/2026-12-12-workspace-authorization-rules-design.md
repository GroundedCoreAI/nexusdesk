# Workspace authorization rules design

> Status: Approved. Created 2026-12-12. Basis: the approved Authorization management layout and the rule-first browser preview.

## Layout and actions

Keep the four resource tabs inside **Authorization management → Workspace authorization**. Administrators start with the rule overview for the current tab. Each tab uses the same NexusDesk toolbar, table, status tags, pagination and drawers. Resource selection filters the list in place and returns it to the first page.

| Area | Layout |
|---|---|
| Toolbar | Resource, authorization subject and rule status filters on the left. **Authorization check** and **Add rule** on the right. Clear filters returns to the overview of the current tab. |
| Table | Resource, authorization subject, action, effect, rule status, expires and actions. Keep column order and widths consistent across tabs. On narrow screens allow horizontal scrolling and keep the toolbar usable. |
| Rule actions | **View details** is available on all rows. **Revoke** is available on revocable rows in both the overview and filtered list, with confirmation. |
| Add rule | Open the same drawer pattern with the selected resource and subject prefilled. When nothing is selected, the drawer offers the eligible choices. Keep type-specific fields in their existing validation paths. |
| Authorization check | Open the existing resource-specific check in a drawer for administrators. Members continue to see the appropriate verification form directly in each tab. Live verification uses the signed-in identity. |

Retain the linked business-role filter when navigating from Roles and permissions. Show this filter in the same toolbar as direct subject selection, with clear controls. A filter on a subject displays its direct rules. Retain the current workspace and tab when clearing the filters. Keep the link to the corresponding resource center outside the primary enforcement actions.

## Resource and subject display

| Resource | Primary label | Secondary label |
|---|---|---|
| Knowledge | Library name | Entire library, or the document title when the rule targets a document. Keep the same labels whether the resource filter is set or cleared. |
| Tool | Catalog display name for the reviewed tool | Exact policy version. |
| Skill | Published Skill name | The release's semantic version and a current or historical label when that release can be resolved. |
| Connector | Connector display name | Exact policy version. Show whether the selected connector supports runtime authorization in the resource details or an inline notice. |

Display a member or role name in the subject cell and its type on the second line. Use localized names for built-in platform roles. Keep full resource, scope, subject and release identifiers in the details drawer. Existing rules remain visible if related catalog records become unavailable. Provide a localized fallback label and retain the original identifiers in details.

Do not silently rebind an older Skill rule to the current release. Rules for earlier or orphaned releases remain readable and revocable. Creation continues to use the server-approved exact resource or release. A library without protection keeps its enrollment action. A connector outside the reviewed runtime lane remains discoverable, and its selection explains why rule creation is unavailable.

## List data and states

- Apply resource, exact subject and rule status filters server-side within the trusted tenant, business and workspace before pagination. Existing administrative read boundaries and write endpoints remain in force. Role-based links retain their existing direct-rule semantics.
- Derive the displayed rule state as of the server request from the recorded status, effective time where supported, and expiration time. An unreached effective time is **Scheduled**. An elapsed expiration is **Expired**, even when the stored row has not transitioned yet. Recorded withdrawal or disablement takes precedence. A rule marked **Active** describes that rule's validity window and does not represent the signed-in user's final runtime decision.
- Distinguish loading, unavailable data and a genuinely empty result. A failed read offers retry and cannot present the previous resource's rows as actionable. Reset pagination when filters change, and retain the active filters after a write. Offer a path back to the overview when filters match no rules.
- Resolve names through the existing scoped catalogs and version records. Preserve historical rule identifiers and results when catalog data is missing. No evaluator, authorization precedence, grant scope or requirement for an exact release changes in this work.

## Acceptance

1. All four tabs show the same toolbar, table columns, action positions and loading and empty states. Switching tabs or resizing the console leaves the actions usable.
2. A library with a document rule shows the document title consistently before and after filtering. The Tool and Connector rows use readable names. A historical Skill rule keeps the original release and labels it accordingly.
3. Subject, resource and status filters apply before pagination and stay inside the selected workspace. Scheduled, expired and withdrawn rules appear in the matching filters. Existing operations remain available only where the server authorizes them.
4. Administrators can add or revoke rules in supported cases. Unprotected Knowledge and unsupported Connectors display their setup or availability information without presenting an executable authorization action.
5. A verification run retains the current authenticated identity and the selected workspace in all four tabs. Existing grant, ACL and runtime authorization behavior passes regression tests before deployment to the retained 46437 Quickstart instance.
