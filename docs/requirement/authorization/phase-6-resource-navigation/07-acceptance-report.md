# Phase 6 · Local acceptance report

## Scope and responsibility

Codex executed the [acceptance plan](05-acceptance-plan.md) as a developer self-check against commit `778510b` plus the uncommitted changes on `codex/authorization-console-lifecycle`. This record covers local Quickstart only. Independent owner sign-off and production rollout remain outside its scope.

## Environments

The [test report](06-test-report.md) records the December 12 tests. An isolated PostgreSQL instance and a disposable Quickstart on port 46447 handled permission changes. The retained Quickstart on port 46437 received the app upgrade and read-only browser checks. The temporary containers were removed.

## Functional results

| Check | Observations | Evidence | Result |
|---|---|---|---|
| A1 / AC-1 | Following a role preserved subject context. Knowledge, Skill and Connector shortcuts opened authenticated center tabs with isolated openers. The original view retained its filters. | P6-IT-01 | Pass |
| A2 / AC-2 | Combined results included parent and child rules with stable totals across pages. Calls required both applicable grants. An explicit tool denial or withdrawal of the required connector grant blocked execution. | P6-IT-02–03 | Pass |
| A3 / AC-3 | Member, business role and platform role grants respected workspace scope. Denial took precedence. Expiry, role retirement and revocation removed the relevant effects. Revoking a member denial restored inherited Knowledge access in the same session. | P6-IT-04–05 | Pass |
| A4 / AC-4 | Navigation, nested links and aliases respected server decisions. Failed decisions exposed retry. The administrator retained recovery access. A viewer with page access received HTTP 403 when attempting role creation. | P6-IT-05–06 | Pass |

On 46437 the toolbar displayed the center shortcut before verification and grant creation for eligible resources. All four resource tabs fit a 390 px viewport without widening the document. Selecting Knowledge from the menu tree opened the verification drawer and returned the current access decision. No new menu rules were added to this instance.

## Hard gates

| Gate | Observations | Result |
|---|---|---|
| C1 | Foreign members and invalid scopes were rejected. Audit assertions checked for credential exposure. Page grants preserved operation-level checks. See P6-CM-02 and P6-IT-06. | Pass |
| C2 | Alembic advanced from `0100_connector_grants` to `0101_menu_access`. The isolated downgrade test blocked removal when revoked history existed. Prior resource counts remained stable. See P6-CM-01 and P6-IT-03. | Pass |
| C3 | Only the app changed. Environment comparison found no drift. All three services remained healthy and the health endpoint returned HTTP 200 on recheck. | Pass |

The retained Compose project was `nexusdesk-qa-retain-quickstart-authz-20261212`. The app changed from `0129dbae27e1` to `4368fddf33d2` using `nexusdesk-quickstart:qa-phase6-menus-20261212-1797087323175` (image ID `sha256:c0a93464d7a9818433de6de2e83433f93c399963071140829979f0557e7b0bbf`). PostgreSQL `982cf3f9b14d`, mock business `0bb5d775187a` and the existing app and database volume mounts were retained.

Before and after the upgrade the workspace had 13 knowledge bases, 4 members, 3 business roles, 7 resource grants and 0 menu rules. Unmatched pages inherit existing defaults.

## Residual scope

No P0 or P1 findings remain in the tested scope. Repository-wide formatting flags 52 unchanged Python files. The affected paths passed focused formatting checks. Vite emitted a chunk size warning. Full CI and maintainer review remain outstanding.

## Decision

**Pass for local developer acceptance** · 2026-12-13 · Codex, owner and executor of this local check.
