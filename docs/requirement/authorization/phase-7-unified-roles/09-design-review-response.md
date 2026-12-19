# Phase 7 · Response to the unified role design review

> 2026-12-18 · The new revision removes the stored account role and the two compatibility views. A compatibility label is computed for API clients. Authorization uses live membership rows. A clean rollback requires the original custom scopes and representable built-in coverage.

> Created 2026-12-15 · Revised 2026-12-16 · [Adopted decisions](08-design-review.md) · [Technical design](03-technical-design.md) · Baseline `9a424f2`.

## 1. Recommendation

Retain the three built-ins and one UUID directory. Fix each built-in's action set by product version, limit inheritance to named operations and treat workspace data access as a separate decision. P1, P2 and P4 were adopted together. They define what a role contributes, where it applies and which objects a member may access.

| Item | Choice | Consequence | Design impact |
|---|---|---|---|
| P1 | A | Same baseline in every tenant. Extra actions require a separate role. | R1, §§2–3, 5 |
| P2 | B | Start with management metadata only. No inherited access to business content. | R2, §§2, 4 |
| P3 | A | Preview losses and require confirmation before saving a reduction. | R4, §§4–5 |
| P4 | B | Tenant administration creates no resource grants. Preserve legitimate existing access explicitly. | R2–R3, §§4, 7.6 |
| P5 | A for this release | Preserve review of the creator's own tasks. Keep the review action separate for custom jobs. | §7.4 |

## 2. Response to each decision

### P1 · Fixed built-in actions

Accept A. In [permissions.py](../../../../backend/src/agent_platform/core_platform/platform_services/identity/permissions.py) the three baselines already have one source. Represent them as product-owned, versioned definitions keyed by built-in code and action. The tenant role UUID points to that definition. Only custom actions are editable via role_actions. Reject built-in action writes on the server as well as in the editor. Update a baseline only through a reviewed release with a permission diff.

Viewer contributes read actions only. With Viewer plus Knowledge Editor, editing comes from Knowledge Editor. Display both the source and the member's effective write capability. If the business needs a hard read-only ceiling, that would be a separate constraint. Scoped menu and resource rules cannot create a missing action.

### P2 · Inheritance and delegation

Accept B with a narrow initial list. Add independent inheritable and delegable flags, both default false, to the resolved action definition. Store them in the product catalog for built-ins and on role_actions for custom definitions. A registry constraint prevents a custom binding from making an ineligible action inheritable. Delegation permits an authorized actor to transfer specific rights. Inheritance determines which actions apply in a child workspace. Neither implies the other.

| Classification | Initial rule |
|---|---|
| Tenant management | Tenant membership and an explicit tenant action are required for member administration, settings changes and role definition management. Workspace selection cannot confer these rights. |
| Inheritable workspace metadata | Only workspace name/ID and permission catalog metadata, proposed as workspace.metadata.read and authorization.catalog.read. Exclude member lists, counts, policy details and content. |
| Explicit workspace access | Require local assignment for conversation, ticket, knowledge, task, approval, export, credential and business write actions. A read suffix alone never qualifies. |

Bootstrap gives tenant Admin the ability to configure a workspace and assign its initial manager without reading its business data. Require a separately authorized recipient for new business access. A sole administrator cannot bypass the self-escalation check by creating a role and assigning it to themselves. Provide a clear setup path to assign the first business user.

### P3 · Adding a role may remove access

Accept A. [Knowledge ACL](../../../../backend/src/agent_platform/business_capabilities/knowledge/acl.py) already evaluates multiple matching subjects. [Menu decisions](../../../../backend/src/agent_platform/core_platform/authorization/menu_access.py) also prioritize deny after eligibility and protected recovery. Preserve this behavior within the same scope, target, version, action and effective time. Do not prioritize by role origin. Protect the final management path by rejecting a lockout before commit.

> Adding “Temporary restriction” will remove read access to Library X in W1. The deny overrides the allow from “Knowledge Editor”. Library Y is unchanged.

Return losses, gains, winning sources, scope, revision and a server-issued preview digest. Require explicit confirmation bound to the actor, intended change and preview for losses. Recompute on commit. If membership, rules or time transitions change the result, reject the stale confirmation with 409 and require a fresh preview. Acknowledgment cannot override authorization. Removing a deny also requires delegation checks.

### P4 · Resource access and upgrades

Accept B. Tenant membership alone never matches a workspace role grant. A local role membership, required action and applicable resource policy must all qualify. Direct user and organization rules remain subject to the same action prerequisite. A new workspace starts without automatic resource grants. Existing scope-specific grants retain their targets and effects.

One correction to the publishing example matters. [AclAction](../../../../backend/src/agent_platform/business_capabilities/knowledge/acl.py) covers READ and SEARCH. [Library publication](../../../../backend/src/agent_platform/business_capabilities/knowledge/routes.py) currently takes Admin. The current system cannot express a library-specific PUBLISH allow through this ACL. Use READ on an enrolled library to verify the existing double check. If publication must be library-specific, introduce an explicit publish policy and data migration before exposing it. Never infer publish from read or silently enable it on missing policy.

For both upgrade paths export separate comparisons for actions and final object decisions, including denials. Match principal, tenant, business, workspace, target, operation, version and time. Recreate explicit local memberships only where old access is evidenced and the full decision set is equivalent. If assigning local Admin would expand access, choose a narrower migration role or stop. Separately identify old implicit privileges that cannot be reproduced, including publication. Require owner disposition for each difference before switching. Never populate every workspace by default.

### P5 · Team task review

Recommend A for this release and keep team_task.review independent from submit and control. This differs from the review preference because the existing operation is creator-bound. [The control endpoint](../../../../backend/src/agent_platform/applications/platform_runtime/api/routes.py#L1051) passes user.actor. [get_task](../../../../backend/src/agent_platform/business_capabilities/agent_config/teams.py#L469) filters by created_by and [record_decision](../../../../backend/src/agent_platform/business_capabilities/agent_config/teams.py#L593) applies the same condition on update. Removing review from Operator alone could leave open work without an eligible reviewer.

For 0107 preserve approve, accept and return on eligible own tasks for existing Admin and Operator access. Preserve task state checks, ownership and audit identity. Do not grant review to Viewer or custom roles by default. Record the 0101 feature delta separately. This choice does not implement independent review of other people's work.

If independent review is mandatory now, adopt B instead as a workflow change. Add explicit reviewer assignment within the workspace, reviewer-only access to assigned work, distinct creator and reviewer identities, and a self-review prohibition. Migrate open tasks to named eligible reviewers before removing old review access. Preserve past decisions. Block cutover for unassigned work. Do not simply remove the ownership predicate.

## 3. Implementation observations

| Item | Disposition |
|---|---|
| 1 | Apply the same before/after expansion check to role removal, deny removal, inheritance and delegation changes. Reject an unprovable subset. |
| 2 | Resolve both independent flags, as detailed in P2. Neither defaults to true. |
| 3 | Commit retirement, membership visibility, action and policy revision changes, knowledge revision and audit in one transaction. All readers exclude retired roles in the same snapshot. |
| 4 | Limit recovery sessions to one restoration operation. Reject all ordinary routes, revoke after use and require normal sign-in. |
| 5 | The release owner records closure of the rollback window after reconciliation, completed rollback rehearsal, verified backup and retirement of all old readers and workers. Only then ship 0110 in a separate release. Keep it out of the first release migration graph because Quickstart automatically upgrades to head. |

## 4. Decision status and console response

The adopted package **A / B / A / B / A** is reflected in R1–R4 and the migration mapping. The owner selected four integrated views preserving these semantics on 2026-12-16. The [interaction design](10-console-design.md) is finalized. No execution or acceptance is claimed.

| Reference | Design response | Evidence planned |
|---|---|---|
| 1 · Roles | Protect built-ins, preserve hidden actions and expose menu prerequisites inside Resources. | A8 |
| 2 · Members | Replace inline deletion with staged changes and show losses per person. | A7 |
| 3 · Audit | Separate committed changes from recorded requests. Suppress incomplete aggregates. | A9 |
| 4 · Organization | Manage local departments and keep synced records read-only, distinguish direct membership from ACL proof and label overlapping roles. | A6, A11 |
| Shared navigation | Synchronize sidebar and tabs. Keep existing resource and verification links available under capability checks. | A10 |

## 5. Final console decisions · 2026-12-16

D1-B local maintenance, D2-A explicit batches, D3-A explanatory scope, D4-B linked navigation and D5-A read-only history. These decisions supersede the initial read-only organization and single-entry proposals. See [implementation contracts](03-technical-design.md) section 5.4.
