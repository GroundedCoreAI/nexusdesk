# Phase 6 · Resource authorization and navigation — business goals

> Approved · 2026-12-12 · Based on Phase 5 console lifecycle and the approved UI prototype.

## Problems

WorkspaceAuthorization.tsx separates tools from their connector even though administrators manage both through a single center. ConsoleSidebar.tsx builds navigation with role checks while App.tsx resolves pages separately. Administrators cannot express a member-specific page exception through the current rule panel.

## Goals

| Goal | Outcome |
|---|---|
| G1 | Move between people, roles, resource rules and centers without losing filters. |
| G2 | Manage a connector and its tools in one place with the existing runtime decisions. |
| G3 | Apply scoped menu access consistently to navigation and direct links. |

## Success measures

| Measure | Baseline | Target |
|---|---|---|
| Rule views for connectors and tools | Two | One with both target types |
| Menu subjects configurable from the console | None | Member, business role and platform role |

## Scope and risks

Include the three management sections, live menu destinations, existing aliases and verification. Exclude new operation privileges, editing platform role definitions and configuring unpublished placeholder pages. Protect admin recovery, preserve historical grants and isolate workspaces.
