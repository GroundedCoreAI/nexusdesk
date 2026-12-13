# After-sales service business integration test plan

> Selected steps retested · 2026-12-13 · Based on the local working tree at 778510b including pending changes. [中文版](business-integration-plan.zh-CN.md)

Follow one returns enquiry from policy publication and shift assignment through order and ticket lookup to shift handover. Record the actual business value for each successful read. Pair each denial with a still-authorized account or object as a control.

## Run sheet and fixtures

Open the [local acceptance console](https://127.0.0.1:46437). Record date, deployed version, tenant, business, session workspace and capabilities shown in the console. The retained environment uses the protected Knowledge demo and direct employee conversations. Keep current settings. Run all business steps in Default (default). Workspace creation, switching and cross-workspace comparisons are outside this phase and carry no blocked status. Compare members, business roles, libraries, documents and conversations within Default.

One tester can operate separate browser profiles for manager M (administrator), agents O and P (operators, only O assigned), and observer V (viewer). Use disposable T for account changes. Prefix new objects with one run label such as UAT-1213-A. Record existing roles, rules, live versions and assignments. Check personal, platform, business-role and document rules for overlapping allows before denial tests. Preserve shared demo accounts, grants and releases.

Prepare two text files containing “春季退货”. The standard file says “普通订单可在14天内申请，凭证 STD-14-A”. The exception says “主管复核凭证 EXC-90-B”. Prepare an unenrolled FAQ, a second library link to the standard file, and a disposable unreferenced draft. Use mock order PO20261110001. Create or provision a ticket belonging to the agent conversation and record its conversation key, ticket ID and known status. Use the order and ticket identifiers for their respective lookups.

**Current scope** · Run 29 of 38 items. Defer X3b, G1, G2, G3a, G3b, G3c, G4, G5b and G6 pending implementation. Keep K8, X3a and G5a in scope. This status denotes an unavailable end-to-end workflow in the current Default setup. Re-entry conditions appear below.

Suggested order: A1–A3 for people, K1–K2 for libraries, K5 linking before protection, then K3–K6, K7 and K8 for the unenrolled library, C1–C3 for the connector, S1–S3 for the Skill and employee, then X1, X2, X3a and X4, A5 for menus and X5 for handover. Complete G5a and the remaining in-scope cases afterwards. Record each row separately and restore its prerequisites between withdrawal, rollback and deactivation trials.

## Retest sequence and interpretation · 2026-12-13

See the [original business report](business-integration-report.zh-CN.md). These working-tree checks use isolated PostgreSQL and test identities. Preserve the original browser outcomes. Capture the failed step, displayed error, subject and release, plus the sanitized error code when checking requests.

| Case | Setup and sequence | Interpretation |
|---|---|---|
| A5 | Run before X5 retirement. Select an active workspace role and verify membership. Add platform allow, individual deny and business allow. Recreate and assign a disposable role if needed. | A role name in place of its identifier reproduces 422. A retired valid identifier gives 400. The original 422 lacks request and error details. Revoke the personal deny to see both allows, then remove platform allow to isolate the business role. |
| S4 | Copies have independent histories. Save, test and publish v1 on the same copy. Edit one revision in two windows and check conflict on second save. Reload, retest the latest draft, confirm readiness and publish v2. | A stale revision or failed readiness can give 409. Rolling back to the sole current release gives 404. Confirm two releases first. Roll back v2 to v1 and compare the v3 snapshot to v1. Original error causes remain unconfirmed. |
| K5 | Link one original to both libraries before protection and confirm the same document identifier. Protect both before testing. | Allow A and deny B, then allow both. Deny the document and check both paths close. Revoke document deny and verify both recover. Both libraries are in one workspace. |
| K7 | Publish a returns file in a separate unenrolled library, then upload the exchange file. Search a unique word before and after completing the second publication. | Published count 1→2, exchange hits 0→1. Match the document’s own published version and chunks. Filter by date and library for two isolated searches and one hit. |
| X4 | Run before X5. An unenrolled parent needs no setup. If enrolled, ensure parent allowance. Verify employee dispatch with current release and tool. Withdraw and restore USE alone. Replace release and retry old grants before granting the new release. | X2 mock after-sales lookup cannot establish platform Skill dispatch. Check employee records for obsolete release denial, current release dispatch and no new call after withdrawal. Test Knowledge withdrawal independently with a neutral follow-up in the same chat. |

**Retest record** · 2026-12-13. Isolated PostgreSQL checks passed for 15 core and 40 extended tests covering menu subjects and precedence, draft conflict and rollback, two library paths, exchange publication and analytics, Skill replacement and withdrawal, conversation withdrawal and the capabilities below. Employee execution uses controlled model and tool doubles. Automated checks and business cases are counted separately.

Local port 46437 ran image `bi-recheck-1213-1797140070257` at migration `0101_menu_access`. Admin observed one Default workspace and 21 menu entries. An empty temporary business role received a Knowledge page allow (201), followed by revocation (204) and retirement (204). Governance capabilities and alerts returned 404. Assistant discovery returned 17 entries. These observations cover individual steps. The original 46427 browser results remain as recorded.

### Follow-up after the latest rerun · 2026-12-13

- **X3a** Use the built-in ticket tool check in Resource authorization → Connectors. Select a published employee equipped with that tool and an eligible conversation. Refresh each run until terminal. Record run IDs and actual tool results for allow, deny and recovery. Identical route-not-found responses during denial and recovery require a retry through this entry point.
- **X4** With isolated test data, record the reviewed ticket lookup Skill release and grants. Edit the instructions and save, preserving the ticket parameter, output and tool dependencies. Confirm a higher draft revision, rerun the test and publish a patch. Verify distinct release IDs. Reject the obsolete selection and deny the new release with only the old grant. Grant the new release, verify success and withdraw access again. An already-published draft requires another edit.
- **Evidence** Isolated automation covered reviewed Skill replacement, authorization and tool use. On port 46437 duplicate reviewed publication was blocked and a disposable Skill published two releases. The shared reviewed release remains v1. Use X3a and G5a for the current X3 and G5 verdicts and record deferred items separately.

### Retest conditions in Default for previously blocked cases

| Case | Reason and retest |
|---|---|
| K8 | Protected libraries intentionally hide legacy copy, delete preflight and library analytics. Reuse K7's unenrolled library. Confirm shared original and independent chunks, unlink and delete the copy. One workspace suffices. |
| X3 | Use a personal tool deny for O in shared Default for X3a. Run X3b in the Default of a disposable instance because parent enforcement persists after all parent allows are revoked. |
| G1 | Demo directory scope requires current membership data for two departments in one organization, sync and transfer events. Check expiry and removal against current sync. One workspace suffices. |
| G2 | Check the governance panel under Access. Use decisions and decisions/export, and batch preview and commit under grants or knowledge. Quickstart defaults to no governance scope and disabled explorer and bulk modes. Supply scope, read and commit rights and a second administrator. |
| G3 | Comparison requires simulation. Reading alerts requires explorer access and scoped alerts. Delegation requires a non-admin with baseline permissions. Record comparison, alerts and delegation separately. |
| G4 | Emergency mode defaults off. A dedicated drill requires trusted step-up, execution and review services and independent requester, approver and reviewer identities. |
| G5 | G5a covers assistants and G5b covers applications. The demo supplies assistant scope for a published employee. Experience needs an enabled scoped application, eligible publication and both application and tab grants. |
| G6 | Supply scope, sealed day, complete status partition and query grant. Exercise a compliant date and a restricted date containing a group of three with corresponding day configurations. Check totals and breakdowns. |

## Authorization management · people, roles and pages

| ID | Actions in order | Pass criteria |
|---|---|---|
| A1 | M invites O, P and V in Members. Repeat one login name. Filter by name, platform role and enabled state and open details. | One identity per login. Details match filters and each account signs in with its assigned role. |
| A2 | Inspect the three platform roles and permissions. Create Returns Desk, assign only O, compare both member and role views, then rename it. | New role starts with zero resource rules. Both views agree. Renaming preserves assignment and platform role. |
| A3 | M opens resource permissions from O, a business role and a platform role. Check all four tabs, subject and state filters, details and three center shortcuts. Return and enter from P’s member details. | Remain in Default. Each entry selects its subject. Targets and versions are identifiable. Shortcuts open new tabs and preserve the original filters. P’s entry clears O’s personal filter. |
| A4 | Edit T’s profile and platform role, reset the local password and sign in with the replacement. Inspect and revoke that session. Sign in again, disable and re-enable T. | Changes persist. Old password and revoked session fail. Disabled T cannot sign in. Re-enabled T uses the current role. Other accounts still work. |
| A5 | Allow Knowledge page for the platform role and business role, deny O individually. Compare sidebar, global search, shortcut, bookmark and menu verification as O and P. Revoke O’s deny and refresh. | All O entry paths are blocked, P enters, and verification identifies the winning source. O regains entry after revoke. Page access alone gives V no admin actions. Admin retains the authorization recovery entry. |
| A6 | Grant a temporary member a menu rule with an end time. Refresh the same session before and after expiry, inspect history and revoke another active rule. When scheduled rules are available compare both sides of the start time. | Status, times and subject agree. Expired and revoked rules revert to remaining rules or page defaults and remain traceable. |

### Menu page permission checks

Open System Management → Authorization management → Resource authorization → Menu pages in Default. Use M, O, P, V and T plus a temporary admin for recovery. Record baseline decisions, existing grants and bookmarks. Platform-role grants affect all members of that role. Choose a page where the test allow cannot widen existing access. Run A5.2–A5.4 in sequence and reset other checks independently. After each change, the target account refreshes its own verification and opens the page.

Record these 12 checks under A3, A5, A6 and X5 within the existing 38 execution items. New checks start as not run. Capture account, page, subject, expected and actual sources, entry result and screenshot per row. Revoke only run-owned grants and recheck controls.

| Check | Business actions | Pass criteria |
|---|---|---|
| A3.1 | Search for Knowledge and an absent name. Clear the search, expand Resources and select Knowledge, Skills and Connectors in turn. Repeat with the narrow-screen selector. | Results match the name and clearing restores the tree. Groups cannot receive grants. Heading, rules and grant target agree with the selected page. |
| A3.2 | M tries saving without a subject, switches among member, platform role and business role, inspects choices and cancels. | Missing subject blocks save. Changing type clears the old choice. Disabled or unassigned members and retired roles are unavailable. Cancel preserves the rule count. |
| A5.1 | With no matches, O and P verify Knowledge, System Settings and Extensions. Compare M. | Where prerequisites hold, Knowledge defaults to allow. Settings and Extensions default to admin only. Verify default source and record existing explicit rules. |
| A5.2 | M allows Operators and Returns Desk on Knowledge and denies O personally. O and P refresh their own checks. M filters by O and opens verification. | O sees member denial and P sees platform-role allowance. M sees M’s own result. Operators can verify only themselves and cannot create or revoke rules. |
| A5.3 | Keep A5.2. O checks sidebar, global search, saved Knowledge list and detail links, new tab and browser Back. P opens the list. Separately deny Knowledge to a test admin to check center shortcuts. | O has no usable entry and direct links reveal no protected page content. P reaches the list. The denied admin loses the Knowledge shortcut and can still open authorization management to revoke that deny. |
| A5.4 | From A5.2 filter by subject and state and open details. Cancel then confirm revocation of O’s deny. Revoke the run’s platform allow last. | Cancel preserves denial. Confirmation yields both role sources for O. Removing platform allow leaves only business role for O and default for P. Revoked history remains visible without a second revoke. |
| A5.5 | On test accounts deny Connectors to the business role and then allow O personally. Revoke the role deny and retry. | Role denial wins despite the later personal allow. After withdrawal the member allow wins. P and O’s Knowledge and Skills access retain their baselines. |
| A5.6 | Allow V the Knowledge page. Try searching, opening and downloading the restricted K3 file and creating or publishing a library. Allow Connectors and try editing and publishing. | Page entry discloses no restricted content. V cannot perform admin changes. Removing page rules preserves underlying resource permissions. |
| A5.7 | M denies Authorization management and a second normally accessible page to a temporary admin individually. That admin refreshes, enters Authorization management and revokes both rules. | The recovery source permits Authorization management only. The second page is blocked until revoke. Other accounts remain unaffected. |
| A6.1 | Set a short Knowledge deny for T and record its deadline. Before and after it, refresh verification, reopen the bookmark and inspect rule state in the same session. | Deny before expiry, then apply remaining rules or default. History shows expired separately from revoked. Page and check agree. |
| A6.2 | Try a past deadline for T, then correct it to a future time and save. Refresh, filter by T and revoke the active record. | Past time is unavailable or rejected and creates no active access. The correction yields one effective rule. Revocation restores baseline. |
| X5.1 | Deny the normally available Skills page through a temporary business role containing only O. Remove O, restore O, then retire the role. O and P refresh verification and open the page each time. | O sees deny, allow, deny, allow, alternating between role denial and default allowance. P keeps default access. The retired role leaves the picker. |

## Knowledge Center · from file to published answer

| ID | Actions in order | Pass criteria |
|---|---|---|
| K1 | M creates a folder, uploads both files, repeats an identical upload, renames the folder, moves a file and checks search and references. | Names, location and size agree. Identical content is reused or flagged as duplicate. The same file remains findable after moving. |
| K2 | Create keyword library Returns Handbook. Import/link both files, choose chunk settings, inspect tasks, documents and working chunks. Publish, wait for indexing and record the version. | Both files finish parsing. The published version contains both markers and finds the shared term. Record parsing and searchable publication separately. |
| K3 | Enable protection in library permissions. Select it by name in resource authorization. Allow SEARCH for Returns Desk and deny SEARCH on the exception file. O and P search the same term. O attempts to open the standard source. | O gets only the standard excerpt. P gets no protected result. Without another READ grant O cannot open the source. |
| K4 | Allow library READ and deny exception READ. O opens, previews and downloads the standard source and retries the exception. Revoke the only library READ, reopen saved standard links, repeat search and restore READ. | Standard source changes from readable to unavailable while its search excerpt remains. Exception body and download stay unavailable. |
| K5 | Confirm both libraries linked to the standard file now have protection enabled. Allow O on the first path and deny the second. Open both sources. Allow both libraries, then deny document READ. | Initially only the first path opens. Document denial then closes both. Revoking it restores both permitted paths. |
| K6 | Check the unenrolled FAQ. In the vector demo use vector and hybrid search for the restricted marker with one result, then repeat as an unauthorized member. | FAQ keeps its baseline visibility. Authorized top result is the permitted 15-day policy without VECTOR-RESTRICTED. Unauthorized member gets no result. |
| K7 | Add a “21-day exchange” file to a separate library. Compare searches, working/published chunks, versions and tasks before and after publishing. Inspect the run date in Knowledge analytics. | New clause becomes searchable after successful publication. Version, source and task agree. Analytics includes this run’s searches alongside pre-existing traffic. |
| K8 | Copy the published unenrolled library from K7, unlink one file from the copy, inspect original and document references, then delete the dependency-free copy. Try deleting a referenced test file and empty and nonempty test folders. | Original library is unaffected and source file survives. Protected references or nonempty folders give a blocking reason. Eligible unused items can be cleaned up. |

## Connector Center · maintain the order enquiry capability

| ID | Actions in order | Pass criteria |
|---|---|---|
| C1 | M creates an order connector using the local mock service address (http://mock-business:8010 inside Quickstart). Add GET /orders with required text order_no. Save and locate by name, type and state. | Details retain connection settings, parameter and unpublished state. V cannot create, edit or publish. |
| C2 | Check parameters, then send actual lookups with PO20261110001, an unknown order and a missing required value. Maintain a test credential on a separate disposable connection, reopen settings and inspect its export. | Known order ID and status match the mock business record. Unknown order yields no record, missing input yields no success. Forms, records and exports do not disclose the secret. |
| C3 | Preview changes, publish the query, edit its description, compare draft changes with history and publish again. Inspect both releases, references and calls using name, status and time filters. | Both descriptions are distinguishable and the older snapshot remains. References identify actual consumers or are empty. Match a recorded runtime call to its outcome where available and record debug output separately. |
| C4 | Export definitions and preview/import them in a new test collection. Retry with an invalid definition. Copy a connector and rename the copy. Disable, enable, archive and restore test abilities and collection, checking catalog and debug access. | Preview shows eligible items or conflicts. Invalid input produces no publishable ability. Copy is independent. Disabled/archived items block debugging. Restored active items work. Only unpublished unreferenced samples are deletable. |

## Skill Center · from draft to employee release

| ID | Actions in order | Pass criteria |
|---|---|---|
| S1 | M creates a disposable Skill from a template or professional mode. Edit name, description, tags, inputs, required flags and dependencies. Save with duplicate parameter names, correct them, refresh and find it via catalog filters. | Validation identifies the invalid field. Corrected draft persists and matches the catalog. V cannot save or publish. |
| S2 | Create the supported ticket lookup draft from Skill verification and save it in the editor. Try a valid ticket ID and invalid input in the test workbench. Check release readiness, enter notes, publish and record the exact version. | Offline test checks the input contract without a live ticket lookup. Missing readiness items are identifiable. Current release and immutable snapshot are visible after publication. |
| S3 | Create and publish a direct ReAct employee with a chat model and the built-in ticket lookup tool. Select that employee and current reviewed Skill in resource verification. | Selector offers the current eligible release. Record employee, Skill, version, built-in tool and conversation owning the test ticket for X2. |
| S4 | Edit the same disposable draft in two windows and save sequentially. Inspect the conflict and reload. Publish a replacement, compare snapshots, then roll back from history with notes. | Second save cannot silently overwrite the first. Older snapshots survive. Rollback creates a new current release with recorded source and notes. |
| S5 | Import a supported sample package and an unsupported file. Filter by state, use available copy/delete actions on unused samples, and attempt deletion of a referenced sample. Exercise AI creation according to the capability shown. | Valid package creates an inspectable draft. Invalid file has a reason. Reference protection identifies dependencies. Enabled AI creation yields an editable draft. Unconfigured AI creation shows availability feedback. |

## Integrated shift, handover and isolation

| ID | Actions in order | Pass criteria |
|---|---|---|
| X1 | O asks the published employee about the spring return policy with knowledge tool invocation allowed. P asks the same question. Inspect sources and answers. If the custom employee lacks a model, separately use the seeded policy employee and its example prompt. | O receives the 14-day policy with allowed source/version. P gets no protected excerpt. Neither sees the exception marker. Record demo evidence separately from untested custom data. |
| X2 | Grant the role USE on the exact Skill version and INVOKE on built-in ticket lookup, with parent allowance if enrolled. O selects the S3 employee, supplies own ticket and conversation, then tries another out-of-scope ticket and an unknown ID. | Only the in-scope ticket returns its verified status. Neither other lookup discloses details. Record business not-found separately from authorization denial. |
| X3a | In shared Default confirm X2 works. M denies only O the built-in ticket tool, then revokes that deny. O retries the same ticket at each step and checks authorized Knowledge search from X1. | Ticket lookup succeeds, fails, then recovers. Knowledge search keeps working. No successful ticket call occurs during denial. |
| X3b | **Pending implementation (skip this round)** · Recreate X2 in an isolated instance’s Default. Confirm no other parent allow. Allow O the built-in parent and ticket tool, deny the tool, revoke that deny, then revoke the sole parent allow. Retry each time. | Expect success, denial, success and denial. The child allow remains active and parent enforcement persists. |
| X4 | Restore X2, withdraw Skill USE alone and retry. Restore it, replace the reviewed release and test old and current-version grants. Then restore X1, revoke the only KB SEARCH and ask for the prior policy in the same chat. | Missing Skill or obsolete grants prevent a successful ticket call. Current release works with all prerequisites. The next answer omits withdrawn content. Previously delivered text can remain visible. |
| X5 | Restore X1 and X2. Ensure only the business role confers the tested access on O. P has the same platform role without membership. Remove O, reassign O, then retire the business role. Both retry Knowledge, Skill and menus in their original sessions after each step. | O loses, regains and loses role-derived access. Menus follow remaining rules or defaults. P retains baseline access. Both platform roles stay unchanged. |

## Extended regression for provisioned business entry points

| ID | Actions in order | Pass criteria |
|---|---|---|
| G1 | [#243](https://github.com/GroundedCoreAI/nexusdesk/issues/243) **Pending implementation (skip this round)** · With a provisioned directory place O and P in separate departments of one organization. Grant only O’s department, switch to organization access, transfer O out of the authorized department and remove organization access. Retry in the original session. | First only O, then both can see the document. Losing all applicable memberships removes access. Repeated old sync does not reinstate revoked access. |
| G2 | **Pending implementation (skip this round)** · In governance find X2/X4 decisions, filter by correlation in Default, export, and preview two changes without committing. Have a second admin alter the store, attempt the stale confirmation, then preview afresh and commit. | Decisions match actual outcomes. Export omits content and credentials. Preview has no effect, stale batch leaves no partial changes, and the new batch applies both changes once. |
| G3a | [#244](https://github.com/GroundedCoreAI/nexusdesk/issues/244) **Pending implementation (skip this round)** · Compare O’s ticket tool policy in Default before and after a grant, then compare one revision with itself. | The change is explainable, self-comparison is identical and simulation makes no ticket call. |
| G3b | [#245](https://github.com/GroundedCoreAI/nexusdesk/issues/245) **Pending implementation (skip this round)** · Generate repeated denials of the same kind within one alert window. Inspect the trigger and refresh. | Matching alerts coalesce within the window. Refresh creates no duplicate and correlation remains traceable. |
| G3c | [#246](https://github.com/GroundedCoreAI/nexusdesk/issues/246) **Pending implementation (skip this round)** · Have non-admin T with baseline rights preview a Knowledge batch. M delegates preview and commit. T previews again and commits. Withdraw both delegations and retry preview. | T is denied, succeeds, then is denied. Only the intended committed changes take effect. Withdrawal blocks new changes. |
| G4 | [#247](https://github.com/GroundedCoreAI/nexusdesk/issues/247) **Pending implementation (skip this round)** · In a provisioned emergency drill request one exact action and target, try self-approval, independent approval, one use, reuse and independent review. Separately try expiry and revoke. | Self-approval fails. Independent approval permits one exact use. Expiry or revocation prevents use. Review and audit link to the same request. |
| G5a | As O and V discover and select a published assistant in Default. O starts a conversation. Replace a run-owned assistant release and retry the old version. | O can use the permitted current release. V and obsolete releases cannot initiate protected execution. |
| G5b | [#248](https://github.com/GroundedCoreAI/nexusdesk/issues/248) **Pending implementation (skip this round)** · Grant O current application and Experience tab access, open and bookmark the page. Withdraw tab access and retry. Replace the application release and check the old bookmark and new grants. | Withdrawal hides the entry and blocks old reads. The replacement opens once both current grants apply. |
| G6 | [#249](https://github.com/GroundedCoreAI/nexusdesk/issues/249) **Pending implementation (skip this round)** · Reconcile a sealed daily report with each populated group at least five. Compare total with the sum. On another date with groups of five and three request total and breakdown, then revoke query access and repeat. | Eligible day reconciles. Neither shape discloses counts on the small-group day. Withdrawal blocks subsequent reads. |

## Results, defects and closeout

Retain 34 parent IDs and report by execution item. List deferred items separately, outside the pass-rate denominator and acceptance gates, with no pass or fail credit. Assess X3 on X3a and G5 on G5a. Defer all of G3. Retest deferred items once their prerequisites are met. Missing tester-created fixtures count as not run.

Copy a row per trial. Use Not run / Pass / Partial pass / Fail / Environment blocked / Pending implementation (skip this round). Split a row when its steps differ in outcome. For temporary environment failures on in-scope items, identify the prerequisite, owner and retest condition. Knowledge application/review demo pages can evidence navigation only.

| Case/run | Account/scope | Object/release/conversation | Initial state/action | Expected/actual value | Status | Evidence | Defect/retest |
|---|---|---|---|---|---|---|---|
| X2 / ____ | O / ____ | ____ | Own ticket lookup | Status ____ / ____ | Not run | ____ | ____ |

Classify cross-tenant disclosure or data loss as P0. Unauthorized disclosure, ineffective withdrawal, wrong ticket or published content, and blocked core maintenance are P1. After repair repeat the affected step and adjacent flow with original and control accounts. Core acceptance requires passing all in-scope A/K/C/S/X cases (X3a only for X3), no open P0/P1 and reconciled test data and permissions. Report conditional coverage separately and leave blocked scope unverified. Record an owner and date for P2/P3 and one acceptance owner’s conclusion.

Reconcile the ledger in reverse order. Revoke new grants and delegations, remove assignments, disable test identities and release test references. Archive published items where supported and remove eligible run-owned drafts and empty folders. Preserve audit and intentional parent enrollment. Record persistent release/enrollment history. Repeat baseline FAQ and ticket reads as an existing account and check original objects, grants and values. Redact temporary passwords, secrets and unrelated identities from evidence.

## Coverage references

A, K, C, S and X map to [console lifecycle](phase-5-console-lifecycle/02-requirements.md) and [resource navigation](phase-6-resource-navigation/02-requirements.md). Menu, parent and child decisions follow the [page access architecture](../../architecture/authorization/console-page-access.md). X and G trace to [authorization requirements](README.md). Seed data is described in the [Knowledge runtime example](phase-2b-knowledge-runtime/quickstart-demo.md).

Working-tree entry points include [authorization management](../../../frontend/src/features/authorization-governance/AuthorizationManagement.tsx), [Knowledge](../../../frontend/src/features/knowledge/KnowledgeLibraryDetail.tsx), [Skills](../../../frontend/src/features/skills/SkillDetailPage.tsx), [connectors](../../../frontend/src/features/tools/ToolsPage.tsx) and the [mock order contract](../../../backend/examples/mock_business/README.md).
