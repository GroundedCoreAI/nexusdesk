# Console page access and connector navigation

> Phase 6 implementation note · 2026-12-12 · [Design and migration](../../requirement/authorization/phase-6-resource-navigation/03-technical-design.md)

The console distinguishes the page that a principal can open from the operations that the principal can perform. A MENU resource represents a live navigation leaf. A TAB resource still represents a published service application tab. The two have different keys and lifecycles.

## Menu decisions

The trusted server registry assigns a stable identity to each built-in leaf or namespaced extension. Navigation labels are translated by the console. Planned pages are excluded. Matching requires tenant, business, workspace, version v1 and action ACCESS. Subjects are active users, current platform roles or assigned active business roles.

The server applies prerequisites before grant effects. Administrator recovery is limited to Authorization management. A matching deny wins over an allow. No matching active rule inherits the previous page default, including restricted defaults for system settings and extensions. Expiration or revocation removes that effect from the next decision. The current principal can read winning source types without receiving other users' rules.

The console uses the same decisions for the sidebar, search, resource center links and direct routes. It checks the session scope independently of any workspace selected by an administrator for policy editing. A failed check blocks rendering and offers retry. Existing data and operation APIs enforce their own permissions. Hiding a page alone never revokes API privileges.

## Connector policy

The combined view expands a parent from the server's reviewed tool catalog before filtering and paging. A grant always references one exact CONNECTOR or TOOL target. Both ticket lookup and knowledge search map to the platform built-in connector. Connector enrollment and tool invocation checks retain their existing behavior. An explicit tool deny blocks that tool even with a connector allow. Once enrolled, losing the last applicable parent allow blocks covered calls.

The [Quickstart walkthrough](../../requirement/authorization/phase-5-console-lifecycle/quickstart.md) includes restoration and denial examples.
