# Server integration follow-up

> Historical decisions for 15e09306. For subsequent application changes use the [updated retest procedure](phase-3-application-retest/06-test-report.md).

> Engineering verification · 2026-12-21 · Findings F1–F6 from the 2026-12-20 server test of 590ebe5e.
> The original QA result remains conditional. These checks do not grant execution.

## Decisions and retest

| Finding | Decision | Regression evidence |
|---|---|---|
| F1 | Scope the run list and count before pagination. Human detail, trace and steps require a verified owner and matching scope. A service token does not name a human. Never backfill from the reader. | `test_run_inspector_filters_unowned_runs_before_pagination` checks both directions, including direct URLs. `run-steps.spec.ts` checks the ownership notice. |
| F2 | Keep packaged Skills out of ReAct employee bindings. The separately approved calculation tool is the only supported path here. | `test_employee_package_options_by_engine`, `test_sandbox_package_pinned`. |
| F3 | Keep live execution outside the custom-role action catalog. A limited reader cannot replay an administrator's simulation. | `test_published_simulation_revocation_on_next_page` starts with an operator on an ungoverned published application, checks a different actor cannot read it, downgrades the original user to viewer, signs in again and verifies 403 on the next page. |
| F4 | Replace only inference in the test. Keep the production Demo model unchanged. | `test_human_replays_rejected_sandbox_tool` checks two rounds, rejection, feedback, final status, a fresh human login and zero jobs. `test_worker_private_steps_reopen` checks out-of-order parallel completion and ordered feedback with both worker paths. |
| F5 | Separate unsent input by workspace, app, target and revision. Clear preview write permission on entering simulation or changing target. Clear gateway consent on close and scenario change. | Playwright exercises the customer interaction workspace with mocked HTTP responses. The sandbox component test uses a synthetic job and does not contact OpenSandbox. |
| F6 | Keep real execution blocked pending an isolated, resource-limited Docker deployment and independent review. | No remote command, file upload, egress denial or cleanup qualification is claimed. |

## Evidence boundaries

19 selected backend tests passed with a temporary PostgreSQL database at 0114. Four Chromium tests passed with local fixtures. Type checking, translation parity, frontend production build, backend lint and the architecture gate passed. The SDK proxy deprecation warning remains. No schema migration, grant expansion or credential change is included.

For a server retest use a human login and the sandbox-test workspace. Use an enabled published scenario matching that user's authority. For the retained version 1, only the knowledge scenario is expected. Use a separate authorized test identity for revocation. Do not reuse an administrator's simulation ID. Preserve the original QA objects and do not change default workspace grants. A 403 on a previously inaccessible record does not prove revocation. Verify the same user can fetch the first page before revocation, then authenticate again and request the next page with the original watermark. A demo response without a tool call is insufficient evidence of a tool branch.
