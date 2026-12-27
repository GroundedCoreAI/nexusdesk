# Phase 7 · One role directory — Technical design

> Role model finalized · Created 2026-12-15 · [Requirements](02-requirements.md) FR-1–12 · integration `9a424f2`.
> Synced with the [review response](09-design-review-response.md) and [decisions](08-design-review.md): package A / B / A / B / A.

> Revised 2026-12-16 · [Four-view console](10-console-design.md) finalized. Sections 5.1–5.4 extend the proposed contracts and 0108.

## Current implementation · 0111_scoped_assignments · 2026-12-18

A UUID identifies a reusable tenant definition in `roles`. Protected codes derive the builtin flag. Active custom names are case-insensitively unique per tenant. Definitions have no workspace columns. The account role column is gone. Existing clients receive a computed projected_role label. Authorization resolves live memberships and actions. Policies reference ROLE UUIDs.

| Object | Enforcement |
|---|---|
| role_memberships | Unique by role, member, business and workspace. Only admin uses the paired wildcard. Viewer, operator and custom assignments require a real workspace. |
| role_actions | Unique by role, action, business and workspace. Product code supplies fixed built-in actions. The registry independently identifies assignable and delegable operations. |
| workspace_roles / effective_role_memberships | The first exposes the tenant catalog. The second resolves active assignments in context. Catalog visibility grants no access. |
| Preview and commit | Recheck directory freshness, revision, members, actions, matching rules, five-minute digest and idempotency key. Reauthorize mutations and revoke affected sessions. Directory evidence supports explicit selection and real policy subjects. |
| Recovery | Account updates, assignments and recovery share a tenant transaction lock. Removing the bootstrap administrator requires another reachable administrator. Offline recover_local_admin is restricted to complete lockout. |

The upgrade materializes historical viewer and operator access in each then-existing workspace of their tenant. Custom bindings retain their original scope. Future workspaces receive none of those assignments. Missing legacy scopes or duplicate active custom names abort upgrade for reconciliation. role_cutover_scopes records original coordinates for rollback only. New cross-scope bindings or unrepresentable roles block downgrade. The original target and illustrative SQL follow. Migration 0111 defines the installed schema. See [acceptance evidence](07-acceptance-report.md).

Three configured token classes and two staff credential classes resolve through separate allowlists in machine_profiles. Unknown classes have no actions. Human membership edits leave these profiles unchanged. Session-only operations still check the authenticated human source. The workspace client uses runtime.run for chat and team.task.manage for dispatch from the scoped /me permissions array.

## 1. Model

```mermaid
flowchart TD
 U["Member"] --> M["Membership · role UUID + scope"]
 R["Role directory · Admin / Operator / Viewer / custom"] --> M
 M --> E["Authorization decision"]
 F["Role actions"] --> E
 P["Menu and resource rules"] --> E
 E --> A["Effective access and sources"]
```

Every role has a UUID in a tenant-owned directory. Origin controls editing protections only. All humans get authority from membership rows. No role name, account field or creation identity grants runtime privileges. Both clients consume the same decisions. Each workspace can reuse a role with its own assignments and policies.

| Decision (finalized) | Behavior |
|---|---|
| R1 | Three protected definitions per tenant. Built-in action sets are fixed by product version and identical across tenants; UI and server both reject edits to built-in actions. `role_actions` edits custom actions only. Any combination of built-ins and custom roles is valid; warn when selected actions overlap. A built-in contributes only its fixed actions, with extra capability attributed to the added role. If built-ins must be mutually exclusive, raise a new decision for review. |
| R2 | Roles have tenant ownership. Memberships and permission bindings carry scope. Tenant grants require an explicit tenant action. Action definitions carry independent `inheritable` and `delegable` flags, both defaulting to false and never implying each other. A tenant assignment inherits only registry-approved metadata actions and never grants workspace business resources automatically. |
| R3 | Keep the Admin role after installation. Bootstrap ends after the first assignment. No permanent privilege attaches to the first account. |
| R4 | Retain deny-precedence within the same scope, target, version, operation and effective time, independent of role origin. Preview winning rules and lost access before save; require explicit confirmation when access is lost. |

## 2. Data model

Proposed Alembic revisions under `backend/migrations/versions/` follow `0107_workspace_delivery`. Recheck the head before implementation. 0108_role_directory creates tables, 0109_role_subjects migrates references and 0110_role_cleanup removes old readers' storage after the rollback window. These identifiers remain unreserved.

```sql
CREATE TABLE roles (
  id uuid PRIMARY KEY,
  tenant_id text NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  builtin boolean NOT NULL DEFAULT false,
  revision bigint NOT NULL DEFAULT 1,
  retired_at timestamptz,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, code),
  CHECK (builtin = (code IN ('admin','operator','viewer'))),
  CHECK (NOT builtin OR retired_at IS NULL)
);

CREATE TABLE role_scopes (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  PRIMARY KEY (tenant_id, business_id, workspace_id),
  CHECK ((business_id = '*') = (workspace_id = '*'))
);

CREATE TABLE role_memberships (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  user_id uuid NOT NULL, role_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, business_id, workspace_id, user_id, role_id),
  FOREIGN KEY (tenant_id, role_id) REFERENCES roles(tenant_id, id),
  FOREIGN KEY (tenant_id, user_id) REFERENCES enterprise_users(tenant_id, id),
  FOREIGN KEY (tenant_id, business_id, workspace_id) REFERENCES role_scopes
);

CREATE TABLE role_actions (
  tenant_id text NOT NULL, business_id text NOT NULL, workspace_id text NOT NULL,
  role_id uuid NOT NULL, action_code text NOT NULL,
  inheritable boolean NOT NULL DEFAULT false,
  delegable boolean NOT NULL DEFAULT false,
  PRIMARY KEY (tenant_id, business_id, workspace_id, role_id, action_code),
  FOREIGN KEY (tenant_id, role_id) REFERENCES roles(tenant_id, id),
  FOREIGN KEY (tenant_id, business_id, workspace_id) REFERENCES role_scopes
);
```

- `inheritable` decides whether a tenant-assigned action takes effect in workspaces; `delegable` decides whether it can be granted to others. They are independent, both default false. Built-in actions carry their `inheritable`/`delegable` flags in the versioned product catalog; custom actions live in `role_actions` and cannot exceed the registry. The registry adds `workspace.metadata.read` and `authorization.catalog.read` as inheritable actions.

- Before creating membership FKs, ensure a unique key on enterprise_users(tenant_id,id). Index memberships by role and scope. Keep an audit trail for removed assignments. Validate action codes and allowed scopes against the server registry.
- Reserve (tenant, '*', '*') for tenant assignments. Reject partial wildcards, blanks and wildcard names in real workspaces. Validate exact scopes against tenant_workspaces in the same transaction and retire their bindings on deletion. Never expand a wildcard into another tenant.
- A membership joins actions on the same role and scope. A tenant assignment supplies tenant operations and `inheritable` metadata actions; a local membership cannot activate tenant actions, and local actions cannot activate tenant operations. Seed workspace baselines from the registry when a workspace is created. New actions default to unassigned until reviewed and never inherit from a `read` suffix. First-cut classification:
  - Tenant administration: member management, settings changes and tenant role-definition management require a tenant assignment plus the matching tenant action; selecting a workspace cannot grant them.
  - Inheritable metadata: workspace name/ID and the permission catalog only (`workspace.metadata.read`, `authorization.catalog.read`); member lists, counts, rule details and business content are excluded.
  - Explicit workspace grants: sessions, tickets, knowledge, team tasks, approvals, exports, workspace credentials and business writes require local assignment.
- After bootstrap the tenant Admin can configure workspaces and appoint the first workspace manager without reading business data; new business access goes to a separate eligible recipient.
- Store one ROLE subject with a UUID in resource_grants and knowledge_acl_bindings. Validate tenant ownership and canonical UUID on writes. Keep USER and other non-role subjects intact. Scope resource rules to real workspaces. The 0085 composite FK requires a knowledge_acl_revisions row per real scope. Tenant actions live in role_actions, so no synthetic knowledge revision or wildcard knowledge grant is needed.

## 3. Initialization, administration and recovery

1. Under a per-tenant lock, register actions, create three unique definitions, load reviewed baseline actions and assign the initial user to Admin at tenant scope. Mark bootstrap complete in the same transaction. A retry checks the marker and never restores an intentionally revoked assignment. No example users or job templates.
2. Tenant Admin carries initial management actions. Operator starts with the current operational baseline and Viewer with read access. Protect names, codes and baseline actions for all three. Acting as a manager requires the corresponding action and scope. A local manager can edit local bindings only. Shared definition changes require tenant authority and an impact preview across all affected scopes.
3. For every mutation compute the affected principals and before/after access. Require each increase, including role removal, a removed deny, or an `inheritable`/`delegable` flag change, to fit the actor's delegable actions, targets and scope. Reject increases to the actor through direct or shared assignments; the sole Admin cannot bypass self-escalation checks by creating a role and assigning it to self. If the change cannot be proven a subset of granted authority, reject. Lock and recheck the last enabled tenant recovery-capable manager before committing, including SSO and concurrent disable paths.
4. Emergency flow requires separate authentication of a protected local emergency credential and a recovery-only session. That session permits exactly one restoration operation, rejects all ordinary routes, and is revoked immediately afterwards with normal sign-in required. Permit only restoration of a tenant Admin assignment to a verified eligible account. Audit the attempt. An emergency flag alone never grants everyday access. Preserve the enabled emergency account when its ordinary assignment changes.

## 4. Effective access

Resolve enabled identity, trusted tenant and current scope on every request. Local and SSO login accept a live assignment without an account role string. An authorized manager can assign a pending member by enabled tenant identity alone. Before workspace selection expose only eligible scopes. Keep embedded application checks separate.

| Step | Decision |
|---|---|
| 1 | Collect active role UUIDs applicable to this scope. Union eligible action codes. Missing required action denies immediately. |
| 2 | For a menu, check prerequisites, then matching denies, allows and registered defaults. Preserve recovery access for authorized managers. A visible menu never grants an API action. |
| 3 | For a protected resource use active rules for the exact tenant, business, workspace, target, version, operation and time. A matching deny from any applicable subject defeats an allow for that decision. Preserve enrollment and document checks. |
| 4 | Return outcome, scope, contributing roles, winning rule and revision to authorized reviewers. Example: A allows X and B denies X. X is denied, Y remains independent. Removing B triggers a fresh evaluation. Deny precedence is independent of role origin. |

Loss confirmation: preview returns lost and gained access, decisive source, scope, revision and a server-generated preview digest. When access is lost, require explicit confirmation bound to the actor, proposed change and preview result. Recompute on commit; if members, rules or validity changed the outcome, return 409 and require a fresh preview. Confirmation never bypasses authorization. A gain from removing a deny still requires delegation checks. Block commit if the change would cut off the last management path.

> Resource examples are limited to knowledge READ/SEARCH: `AclAction` supports only `READ` and `SEARCH`, knowledge publish routes currently depend on Admin, and existing knowledge ACL cannot express per-library PUBLISH. Dual-check examples use READ on an enrolled KB. Per-library publish control requires a new publish policy and migration first; never interpret read access as publish or allow when no policy exists.

Retirement locks the role, sets retired_at, advances role, tenant and affected knowledge revisions and writes audit atomically. All membership, action, menu and resource reads filter inactive roles in the same snapshot. Cache by scope, subject and revision, with expiry bounded by the next rule transition. Revalidate before resumed actions and side effects. Reject stale or unverifiable bindings.

## 5. Console and API

One directory shows name, origin, scope, members and status. The member picker accepts multiple UUIDs without a second category selector. Show scope and effective changes, including lost access from denies, before save. Preserve hidden selections during search and ignore stale workspace responses.

| Proposed route under /authorization | Contract |
|---|---|
| GET /roles, POST /roles, PATCH /roles/{id} | List scoped descriptors, create an empty custom definition or change name/status. Return capabilities and revision. |
| PUT /roles/{id}/actions | Replace action bindings in one verified scope with expected revision. Empty set clears that scope only. |
| PATCH /members/{id}/roles | Submit explicit add/remove UUIDs, scope and expected revision. Reject overlapping lists. Use the same service for invitations and SSO updates. |
| POST /roles/preview | Evaluate a proposed change without writing; return lost/gained access and a server-generated preview digest. Require explicit confirmation when access is lost, bound to actor, proposed change and preview result. Recheck on save; return 409 and require a fresh preview when the result differs. |

401 invalid session, 403 unauthorized change, 404 inaccessible object, 409 stale revision or last-manager conflict, 422 invalid scope or payload. Never accept client-provided tenant ownership. Audit actor, affected subject, scope, delta and outcome without credential material.

### 5.1 Navigation and compatibility · FR-11

The baseline at 89105d1 has three admin tabs in AuthorizationManagement.tsx. Other users enter WorkspaceAuthorization directly. App.tsx also mounts GovernancePanel on /access. Keep that route and its other controls. Reuse the decision browser there and in Audit. Leave grant and knowledge governance batches on their existing preview/commit contracts.

Update frontend/src/app/{App.tsx,ConsoleSidebar.tsx,hashRouter.ts} and features/authorization-governance/AuthorizationManagement.tsx. Keep #/workspace-authorization as the root. Resolve server capabilities before rendering. Default to Members when allowed, then the first permitted tab in display order. The scope selector distinguishes tenant from business/workspace. Require an exact workspace for synchronized directory binding, resource rules and decisions.

| Input | Resolution |
|---|---|
| section=organization / members / roles / audit | Use node plus namespace, member UUID, role UUID or audit stream respectively. Old /members and /roles retain query context. Map tab=platform and tab=business to the unified list. |
| section=resources, /authorization-check or view=verify | Open a full-width secondary view using WorkspaceAuthorization, WorkspaceRulePanel and AuthorizationCheck. Preserve resource, member or role filters. Verification wins over editing. Retain a direct header entry for eligible users even without directory rights. |
| platform=code | Resolve via the tenant migration map, then open menu rules for that UUID. Reject conflicting, ambiguous or unauthorized identifiers. Never drop a failed filter to show everything. |

Keep filters, cursor stack, scroll and focus in memory per identity and scope. Keep PII, drafts and preview tokens out of URLs. Guard dirty navigation, cancel old requests and discard late replies by scope and generation. Clear all related state on scope/session change. A forbidden deep link has a safe return, no automatic write or fallback to default. A resource-only principal enters the secondary view directly. No capability means access denied.

### 5.2 Proposed console queries under /authorization · FR-7–10

Extend applications/customer_service/authorization_console_routes.py and frontend/src/shared/api/workspaceAuthorization.ts. The server derives tenant and business from trusted context, verifies requested scope and checks each operation independently. Return only authorized fields. Omit forbidden counts even when zero. Use opaque cursors bound to scope, applied filters and snapshot. An expired snapshot restarts the query with notice.

| GET | Contract |
|---|---|
| /console/capabilities | Return permitted sections and operations for current scope. Require roster visibility for people and an authorized binding only for synced sources. Membership writes require scoped delegation. Audit changes require explicit audit read. Decision read/export use governance capabilities independently. |
| /directory/nodes | Return source status, observed time, revision and authorized nodes with namespace, id, parent_id, safe label and direct count. Use 0086 directory_sources/nodes/memberships through identity/directory.py. Use an approved external ID or masked identifier if no label exists. |
| /console/members and /console/members/{id} | Filter by q, namespace/node, role UUID, enabled and assignment state. Return identity, assignment revision, scoped roles and permitted detail links. Join active direct memberships only, excluding removed and expired rows. Keep pending identities discoverable for first assignment. |
| /roles/{id} | Include scoped action registry, protected keys, revision, summary and member filter. Require full editable set before PUT. Preserve hidden actions and both flags. Use simulation.py for a concrete member check. |
| /audit/changes and /audit/changes/{id} | Filter by [from,to) in UTC, category, actor, target or affected member. Order by created_at then id descending. Return items, next cursor and optional aggregate over the same authorized snapshot. Reauthorize detail independently. |

Use audit_records (0002, 0050) via persistence/store.py with an explicit action allowlist. For new writes persist verified scope kind and IDs, one category, affected IDs, sanitized delta, outcome and correlation where available in details. Never rely on the helper’s default workspace for tenant events. Exclude legacy events without provable scope, label incomplete coverage and suppress misleading totals. Never expose raw details, IPs or credentials. Keep /authorization/governance/decisions and its export independent via authorizationGovernance.ts. Reuse audit storage. Local department storage is defined in 5.4.

### 5.3 Atomic assignments · FR-8

1. POST /roles/preview accepts one verified scope, sorted unique member IDs with expected revisions, disjoint add/remove UUIDs and optional directory source/node/revision. Check every member and source freshness. Return gains, losses, unchanged items, expiry and actor-bound digest. An empty delta cannot commit.
2. POST /members/roles/batch carries the same input, digest, explicit loss confirmation and Idempotency-Key. Follow the directory source → tenant revision lock order in knowledge/acl_directory.py, then lock affected roles and members in UUID order. Recheck current membership, freshness, delegation, self-expansion, last administrator and effective diff. Any conflict rolls back the batch. A 409 requires re-preview. A 403 clears inaccessible details.
3. Commit explicit deltas, revision bumps, session invalidation, one audit event and replay receipt together. Add role_change_receipts in proposed 0108 keyed by tenant, scope, actor and request key with payload hash and event ID. Recheck access before returning the same receipt on retries. Reject key reuse with changed payload. On timeout retry only with the same key. Preserve receipt history through the rollback window.

### 5.4 Local departments and linked navigation · D1–D5

**Routing.** Derive sidebar children and tabs from one capability-filtered section registry in frontend/src/app. ConsoleSidebar.tsx and AuthorizationManagement.tsx consume the same active section and guarded navigate function. Preserve the existing workspace-authorization menu prerequisite. Secondary resource views retain the authorized originating section, or highlight only the parent on direct entry. A verifier without tab rights gets a direct parent link. No second selection state or duplicate history push.

**Ownership.** Extend proposed 0108_role_directory with local_departments (tenant_id, id, parent_id, name, normalized_name, lead_user_id, revision, retired_at) and local_department_members (tenant_id, department_id, user_id). Use tenant-qualified primary and foreign keys, including enterprise_users. Enforce unique active sibling names after trimming and case folding, including roots. Use a deferred composite reference from lead to direct membership. Do not backfill local rows from 0086. Block downgrade with retained local rows until a lossless restore is proven.

**API.** Add local_departments.py beside core_platform/platform_services/identity/directory.py. Mount under /authorization in authorization_console_routes.py. GET /directory/nodes separates local and synced results by source kind, namespace and UUID. Local data belongs to the tenant. Only expose the authorized roster projection in a workspace. Tenant management requires a tenant assignment and the proposed directory.local.manage action for tenant administrators. Neither a lead nor a delegated workspace manager gains this action by title.

| Proposed endpoint | Contract |
|---|---|
| POST /local-departments | Validate name and optional active parent. Create an empty department and return ID and revision. |
| PATCH /local-departments/{id} | Change name, parent or nullable lead, or retire an empty node. Reject cycles, inactive parents, invalid leads and retirement with active children, members or a lead. |
| POST /local-departments/{id}/members | Add, remove or transfer explicit tenant user IDs. Transfer requires an active destination and source membership. Preserve other memberships and reject duplicate destination links. |

**Transaction.** Preview the same payload with preview=true. Require the actor-bound digest, expected tenant directory revision and idempotency key on commit. Serialize tenant mutations on the tenant authorization revision row, recheck the graph, source type and all user IDs, then update links, revisions, audit and receipt atomically. Reject foreign or invisible IDs with 404, forbidden synced writes with 403, stale edits or dependencies with 409 and invalid input with 422. Return sanitized before/after paths and affected counts. Record one tenant event in the organization/member category. No audit replay endpoint.

**Authorization boundary.** Local membership and leadership are roster metadata only. Local IDs never enter 0086 sync, reporting or knowledge ACL proof. Moving a local member leaves explicit roles and object decisions intact. A separate upstream membership update can still change an existing ACL decision through the existing proof path. For role batches originating locally validate the local revision and direct links under the tenant lock instead of requiring a sync cursor. For synced batches retain 5.3 lock order and freshness checks. Neither source grants future members a role. Data scope remains explanatory.

## 6. Integration map

Paths below are relative to backend/src/agent_platform unless specified. Inventory each route's required action before switching. Unknown requirements fail closed.

| Files | Responsibility |
|---|---|
| deploy/container/bootstrap.py, core_platform/platform_services/identity/{local_admin,access,permissions}.py | Bootstrap marker, live human resolution, separate machine profiles. |
| core_platform/platform_services/access_control/{routes,service}.py, business_capabilities/open_platform/{enterprise,routes}.py | Shared membership service, pending users, SSO and session refresh. |
| core_platform/authorization/{repository,business_roles,menu_access,bindings,simulation}.py | Replace string matching with scoped UUIDs. Share decisions with simulation and workers. |
| applications/customer_service/{authorization_console_routes,menu_routes,menu_registry,customer_routes,metric_routes,runtime_routes}.py | Directory, menu prerequisites, customer reads, conversation writes, metric and runtime resource checks. |
| business_capabilities/{knowledge,memory,approval,customer_service/service_apps}/routes.py and knowledge/{acl,acl_reads,acl_repository}.py | Map knowledge read/edit/publish, memory read, approval actions and application access. Preserve ownership and ACL checks. |
| applications/platform_runtime/api/{routes,system_settings,execution_credentials}.py | Check task actions individually. Separate general preference reads from settings changes and credential administration. |
| core_platform/platform_services/model_gateway/{routes,management_routes}.py, monitoring/routes.py, core_platform/tool_gateway/routes.py | Separate model management, observability and tool execution from resource authorization. |
| frontend/src/features/{access-control,authorization-governance}, frontend-workspace/src/main.tsx | One picker, shared effective access, localized labels. Remove fixed role comparisons and separate matrix. |

## 7. Migration, verification and rollback

1. Rehearse both 0101_menu_access → 0107_workspace_delivery → candidate and 0107 → candidate on copies. Before Quickstart auto-migration, freeze authorization writes, drain workers and capture snapshots, effective times and versions. Preserve demo rows without relying on removed seeding switches.
2. Create a unique mapping by tenant, source type and old ID. Give each built-in a tenant UUID. Preserve existing custom UUIDs and derive their scope from business_roles because 0099 stores only role_id and user_id on membership rows. Recreate exact memberships. Retain disabled states. Hold ambiguous pending users for explicit reconciliation. A name collision never merges identities.
3. Convert account assignments to tenant memberships and convert both historical role subject formats to ROLE plus UUID. Preserve grant IDs, effects, versions, validity and audit references. Validate uniqueness before switching. Remove runtime reads of enterprise_users.role and business_role_members. Keep immutable historical bindings for attribution only.
4. At 0107, assign team_task.read where Reader previously applied. Map previous Operator access to team_task.submit, team_task.control (cancel, retry, rerun, revise) and team_task.review (approve, accept, return). Keep team_task.review independent of dispatch and control. Review keeps the existing ownership constraints: the control route passes `user.actor`, `get_task` filters on `created_by`, and `record_decision` writes are scoped to the creator. Preserve the previous Admin/Operator ability to approve/accept/return their own eligible tasks with status, ownership and audit identity checks. Viewers and custom roles gain no review by default. Report actions absent in 0101 separately and require explicit approval before switching. No independent third-party review ships this phase; adding it later requires workflow changes (in-workspace reviewer assignment, reviewer-only task visibility, separate creator and reviewer records, no self-review, eligible reviewers assigned to in-flight tasks before revoking legacy rights). Never simply remove the ownership check.
5. Snapshot independent machine permission profiles for the three configured token classes and the two staff account classes. Preserve applicable machine rule matches using credential-profile keys outside human memberships. Never grant a human-only operation through conversion. Preserve credential storage and test disabled tokens separately.
6. Export two reconciliations: action decisions and final object decisions including denials. Compare principal, tenant, business, workspace, target, action, version and time boundary; require zero unexplained changes. Recreate local memberships only when the original access range is provable and the whole set is equivalent. If granting a local manager would widen access, use a narrower migration role or stop. List implicit legacy access such as publish separately and confirm each item before cutover; never default to granting all workspaces. Verify login, recovery and clients before reopening writes. Before new writes, reverse using recorded original rows on a copy. After writes, reconcile deltas and block downgrade if any assignment cannot be represented.

7. Close the rollback window only after reconciliation passes, rollback rehearsal succeeds, backup is verified and all old readers and workers have exited; the release owner records the closure. Only then ship 0110 in a separate release to remove old storage. Quickstart auto-upgrades to head, so 0110 must not appear in the first release migration graph.

No new runtime switch or model calls. Preserve Quickstart ports, credential configuration and password policy. See the [test plan](04-test-plan.md) for unit, database and browser cases and the [acceptance plan](05-acceptance-plan.md) for evidence.

## Customer service integration after 0112

| Surface | Required permissions and data boundary |
|---|---|
| Customer workbench | `conversation.read` opens conversations. Without `agent.read`, skip employee lookup and use the conversation list. The overview requires both `conversation.read` and `observability.read`. |
| Enterprise entry | Honor menu decisions. Without `observability.read`, show permitted shortcuts and skip the enterprise report. |
| Handoffs | Require `conversation.read` for the queue and additionally `handoff.manage` for changes. Only `handoff.override` can override assignment ownership. |
| Tickets | Require `ticket.read` for the list and additionally `ticket.manage` for updates. Check tenant, business, workspace, customer channel and owner before checking revision. Assignment also requires `platform.admin`. |
| Service analytics | Require `conversation.read` and `metric.read`. Omit ticket fields without `ticket.read` and application groups without `application.read`. Tokens require `observability.read`. Employee metrics additionally require `agent.read` and costs additionally require `model.read`. |

Quickstart enables the official catalog by default. Set `AGENT_SEED_EXECUTION_GOVERNANCE_DEMO=false` to skip it. Production remains opt-in. A scoped advisory lock serializes imports. A versioned completion record prevents restarts from recreating removed samples. Only unchanged revision-one official team templates are upgraded to real-time service mode. Existing drafts are preserved. Without S3 settings, Quickstart stores Skill packages under the persistent app data directory using hashed scoped keys. Knowledge storage and production storage rules are unchanged.
