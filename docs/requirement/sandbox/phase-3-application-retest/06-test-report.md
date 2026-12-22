# Application retest and QA procedure
> Local engineering verification · 2026-12-22 · 04, server findings F1–F5

## Environment and results
Working tree based on 15e09306, PostgreSQL 0114_sandbox_jobs, Chromium, real FastAPI and the built frontend in an isolated synthetic tenant. The retained Quickstart has only the default workspace. Production was not updated.

|Case|Evidence|Result|
|---|---|---|
|P3-IT-01|test_authorization_phase_0.py · test_run_inspector_filters_unowned_runs_before_pagination and full-stack browser|Pass. Audit records for all three views. No raw configuration, cancellation or other human's run. Browser requested only steps, detail and trace.|
|P3-IT-02|test_skill_library_api_postgres.py · test_react_script_binding, test_employee_package_options_by_engine, test_sandbox_package_pinned and test_sandbox_react.py|Pass for version/digest resolution, mismatch and grant enforcement with synthetic transport. No remote execution.|
|P3-IT-03|test_service_application_v2_preview_api.py · test_custom_role_published_rehearsal_only, test_published_simulation_revocation_on_next_page|Pass. Live role update API rejected application.run with 422 and accepted scoped simulation actions with 200. Removed read permission blocks the next page.|
|P3-IT-04|test_authorization_phase_0.py · test_demo_replay_with_published_ticket_tool|Pass. Demo gateway and real worker returned two rounds for missing and existing synthetic tickets. Browser showed 15 persisted steps in the missing-ticket case.|
|P3-IT-05|service-apps.spec.ts and real Chromium session with two workspaces|Pass. Selected sandbox-test, reloaded, verified snapshot, simulation and replay requests each returned 200 in that workspace. Reopened after consent, checked unsent draft and switched to published version.|
|P3-CM-01|Local checks and retained Quickstart|Pass. 18 selected backend cases, 4 Playwright cases with fixtures, architecture gate, Ruff lint, modified source formatting, typecheck, translation parity and build. Login, role catalog, run list and ReAct options returned 200.|

## Defects and limits
The first workspace fixture omitted menu-access. Added explicit menu grants and verified against real APIs separately. Owner-only event streaming was inappropriate for service audit. Switched to persisted steps. Repository-wide format check still reports pre-existing formatting outside modified source. No full CI or provider qualification.

## Repeat after deployment

1. Create a **new** service-token run via POST /api/v1/runs in sandbox-test. Sign in with a human holding observability.read and audit.read in that workspace. Open the run in Observability. Verify detail, trace and steps and denied cancellation. Legacy runs without provenance must stay inaccessible to humans.
2. Publish an automatic instruction Skill without confirmation, with a package entrypoint of scripts/main.py. Choose one such package on a ReAct employee. Check the published version and digest. An ordinary declarative package is still CLI-only. Binding grants no execution rights.
3. Assign a custom role application.simulation.run, application.simulation.read and knowledge.read for the published knowledge scenario. Use the enterprise workspace, application key and published version. Use an ungoverned application and the same actor for replay. Remove read, sign in again, request the next page with the previous watermark. Expect 403. Do not grant application.run. Draft, external model and other actors' replay remain restricted.
4. Use a human operator and a new direct conversation with a published employee configured with Demo chat, ticket_lookup and at least two rounds. Send `/demo-replay`. A synthetic missing ticket exercises negative feedback. For success send `lookup ticket <UUID>` for an authorized synthetic ticket belonging to the same conversation. Service-token requests lack the human binding and do not receive these tool schemas.
5. Choose the business workspace in the header. The authorization form's target does not switch business context. Refresh, open Experience and compare unsent drafts, consent and write switches. Do not submit a live preview.
