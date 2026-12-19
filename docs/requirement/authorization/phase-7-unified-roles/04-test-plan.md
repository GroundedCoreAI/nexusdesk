# Phase 7 · Unified roles — Test plan

> 2026-12-18 · Run test_role_migration, test_role_console, test_unified_identity, test_local_departments and test_authorization_changes on disposable PostgreSQL. Include two workspaces sharing a role, expired directory evidence, recovery after bootstrap, simultaneous local and SSO edits and replay with the original idempotency key. See [results](06-test-report.md).

> Test plan · 2026-12-15 · [Requirements](02-requirements.md) FR-1–12 · [Design](03-technical-design.md) R1–R4

> Revised 2026-12-16 · [Console](10-console-design.md) cases use a synchronized parent and child, two A holders and a verifier with no roster or export rights.

## 1. Test strategy

Run each case against resettable synthetic fixtures. Verify the response, persisted state, audit and next request. A hidden control alone cannot prove access denial. Compare decisions at the same effective time. Never use the retained database for reset or downgrade tests.

## 2. Environment and fixtures

| Fixture | Preparation |
|---|---|
| PostgreSQL | Separate empty, 0101 and 0107 databases plus disposable rollback copies. Capture original grants and membership counts. |
| Identity | T1 contains B1/W1, B1/W2 and B2/W1. Repeat names in T2. Use two tenant managers, local L, SSO S, pending P, disabled D and a manager delegated only for B1/W1. |
| Policy | Viewer V, Operator O, custom A and B. A allows READ on enrolled knowledge base X, B denies the same action. Give both the read action. Y is separately allowed. |
| Clients | Separate Playwright sessions for console and workspace. Exercise equivalent direct API requests and a paused worker. |

## 3. Unit cases

| ID | Exercise | Expected | Trace |
|---|---|---|---|
| P7-UT-01 | Register built-ins twice, then rename a custom display label. | Three stable IDs per tenant. Names never grant actions. | FR-1/2 |
| P7-UT-02 | Resolve V + O + A with overlapping actions. Remove O. | Deduplicate actions. Only O-exclusive rights disappear. | FR-3/4 |
| P7-UT-03 | Try exact scope, tenant scope, partial wildcard and another tenant. | Only valid scope pairs match. Local assignments cannot activate tenant actions. | FR-4 |
| P7-UT-04 | Evaluate A and B in both orders before and at deny expiry. | X denied until expiry, Y unaffected. Results independent of order. | FR-4 |
| P7-UT-05 | Add nondelegable actions, remove a deny or grant a wider scope. | Reject any unprovable expansion. An authorized subset succeeds. | FR-5 |
| P7-UT-06 | Map same-name roles and repeat UUID conversion. | Distinct source IDs stay distinct. Retry yields identical references. | FR-6 |
| P7-UT-07 | Duplicate users, expired rows and two nodes with matching names | Count direct distinct IDs per namespace and node. Hide unavailable counts. | FR-7 |
| P7-UT-08 | Filter selected actions, toggle and restore full tree | Hidden keys and flags survive. Protected and incomplete sets cannot be replaced. | FR-9 |
| P7-UT-09 | Two equal timestamps, end boundary and one batch | Stable ID order, exclusive end, batch counts once. Three categories sum to total on complete data. | FR-10 |
| P7-UT-10 | Reparent to a descendant, duplicate a normalized sibling, remove the active lead | Reject each change. Identical names across sources stay distinct. | FR-12 |

## 4. Integration cases

| ID | Steps | Assertions | Trace |
|---|---|---|---|
| P7-IT-01 | Interrupt bootstrap before commit. Retry, add a second manager, remove the first assignment and restart. | No partial rows. Three definitions, no extra accounts. First account regains no rights. | AC-1/4 |
| P7-IT-02 | Inspect roles, invitations, member filters, menu, tool and knowledge rule pickers. Attempt to retire each built-in. | One directory and one UUID per role across screens. Protected edits rejected. | AC-1 |
| P7-IT-03 | Assign A alone to P without an account role, then retry with D and a foreign member. | P can sign in to W1 only. D and foreign target remain unavailable. | AC-2 |
| P7-IT-04 | Assign V and O together in W1, V in W2. Filter, add A and remove O in W1. Replay stale edit. | Hidden selections and W2 unchanged. Conflict returns 409 with no partial writes. | AC-2 |
| P7-IT-05 | Use the same A UUID in W1 and W2 with different actions. Retire A after warming caches. | Scope-specific actions hold before retirement. Membership, action, menu and resource effects cease together. | AC-2/3 |
| P7-IT-06 | Preview A, add B, read X and Y directly, then remove B. Test matching menu conflicts. | X allowed, denied, allowed. Preview identifies B. Y stays readable. Matching menu deny wins. | AC-3 |
| P7-IT-07 | L and S sign in. Revoke an action during a paused run. Repeat API request and resume. | Next request and resumed action denied. No tool side effect. Embedded sessions keep their boundaries. | AC-3 |
| P7-IT-08 | Grant submit without review. Try approval, another owner's task, preference reads and settings edits. | Both clients and API agree. Submission and permitted preferences work. Review, unauthorized data and settings writes fail. | AC-3 |
| P7-IT-09 | W1 manager edits a local binding, then tries W2, tenant scope, shared definition and self-expansion via a second role. | Only authorized local change persists. Denials logged without exposing foreign data. | AC-4 |
| P7-IT-10 | Race SSO disable and local removal of the last two managers. Exercise separate recovery login, normal API and replay. | One manager survives. Recovery restores only an eligible assignment. Ordinary requests and replay fail. | AC-4 |
| P7-IT-11 | Rehearse both upgrade paths with active, disabled, scheduled and expired rules. Compare 0107 task actions separately. | One migration head, traceable UUIDs, no lost denies or new custom task grants. | AC-5 |
| P7-IT-12 | Compare configured token and staff profiles, disable a credential, then change a human role. | Machine outcomes unchanged by human updates. Disabled credential denied. No machine membership. | AC-5 |
| P7-IT-13 | Inject orphan references and ambiguous pending accounts. Reverse a clean copy, then try downgrade after mixed assignments. | Invalid input halts activation. Clean reverse matches baseline. Lossy downgrade blocked without discarding writes. | AC-5 |
| P7-IT-14 | Expand parent, open child, select two people, then quarantine or expire source before submit. | No inherited role or batch write. Independent member search works. A later joiner receives no batch role. | AC-6 |
| P7-IT-15 | Stage B for two A holders across pages. Omit confirmation, change one revision, then preview and confirm again. Retry after lost response and reuse key with changed body. | First attempts write nothing. Valid retry yields one event and receipt. Changed body fails. X denied, Y allowed. | AC-7 |
| P7-IT-16 | Compare built-in and custom editing, hidden keys, menu deny and X/Y checks with identical scope and time. | Built-in PUT fails. Custom edit preserves unrelated keys. Scope is read-only. A hidden menu cannot change object authorization. | AC-8 |
| P7-IT-17 | Filter by affected user across two pages. Read a decision, request restricted export, foreign event and scoped summary with incomplete history. | No actor confusion, cursor leak, raw details or inferred causality. Restricted requests fail. Suppress incomplete totals. | AC-9 |
| P7-IT-18 | Replay /members, /roles, platform, section=resources and /authorization-check as admin and verifier. Delay W1 until W2 loads. | Resolve authorized context only. No stale W1, no default widening. Resource-only user retains checks. | AC-10 |
| P7-IT-19 | Without sync create, rename, assign a lead, reparent and transfer. Add a synced namesake. Retire the empty local source. | Direct counts, path and audit agree. Roles, effective X/Y access and synced data unchanged. | AC-11 |
| P7-IT-20 | Race a transfer against a local batch preview. Try synced writes, nonempty retirement, foreign IDs and rollback with local data. | Stale commit rejected. No partial links, unauthorized events or lossy downgrade. | AC-6/7/11 |
| P7-IT-21 | Switch sidebar and tabs, reload, use Back and cancel leaving a draft as admin and restricted user. | Both navigators agree with the URL. One history entry per change. Only permitted destinations visible. | AC-10 |

## 5. Common checks

| ID | Check | Evidence | Trace |
|---|---|---|---|
| P7-CM-01 | Scan route guards, UI strings and live authorization reads. | No split selector, fixed role-name checks or legacy account role read in human decisions. | FR-1/2/4 |
| P7-CM-02 | Force transaction failure during retirement. Inspect audit and revisions. | No partial state, unredacted credentials or stale access after successful retry. | FR-3/4/5 |
| P7-CM-03 | Join before/after exports by principal, scope, target, operation, version and time. | All references accounted for, no unexplained deltas. | FR-6 |
| P7-CM-04 | Check 1440, 1024 and 390 px content widths, 200% zoom, both locales, keyboard, reduced motion and failed fetch. | Reach all actions, restore focus and retry without lost drafts or stale details. | FR-7–12 |
| P7-CM-05 | Exercise invite, password reset, disable, directory absence and legacy governance batches. | Existing restrictions, session invalidation, one-time display and independent batch contracts remain intact. | FR-8/11 |

## 6. Regression and exit

Extend backend/tests coverage for access control, local login, enterprise identity, password policies, menu migrations, knowledge ACL and runtime binding. Exercise frontend/tests/authorization-lifecycle-fullstack.spec.ts and frontend-workspace/tests/dispatch.spec.ts. Record cases, build, fixtures and actual outcomes in 06-test-report.md after execution.

Require all applicable cases and regressions to pass. P0 covers lockout, escalation, isolation failure and data loss. P1 covers incorrect decisions, stale execution and rollback failure. Both block acceptance. Assign owners and dates for P2 usability and P3 wording defects.
