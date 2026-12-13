# Phase 6 · Technical design

> Approved · 2026-12-12 · Based on [FR-1–5](02-requirements.md), working tree at 778510b with Phase 5 through 0100_connector_grants.

## Changes

| Layer | Path | Responsibility |
|---|---|---|
| Migration | backend/migrations/versions/0101_menu_access.py | Extend resource_grants_type_action_check after 0100_connector_grants. |
| Domain | backend/src/agent_platform/core_platform/authorization/{repository,resources,menu_access}.py | Validate MENU/ACCESS and resolve effects. Expose trusted connector relationships. |
| Composition | backend/src/agent_platform/applications/customer_service/{authorization_console_routes,menu_registry,menu_routes,grant_routes}.py | Scoped menu catalog, current decisions, combined grant query. |
| Navigation | frontend/src/app/{App.tsx,ConsoleSidebar.tsx,hashRouter.ts,menuAccess.ts} | Share route identity, resolve aliases, gate page mount and filter sidebar. |
| Client | frontend/src/shared/api/workspaceAuthorization.ts | Typed scope, filters and decision requests. |
| UI | frontend/src/features/authorization-governance/{AuthorizationManagement,WorkspaceAuthorization,WorkspaceRulePanel,AuthorizationCheck,MenuPages}.tsx and frontend/src/features/access-control/AccessControlPages.tsx | Shared actions, menu tree, subject links and exact verification. |

## Data model

Add the MENU/ACCESS pair to the existing check. Preserve all previous pairs, unique indexes, audit and revision triggers. Use menu:<stable-page-id> with version v1. Namespace extension keys by extension and registered navigation ID. Existing TAB keys identify application releases and cannot identify console pages. Use USER, BUSINESS_ROLE and ROLE with server-validated identities. Recheck the migration head before implementation.

## Core flows

> Revised 2026-12-12 after confirming both built-in tool bindings against the runtime registry and Quickstart catalog.

1. Build a trusted registry of live built-in leaves and registered extension routes in application composition. Expose it to the repository through an injected resolver. Reject arbitrary client URLs. Compare catalog coverage with enterprise and business navigation in tests. Map nested routes and legacy aliases to their canonical leaf. Derive group visibility from reachable children.
2. Add admin GET /authorization/workspace/menus and authenticated GET /authorization/workspace/menu-access for the current principal. Resolve tenant, business and active workspace on the server. Keep the administrative picker separate from the viewer's session scope. Never derive viewer privileges from the subject being inspected. Expose the same current decision schema on /me as menu_access. Use the existing /authorization/grants write and revoke flow and workspace grant listing. Validate active scoped roles, current tenant member and platform role. Expose only the viewer's own decision sources to non-admins.
3. Apply availability and mandatory extension requirements first. Ensure active administrators retain Authorization Management. Evaluate active matching rules at effective_at <= now and before expires_at, excluding revoked, disabled and retired subjects. A deny overrides an allow. With neither, use the existing page eligibility. An allow can expose a previously hidden page shell. Continue enforcing original admin and capability requirements for data and actions. Do not fetch privileged data merely because a shell opens.
4. Check decisions before mounting and on navigation, session or scope change, focus and successful rule mutations. Discard obsolete responses. Denial shows an accessible blocked state. Resolution errors withhold protected content and offer retry. Reuse decisions for center links, sidebar and router. Use #/knowledge/manage, #/skills and #/tools with opener isolation.
5. Extend GET /authorization/workspace/grants with a combined connector view. Resolve connector_resource from QUERY_RESOURCES. Filter by scope, parent or specific tool, subject and state before stable pagination and counting. Preserve legacy exact-type queries. Never merge separately paged lists. Both ticket_lookup and knowledge_search belong to the built-in connector. Only tools without a registered parent appear as independent. Resolve a selected tool's parent on the server. Preserve the existing connector enrollment boundary and exact tool checks. After enrollment, revoking the last connector allow blocks covered calls. No new grant is synthesized.

The Knowledge search verifier matches only knowledge_search events and uses a knowledge question. The ticket verifier matches only ticket_lookup. A run without the requested call cannot establish permission. The connector overview uses the built-in ticket query for its demonstration.

## Configuration and tests

No new setting or model call. Cover decision precedence, menu registry parity, migrations, scoped writes, browser navigation and existing resource checks in the [test plan](04-test-plan.md).

## Release and rollback

Upgrade a disposable database first. Compare retained Quickstart environment keys and values privately, then build a unique image and replace only app. Verify health, revision and existing data. Downgrade restores the prior constraint only when no MENU rows exist. Block destructive downgrade. With active menu policies, retain an enforcing build or restrict console access while fixing forward. Older builds ignore menu restrictions.
