# Phase 6 · Test report

> Local execution · 2026-12-12 · Codex · [Test plan](04-test-plan.md) and [requirements](02-requirements.md)
> Revision 778510b plus the working tree on codex/authorization-console-lifecycle.

## Environment and execution

| Environment | Evidence |
|---|---|
| macOS, Python 3.12, isolated PostgreSQL 17 with pgvector | 108 focused tests passed. The 6 menu cases also passed after adding foreign-member and audit assertions. |
| React 19, Chromium, Playwright | 6 focused console tests passed with API fixtures. |
| Disposable Quickstart 46447 | Three browser flows passed in 37.9s with the demo model, knowledge runtime enabled and the direct execution lane. |
| Retained Quickstart 46437 | Read-only deployment evidence in [acceptance report](07-acceptance-report.md). |

## Unit coverage

| Case | Evidence | Result |
|---|---|---|
| P6-UT-01 | test_menu_access.py, test_builtin_menu_parity_and_precedence and scoped lifecycle for period bounds | Pass |
| P6-UT-02 | test_menu_access.py, built-in parity, manifest prerequisites and identity collisions. Browser alias coverage in authorization-check.spec.ts | Pass |
| P6-UT-03 | test_skill_library_api_postgres.py, test_reviewed_skill_worker_requires_both_live_grants. The registered tools both have parents. The independent-tool presentation path uses the knowledge fixture without a parent in authorization-check.spec.ts. | Pass for current catalog |

## Integration coverage

| Case | Evidence | Result |
|---|---|---|
| P6-IT-01 | workspace-business-roles.spec.ts, role link and scope reset. authorization-lifecycle-fullstack.spec.ts, actual links open three authenticated pages with null opener and preserve the originating tab | Pass |
| P6-IT-02 | Reviewed worker PostgreSQL cases for platform and business roles, combined filtered count, exact connector query, exclusion of foreign workspace. Added 51 revoked rows sharing a timestamp and verified stable totals and unique IDs across both pages for both role types. | Pass |
| P6-IT-03 | Worker tests cover dual allow, explicit connector deny, final parent revocation and tool deny. The Skill browser flow restores a denied tool and revokes Skill access. | Pass |
| P6-IT-04 | test_scoped_menu_grant_lifecycle, platform role, business role and user effects, retirement, expiry, audit and recovery. Browser member deny and revoke. | Pass |
| P6-IT-05 | authorization-check.spec.ts, stale nested navigation, hidden links, decision failure, retry and aliases. Quickstart restores inherited access for the same member. | Pass |
| P6-IT-06 | Viewer gains extensions page eligibility and still receives 403 on role creation in test_scoped_menu_grant_lifecycle. Admin recovery remains available. | Pass |

## Common checks

| Case | Evidence | Result |
|---|---|---|
| P6-CM-01 | test_menu_migration_preserves_history upgrades 0100 to 0101, allows rollback without menu data and blocks rollback with revoked history | Pass |
| P6-CM-02 | test_menu_access.py rejects invalid resources, foreign users and disabled workspaces. Audit fields exclude tokens and passwords. Delegated batch edits rejected. | Pass |
| P6-CM-03 | Ruff lint, architecture gate, 14 focused format checks, TypeScript, locale parity and production bundle | Pass |

## Regression and fixes

The backend run includes access control, local administrators, runtime engine, knowledge retrieval, seed preservation and extension contracts. UI regression includes legacy verification URLs and same-session knowledge, tool and Skill changes.

| Finding | Resolution and evidence |
|---|---|
| Decorative icons altered accessible names | Hide decorative icons from accessibility names. Exact Playwright role queries pass. |
| 390px layout exceeded the viewport | Constrain grid tracks and isolate horizontal table scrolling. Browser document width equals 390px. |
| Different tools could produce misleading results | Match the selected tool's event and question. A ticket success does not mask a knowledge denial. |
| Virtualized member and page options could be outside the viewport | Search before selecting in the browser test. |
| The editor reads the test stage on initial mount | Use the visible Test action in the lifecycle test. |
| Repeated fixture logins reached an HTTP 429 | Rerun with a clean isolated Quickstart, preserving the normal rate limit. |

## Residual scope

No CI or full-suite result is claimed. The repository-wide Ruff formatting check flags 52 unchanged files. All 14 Python paths checked for this phase pass. Vite reports a large bundle warning. No production activation was attempted.

## Local output

```text
108 passed, 22 warnings
6 passed (focused browser checks)
Verified 4628 translations in zh-CN, zh-TW, en, hi
architecture gate passed
```
