# Phase 7 · One role directory — Business goals

> 2026-12-18 · A role is reusable across workspaces. Measure isolation by assigning the same UUID in A and B, removing it in B and checking A again. Preserve the retained Quickstart database, volumes and mock service during local review.

> Created 2026-12-15 · Baseline `9a424f2` · Revised 2026-12-16 · Unified roles and permission console, final design.

## Problem

An administrator currently needs to understand an account field, a fixed permission matrix and separate workspace memberships to explain one person's rights. The member editor, menu rules and resource rules can identify the same person in different ways. An assignment that looks correct on one screen can still fail at login or at an API.

A support lead asks why Li can no longer read library X after receiving a second role. Start from Li’s department, open the member, identify the denying role and find the change event. Y and the other workspace must remain independently verifiable.

## Goals

| ID | Outcome |
|---|---|
| G1 | Admin, Operator, Viewer and customer-created roles share the same lifecycle, assignment model and policy subject. |
| G2 | Explain and change effective access per scope without affecting unrelated workspaces. |
| G3 | Keep administration recoverable and prevent unauthorized delegation. |
| G4 | Preserve existing access decisions, account states and integrations during upgrade. |
| G5 | Follow one scoped question through Organization, Members, Roles and Audit without losing the subject or confusing policy with actual access. |
| G6 | Operate a local organization without an identity provider while keeping synchronized departments read-only and assignments explicit. |

## Success measures

| Measure | Baseline | Target |
|---|---|---|
| Role selection | Two categories | One directory and picker, three built-ins per tenant |
| Human role subjects | Two formats | One role UUID per definition across all scopes |
| Unexplained access changes | Unmeasured | Zero in both upgrade rehearsals |
| Investigation | Separate workspace and governance screens | Reproduce the X/Y journey with a return path and no scope reselection (AC-6–10) |
| Standalone setup | No local department editor | Complete the department lifecycle without sync or unintended changes to access (AC-11). |

## Product direction

Keep the four views in the existing console. A visual refresh alone leaves separate subject pickers. A second department-based permission engine changes decisions on transfer. The selected design uses local and synchronized directories for discovery, the existing decision engine for verification and separate histories for changes and requests. The cost is local department management, new scoped queries and legacy link translation. See the [interaction specification](10-console-design.md).

## Boundaries

Include both web clients, local and SSO identity, APIs, running tasks, grants, audit and rollback. Retain user, organization and department policies. Exclude new job templates, external identity provider redesign and changes to business resource ownership. The proposal does not authorize deployment.
