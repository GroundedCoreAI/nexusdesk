# Phase 7 · Test record

Execution on 2026-12-19 against isolated PostgreSQL copies and the retained local Quickstart. The complete history comparison and the limits on what the source installation can establish are recorded in the acceptance report.

| Check | Evidence |
|---|---|
| Authorization regression | The broad PostgreSQL run had 270 passes and one harness failure because a preference-read test omitted its workspace header. After correcting the test request, the affected identity, settings, role and worker suites passed 33/33. |
| Historical role replay | The replay utility reconstructed all 66 retained authorization, member and bootstrap audit events across 65 transaction-time boundaries on schema 0110, then compared each state with the 0111 projection. 34,299 legacy action checks, 39,861 expanded registry-action checks, 1,696 resource decisions and 18,656 menu decisions matched or were classified as an intentional missing-action menu restriction. The report contains 938 such restrictions. |
| Replay scope | The retained database had no authorization decision records, runtime runs, staff accounts or knowledge ACL bindings. The replay therefore compares auditable role and membership states and synthetic X/Y resource and menu decisions. It cannot reconstruct requests that were never recorded, nor certify unobserved knowledge, staff, expiration or retired-role histories. |
| Async revocation | Worker tests revoked each of five required actions at both resume and completion, checked no runtime launch or completion hook, denied the next API request, and kept ticket-read available. Additional integration checks covered local and SSO sessions, retry, tool execution, knowledge disclosure, skill access, team-task submit/control/review and approvals. |
| Conflicts and rollback | Two-member batch tests exercised allow/deny precedence on X, unchanged Y, matching menu denial, preview attribution, required confirmation, idempotent retry and audit-write failure rollback during role retirement. |
| Four locales | 22 browser tests passed for the role console and 26 workspace tests passed. Locale coverage includes zh-CN, zh-TW, en and hi, language changes, keyboard/focus, scoped drafts, stale workspace responses, audit pagination and error recovery. The 1440, 1024, 390 and compact 720×500 CSS viewports were exercised as a 200%-equivalent layout. |
| Static and production | Architecture gate, Ruff and diff whitespace passed. Frontend typecheck, 5,152 translation-key check and production build passed. Vite reports the existing large-bundle warning. |

## Post-merge regression

The final Quickstart build passed 26 browser cases, including one authenticated four-language walkthrough and mocked responses for scoped service navigation, ticket actions and error handling.

- The customer service selection passed 17 tests. Two existing memory tests skipped because channel releases cannot declare the ticket proposal tool.
- The role, migration, worker revocation, local package storage, deployment and Quickstart selection passed 96 tests. The final catalog and deployment subset passed 36 tests after adding the legacy team upgrade case. These counts overlap.
- Five tests covering both pre-merge schema parents, menu history and scoped playground sessions passed, including the four cases that failed on the previous PR head. The tests now create the tenant workspace before referencing its built-in role and select a workspace for signed-in operators.
- The fresh catalog test compares authorization rows with the post-migration baseline, including the existing administrator. It checks repeat startup and preserves an edited team while migrating unchanged legacy examples through the team service.
- TypeScript, frontend production build, all 5,267 translation keys across four locales, backend lint and the architecture gate passed. The following replay instructions describe the original 0110/0111 comparison only.

## Reproduction

For the role-history replay, prepare isolated copies at schema 0110 and 0111 with equivalent retained data, provide TEST_DATABASE_URL, then run:

    cd backend
    PYTHONPATH=/path/to/previous/application .venv/bin/python tests/replay_role_history.py before /tmp/old.json
    PYTHONPATH=src .venv/bin/python tests/replay_role_history.py after /tmp/new.json
    PYTHONPATH=src .venv/bin/python tests/replay_role_history.py compare /tmp/old.json /tmp/new.json

The utility intentionally stops when it encounters source data it cannot account for. It never writes to the retained acceptance database.
