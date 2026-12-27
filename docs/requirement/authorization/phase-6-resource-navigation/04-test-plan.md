# Phase 6 · Test plan

> Executed locally · 2026-12-12 · Based on [AC-1–4](02-requirements.md) and [technical design](03-technical-design.md).

## Scope and principles

Compare empty policy behavior with the existing console. Use fixed timestamps and isolated fixtures. Exercise both managed connectors and previously unmanaged scopes.

## Environments

| Environment | Purpose |
|---|---|
| pytest and disposable PostgreSQL | Two tenants and workspaces, overlapping role memberships, prior grant history, migration and runtime decisions |
| Playwright and isolated Quickstart | Admin, viewer and operator sessions, deep links and mutation scenarios |
| Retained Quickstart on 46437 | Read-only deployment smoke checks |

## Unit tests

| ID | Case | Expected | Trace |
|---|---|---|---|
| P6-UT-01 | Empty, overlapping, future, expired and revoked effects | Default fallback, deny precedence, admin recovery | FR-5 |
| P6-UT-02 | Built-in, alias, nested, extension and planned destinations | Every live leaf resolves once, unsupported keys rejected | FR-4, FR-5 |
| P6-UT-03 | Resolve connector membership | Trusted parent and independent tools remain distinct | FR-3 |

## Integration tests

| ID | Case | Expected | Trace |
|---|---|---|---|
| P6-IT-01 | Navigate from a member or role, open each center and return | Correct targets, filters, actions and responsive labels | AC-1 |
| P6-IT-02 | Mix connector and tool grants across pages and scopes | Stable totals, correct target and subject, historical and legacy results preserved | AC-2 |
| P6-IT-03 | Allow both, deny tool, restore tool, revoke connector | Success, denial, success, immediate denial in same session | AC-2 |
| P6-IT-04 | Create, filter, expire and revoke menu grants for three types, retire a role | Correct current sources, fallback and audit | AC-3 |
| P6-IT-05 | Navigate by sidebar, deep link, aliases and center shortcut with invalidated state | Consistent denial, safe retry and no stale render | AC-4 |
| P6-IT-06 | Allow a viewer a restricted page and attempt admin writes | Page shell accessible, privileged requests rejected, admin recovery retained | AC-4 |

## Common checks

| ID | Case | Expected | Trace |
|---|---|---|---|
| P6-CM-01 | Upgrade from 0100, downgrade with and without menu history | Prior rows retained, unsafe downgrade blocked | AC-2, AC-3 |
| P6-CM-02 | Forge subject, workspace and resource inputs | No disclosure or write across scopes, audit free of secrets | AC-3, AC-4 |
| P6-CM-03 | Typecheck, four locale keys, build, Ruff, architecture | All pass | AC-1–4 |

## Regression and exit

Run affected business role, authorization check, lifecycle, knowledge and Skill paths. Require passing applicable tests and regressions. P0 covers access escalation, isolation or data loss. P1 covers incorrect decisions or blocked critical flows. Resolve both before acceptance. Record lower-impact P2 and cosmetic P3 items with owners and deadlines.
