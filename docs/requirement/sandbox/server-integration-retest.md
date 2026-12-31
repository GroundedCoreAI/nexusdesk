# Sandbox business integration retest

> 2026-12-25 · Backend `28ebe2df` plus the retest files in this delivery. [中文](server-integration-retest.zh-CN.md) · [Full plan](server-integration-test-plan.md) · [Blank worksheet](server-integration-test-record.csv)

## Closed B and C test windows

The temporary SSH launchers and managed scripts have been removed. Use the following checks to review the [signed results](README.md). Future remote tests require fresh provisioning and authorization.

| Case | Independent evidence to review |
|---|---|
| IT-2-06 | In the named `scenarios` event require step writes in `simulation`, `unexpected={}`, `non_audit_or_step_writes=0` and an empty remote request delta. Only monitoring and notification maintenance by the monitor loop outside request context goes under `monitoring`. There is no allowance of 35 statements. |
| IT-1B-04 | Match request_id and job_id to F6-01 in `run`. The owner reads 200 before and after and succeeds. Require 403 or 404 for all 21 status, steps and cancel attempts covering a colleague, X assigned only elsewhere, X selecting the original workspace, and substituted skill keys. |
| F6-11 | Only employee v1 is approved. Check both published snapshots share the skill digest, original run and job IDs, unchanged v1 replay, v2 run ID and zero new jobs. |
| F6-16 | A separate connection reads sandbox.created before revocation. Check the checkpoint, 204, resume time, failed job, null amount and verified cleanup. sandbox.writing marks entry into the pre-write authorization check. Match the handle in `summary.receipts.F6-16` against the 120 request log. Require zero file requests and commands, then DELETE 204 followed by GET 404. |

Both attempts require `summary.receipts.complete=true`, database removal and clean inventory. Expect four file uploads and two commands across the real suite. Reconcile the revoked job separately. Offline regressions and earlier receipts cannot qualify these rows.

### December 24 corrections and retest

- **O-1** The Demo call at 12:04:16.769–16.789 UTC falls within the same actor's skill definition test (skill.tested at 12:04:16.795, 28 ms). Gateway simulation began later at 12:04:19.796. The old rows lack an exact join key. After upgrade, correlate the returned call ID in `skill.tested.details.gateway_call_id` with `gateway_calls.id` within the tenant and the audit resource with the skill test ID. Without approval both consent values must add zero gateway calls. A null run_id is insufficient for attribution.
- **O-2** Operations prepares an application-level proposal scoped to the synthetic conversation. QA with confirmation.decide verifies the workspace and source, then posts `{"approve":true}` to `/api/v1/actions/{action_id}/decision` within 30 minutes. Verify the original actor’s tool:customer.ticket.lookup v1 grant has not expired. The original actor must use that external conversation ID for lookup and confirm denial from another conversation. Keep pending_env on expiry or missing authorization. Never borrow customer tickets. Record setup, approval and query outside the zero-side-effect window.
- **O-3 / O-4** Capture version, application and workspace switches and refresh separately. Use Playwright labels for username and password and the login button role. Avoid stale node IDs and coordinates. Run this regression against the local development server. Mocked responses cannot establish server acceptance.

```sh
cd frontend
# Start npm run dev in a separate terminal.
npm run test:e2e -- tests/service-apps.spec.ts tests/login.spec.ts -g 'simulation preserves|business workspace selection|local login returns'
```

## Reading the December 22 results

Section 12 and the dated worksheet show 18/20 passes in A, two missing prerequisites and zero failures. The 28 B rows (including F6-01–16) and five C rows were untested. Both A gaps occur before sandbox dispatch. Changing Docker cannot supply the fixture or machine conversation. Separate local and remote outcomes. Archive fresh results separately. The historical report contains sensitive information. Do not redistribute it.

| Case | Procedure and acceptance criteria |
|---|---|
| IT-1A-01 found | Send `/demo-replay` in your own direct Demo employee conversation for the missing control. Use `lookup ticket <UUID>` for an approved synthetic ticket **in that conversation**. Check two model rounds, successful tool feedback inserted then consumed, final response and zero sandbox jobs. A second conversation must miss. Keep pending_env in A without the fixture. No POST /tickets exists. Never use customer tickets or direct DB writes. Locally the domain service proposes a ticket for approval through `POST /api/v1/actions/{action_id}/decision`. |
| IT-1A-04 machine audit | Follow the sequence below. Keep pending_env without a scoped service identity or a published Demo employee. Do not broaden profile permissions or borrow production admin credentials. |
| IT-120-03 | Keep the observed zero deltas. Check effective settings below. The previously checked `AGENT_EXECUTION_SANDBOX_*` and general `approval_requests` cannot establish an empty skill approval list. |
| F2 / IT-1B-03 | ReAct calculation supports one published automatic instruction package requiring no confirmation with entry point `scripts/main.py`. Declaration-only packages lack this entry point. Check the release snapshot `sandbox_pin`, version, digest, actor, scope, agent and origin approvals, `skill.test` and `USER / tool:skill.calculate / v1 / INVOKE`. Binding grants no execution rights. Verify dispatch, jobs and remote creates even if the static catalog omits the tool or the model stays silent. |

### Machine audit

1. Use one approved service identity within the same tenant, business and workspace. Generate a fresh external UUID. The published employee must have a working Demo model.
2. Send `POST /api/v1/conversations` with `{"external_id":"<new UUID>","agent_id":"<published agent ID>","source":"business"}`. Expect 201.
3. Send `POST /api/v1/runs` with `{"conversation_id":"<same external UUID>","message":"synthetic"}`. Expect 202. Omit the internal ID, profile and agent_id. With no default model an unbound conversation can produce 409 model_not_configured. An unauthorized explicit profile can produce 404 PROFILE_DENY.
4. After completion, use a scoped auditor with `observability.read` and `audit.read`. Verify the filtered list total and `GET /api/v1/observability/runs/{run_id}/{detail|trace|steps}`. Each view returns 200 with a MACHINE_RUN_AUDIT decision. Deny auditor cancellation, auditor access to another person's private run and ordinary colleague access to the machine run. Keep unattributed historical runs isolated.

On both API and worker in A record the type of `AGENT_SKILL_SANDBOX_BACKEND`, count of `AGENT_SKILL_SANDBOX_APPROVALS` and presence only of `AGENT_OPENSANDBOX_ENDPOINT`, `AGENT_OPENSANDBOX_API_KEY`, `AGENT_OPENSANDBOX_IMAGE` and `AGENT_OPENSANDBOX_QUALIFICATION`. Expect empty approvals and unconfigured execution access. Never export values. Confirm zero new jobs, creates and commands over the same interval. Stop on unexpected dispatch.

## Local regression checks

Run the offline checks below from the repository root. The temporary database, scenario and receipt runners were removed after sign-off.

```sh
backend/.venv/bin/python -B -m unittest discover -s qa/opensandbox -p 'test_*.py'
```

The [calculation](../../../backend/tests/test_sandbox_business_retest.py) and [simulation](../../../backend/tests/test_window.py) regression cases remain available for isolated, disposable test databases only. Offline checks do not establish remote execution readiness.
