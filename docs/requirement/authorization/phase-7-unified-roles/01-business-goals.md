# Phase 7 · One role directory — Business goals

> New proposal for review · Created 2026-12-15 · Based on the owner's decision to keep all three built-ins in one role model. Baseline integration at `9a424f2`.

## Problem

An administrator currently needs to understand an account field, a fixed permission matrix and separate workspace memberships to explain one person's rights. The member editor, menu rules and resource rules can identify the same person in different ways. An assignment that looks correct on one screen can still fail at login or at an API.

Consider a colleague who reads tickets in two workspaces and publishes knowledge in just one. The administrator should be able to assign Viewer in both, add Knowledge Publisher in one and inspect the source of each decision. Removing the publishing assignment must leave ticket access intact.

## Goals

| ID | Outcome |
|---|---|
| G1 | Admin, Operator, Viewer and customer-created roles share the same lifecycle, assignment model and policy subject. |
| G2 | Explain and change effective access per scope without affecting unrelated workspaces. |
| G3 | Keep administration recoverable and prevent unauthorized delegation. |
| G4 | Preserve existing access decisions, account states and integrations during upgrade. |

## Success measures

| Measure | Baseline | Target |
|---|---|---|
| Role selection | Two categories | One directory and picker, three built-ins per tenant |
| Human role subjects | Two formats | One role UUID per definition across all scopes |
| Unexplained access changes | Unmeasured | Zero in both upgrade rehearsals |

## Boundaries

Include both web clients, local and SSO identity, APIs, running tasks, grants, audit and rollback. Retain user, organization and department policies. Exclude new job templates, external identity provider redesign and changes to business resource ownership. The proposal does not authorize deployment.
