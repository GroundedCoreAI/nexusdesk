# Resource authorization and console navigation

> UI, policy and implementation design approved on 2026-12-12.
> Basis — the reviewed browser prototype with three center links and the [Phase 6 requirements](../../requirement/authorization/phase-6-resource-navigation/02-requirements.md).

## Administration flow

Keep one workspace selector and three sections. Members shows platform and business roles, account state and shortcuts to assignments and effective access. Roles keeps the read-only platform matrix separate from business role editing, retirement and membership. Both sections link to scoped resource rules with the subject preselected. Changing scope clears stale subject and resource selections.

Resource Authorization replaces the Workspace Authorization label. Keep the existing URLs. Use a segmented switch for Knowledge, Skill, Connectors and Menu Pages. Keep a single primary action per section. Put the relevant center link immediately before Verify and Add grant. Open a new tab without sharing the opener so filters survive. Use the real Knowledge management, Skill library and Connector center routes. Hide shortcuts to inaccessible pages. Keep the menu tab free of a center link.

## Connectors

One backend list returns parent and child rules, including history. The UI identifies the rule target explicitly in list, verification, creation and revocation. Selecting a connector includes its reviewed tools. A tool without a registered parent remains under Independent tools. Preserve the exact stored keys and existing runtime gates. The legacy tool URL opens the connector view with the tool scope selected.

## Menu pages

Mirror the console hierarchy as a searchable tree with registered, available extension pages. Select a leaf to inspect its rules on the right. Show subject, type, effect, validity and actions. Use a page picker on narrow screens. Show an explicit empty state for inherited defaults. Verify explains the signed-in user's decision and its sources. Keep management writes admin-only.

The approved policy follows the preview. A matching allow opens a page shell without changing operation privileges. A matching deny wins across member, platform role and active business roles. Absent applicable rules, inherit the existing page default. Revoking an allow restores that default unless another rule applies. To block a default-visible page, use deny. Protect administrator access to Authorization Management for recovery. Disabled features and extension prerequisites remain mandatory.

A server decision controls sidebar items, direct routes, deep links and shortcuts. Hash routes never reach the HTTP server, so the console checks before mounting a page. Existing backend API checks continue independently. A menu deny does not revoke data API permissions. See the [technical design](../../requirement/authorization/phase-6-resource-navigation/03-technical-design.md) and [acceptance plan](../../requirement/authorization/phase-6-resource-navigation/05-acceptance-plan.md).
