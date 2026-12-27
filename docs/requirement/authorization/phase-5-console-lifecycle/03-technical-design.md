# Phase 5 · Authorization console lifecycle — Technical design

> Status: Proposed implementation. Created 2026-12-12. Basis: 02 and integration 778510b.

| Area | Implementation points |
|---|---|
| Data | Add scoped business roles and member assignments in Alembic revision 0099 following 0098_runtime_worker_probes. Extend valid policy subjects to BUSINESS_ROLE. Existing role and user rows retain their identifiers and behavior. |
| Role management | Add authenticated workspace endpoints adjacent to core platform access-control routes. Resolve the administrator and target member live, and resolve workspace from trusted request scope. |
| Tool and Skill | Extend the existing GrantRepository subject validation and live exact-resource query. Expose bounded scoped list and resource discovery endpoints in authorization_console_routes.py. Retain exact-version validators. |
| Knowledge | Extend AclRepository and AclReads. Include live membership in READ/SEARCH matching before protected retrieval and recheck at disclosure. Add scoped administrative enrollment and rule-list operations to Knowledge routes. |
| Console | Link a workspace authorization page from App.tsx and ConsoleSidebar.tsx. Use typed requests in the shared API layer. Link member management and expose the policy editor in library permission details. Use the live member, resource and release catalogs for choices. |
| Quickstart | Keep the existing bootstrap and sample selection. The existing protected Knowledge opt-in also sets the reviewed Skill contract scope and direct ReAct execution capability. |

Membership and retirement writes invalidate the grant and ACL policy revisions in the same transaction. Scope membership at every read and write. Existing explicit denies continue to take precedence. Audit create, rename, assignment, removal, retirement and enrollment. Keep retired role identifiers to preserve history and prevent identifier reuse.

The workspace UI uses server capabilities for enabled operations. Enrollment is one way through the administrative UI. Removing protection from existing libraries requires the established disposition workflow. Rollout uses an isolated QA instance and retains existing Quickstart configuration for other projects.

> Revision: 2026-12-12, registered workspace selector and independent Connector grants.

## Workspace and connector refinement

- In `authorization_console_routes.py`, read enabled workspaces from the scope catalog and scope each rule query to the active tenant, business and workspace. The browser uses that catalog and provides separate resource tabs.
- Extend the exact grant pairs with CONNECTOR/INVOKE in revision `0100_connector_grants`. Keep policy history and refuse schema rollback while Connector rows exist. Determine policy activation from the existence of any Connector grant in that scope, including historical rows.
- In `authorization/resources.py`, attach a reviewed connector key and version to the registered Tool resources. In `platform_tools.py`, check the live Connector policy alongside the Tool decision in enforce mode before handler dispatch. Record the Connector decision evidence with the Tool decision. Both decisions must share the same live IAM revision and scope.
- The reviewed runtime currently maps ticket lookup and knowledge search to the platform built-in connector. Other inventory items can be viewed and become eligible when a reviewed runtime mapping exists.
