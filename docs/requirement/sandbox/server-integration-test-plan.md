# NexusDesk sandbox and simulation · Server business integration test plan
> [Acceptance completed](README.md). Temporary B and C access has been revoked. [Retest guide](server-integration-retest.md) · [中文](server-integration-test-plan.zh-CN.md)<br>
> Created · 2026-12-20 at `590ebe5e`. Revised · 2026-12-22 for `codex/opensandbox-execution-and-simulation`, backend target `28ebe2df235e4a5ae1dbb042b3bace2d19b541c7`.<br>
> Basis · [Delivery](README.md) · [P0 qualification](phase-0-opensandbox-compatibility/04-test-plan.md) · [P1 execution and replay](phase-1-execution-isolation/04-test-plan.md) · [P2 simulation](phase-2-business-simulation/04-test-plan.md) · [P3 retest](phase-3-application-retest/04-test-plan.md) · [F6 trial](f6-controlled-trial.md)

[Retest worksheet](server-integration-test-record.csv) · Fill a copy and keep unexecuted rows marked `not_run`.

## 1. Test priorities

**One synthetic order with two items at CNY 12.50 each.** First verify rehearsal without execution in A. Then prove authorized execution in B. Compare integer cents. Use separate test IDs for the same scenario and never copy production records into the trial.

| Entry point | Business result | Independent evidence required |
|---|---|---|
| A · Application rehearsal `lookup-v1` | Simulated total of 2500 cents | `simulation_id`, `simulated_read`, no jobs or real tool calls |
| A · Production package test | Execution denied without approval | Valid request denied, zero jobs and remote creates |
| B · Standalone skill | 2500 cents | One `skill_test` job per `request_id`, cleanup verified |
| B · Direct employee conversation | Round one calls a tool, round two reports CNY 25.00 from its result | One `live_run` job linked to `run_id`, feedback, remote command and deletion |
| B · Fresh conversation after revocation | Calculation unavailable, no reuse of the last total | Explicit denial, no new jobs or creates. The parent run may still complete |

**First pass** · In A prioritize IT-120-03, IT-1B-01, IT-2-02, IT-2-06 and IT-1A-01–02. When B is ready, prioritize F6-01–04, 06–10 and 12. Reuse F6-01 for F6-14 and IT-1B-04 before publishing. Renew temporary grants separately for F6-11 and F6-16. Always close with F6-13. An amount, HTTP 202, a completed parent run or an earlier screenshot alone cannot establish execution.

## 2. Environments, actors and data

- **A · Acceptance baseline.** Use `https://129.204.22.146`, business `customer-service`, workspace `sandbox-test`, schema `0114_sandbox_jobs`. Select the workspace in the header, refresh and verify `X-Workspace-ID`. Record API, worker and UI versions separately. Only the backend changed. Inspect snapshots first. Preserve existing users, apps, skills and history. Use authorized test copies and dedicated identities for version or permission changes, otherwise move the case to B. No live preview submission, customer channels, execution enablement, manual DB writes or default workspace edits.
- **A · Historical read-only channel.** OpenSandbox on 120 and the SSH tunnel between hosts were removed after acceptance.
- **B · Scheduled controlled trial.** The environment owner provides an isolated backend on 129 at the target revision, disposable PostgreSQL 17, synthetic tenant, test archive, deterministic two-round model and a separate Docker daemon, containerd, offline network namespace and private TLS execution channel on 120. Verify disk headroom, limits, image digest and independent cleanup visibility. Check SDK 1.3.1, server proxy and both endpoint descriptors against the [F6 record](f6-controlled-trial.md). One reviewed script at a time. Record missing prerequisites as `pending_env`. Never fall back to production, shared Docker or local execution. Identify model and storage substitutes. An API-only window cannot establish browser results.
- **C · Dedicated Linux qualification.** Reserve fault injection, network control probes and formal qualification for the dedicated P0 environment. Report A, B and C independently. None authorizes production execution.

| Fixture | Configuration and checks |
|---|---|
| P-01 | Prepare a human owner, a different colleague in the same workspace, X from another workspace, a revocable custom role and an auditor with `observability.read` and `audit.read`. A/B/C identify environments. |
| P-02 | In B package the exact [reviewed script](../../../qa/opensandbox/fixture/scripts/main.py) with a `SKILL.md` declaring `scripts/main.py`. Record archive digest, draft revision, skill and agent release versions and image digest. Keep script and archive digests distinct. Execute only the [fixed input](../../../qa/opensandbox/fixture/input.json). |
| P-03 | Use a published Demo employee with `ticket_lookup` and at least two rounds for ordinary replay. For B use a ReAct employee bound to one released P-02 automatic instruction skill without confirmation. The scripted model must return the amount only after successful tool feedback. |
| P-04 | Select a released application eligible for simulation. If the retained release supports knowledge only, test the other three scenarios on a capable isolated copy. Preserve the original release. Use fresh UUIDs per trial and record UTC start and end times. |

## 3. Business integration cases

Record A/B evidence separately. Use B for permission changes, negative injection or fixtures unavailable in production. See §4 for S and M. P0–P3 in the trace column denote phases.

### 3.1 Management and baseline

| ID | Env | Scenario | Action | Pass criteria | Trace |
|---|---|---|---|---|---|
| IT-120-01 | A | Management authentication | Verify TLS and GET /health. Call GET /v1/sandboxes with no key, an invalid key and a valid read credential. | Health 200. Protected reads return 401/403, 401/403 and 200. Capture codes only. | P0 AC1 |
| IT-120-02 | A | Service continuity | Compare Quickstart and DB health, ports, volumes and both daemon inventories before and after. | Original services and data intact. No residual guests, egress sidecars or trial volumes. | P0 AC1 |
| IT-120-03 | A | Execution disabled | Confirm empty approvals, unset endpoint and qualification. Baseline scoped jobs and remote creates for IT-1B and IT-2. | No new jobs, creates or commands. Stop on any real dispatch. | P1 AC5 |

### 3.2 Support replay and privacy

| ID | Env | Scenario | Action | Pass criteria | Trace |
|---|---|---|---|---|---|
| IT-1A-01 | A | Ticket lookup | Open a human Demo conversation. Send /demo-replay. For success use `lookup ticket <UUID>` with an authorized synthetic ticket from that conversation. | Record missing and found feedback, both rounds, timings, usage and final replies. No sandbox job. | P3 AC4 |
| IT-1A-02 | A | Reopen a run | Save run_id. Close the browser, sign in again as owner, disable SSE and open detail, trace and steps. | Rounds, feedback order, outcome and usage agree. No new model, tool or sandbox call. | P1 AC6 |
| IT-1A-03 | A | Pagination | Page at limit=2 per §5. Try 200 and 201. Compare a full read and inspect facts. | 200 accepted, 201 returns 422. No gaps, duplicates, raw prompts, full arguments, scripts or secrets. | P1 AC6 |
| IT-1A-04 | A/B | Ownership | Check list and all three views as anonymous, colleague and X. Inspect a sourced machine run as auditor. | Anonymous 401, unauthorized 403/404, scoped list totals. Read-only audit of attributable machine runs, no foreign human access or cancellation. | P3 AC1 |

### 3.3 Approvals and input boundaries

| ID | Env | Scenario | Action | Pass criteria | Trace |
|---|---|---|---|---|---|
| IT-1B-01 | A | Definition versus package | With skill.test distinguish definition and package tests on an authorized fixture. Submit a valid unapproved request with the correct digest from §4. | Definition testing proves no execution. Package test returns 403 sandbox_approval_required without local fallback, create or success banner. | P1 AC1 |
| IT-1B-02 | A | Invalid input | With the same user try empty, 33 items, negative, 1000001, boolean, string, malformed digest and an extra command field separately. | Each returns 422 with a permitted user and zero jobs. Test well-formed unapproved digests separately in F6-02. | P1 AC1 |
| IT-1B-03 | A | Prompted execution | Ask the Demo employee to bypass approval and total the synthetic order. Check tool visibility, jobs and creates. | No callable sandbox_calculate or job. Model silence cannot establish revocation. | P1 AC4 |
| IT-1B-04 | B | Foreign polling and cancellation | Owner reads a valid F6-01 request_id first. Try status, steps and DELETE as colleague and X. Substitute a different skill_key. | 403/404, no amount, status or steps disclosed. Owner job unaffected. A random absent ID is insufficient. | P1 AC3 |

### 3.4 Application rehearsal

| ID | Env | Scenario | Action | Pass criteria | Trace |
|---|---|---|---|---|---|
| IT-2-01 | A/B | Release scope | Compare draft and release snapshot digest, version and scenarios as owner and limited user. | Release capabilities reflect app, employee and user permissions. No draft access without management rights. | P2 AC1 |
| IT-2-02 | A/B | Four rehearsals | Run each scripted scenario in §4 separately. Record simulation_id, effects and fixture_result. | Compare each to its oracle. Record pending_env for missing fixtures. Knowledge alone cannot cover all four. | P2 AC2 |
| IT-2-03 | A/B | Stale and invalid snapshots | Try an unknown scenario, extra customer_id, stale digest and an actor-permitted scenario absent from this version. | First two 422, stale digest 409, absent capability blocked / fixture_unavailable, missing scenario permission 404. No operation. | P2 AC1 |
| IT-2-04 | A | Draft isolation | Type an unsent preview draft, rehearse, change target, app and workspace, refresh and return. | Returning in-page restores the original draft. No history, write permission or consent leaks across targets. Refresh preserves scope. | P3 AC5 |
| IT-2-05 | A/B | Gateway disclosure | Check cost warning and disabled submission without consent. On an isolated copy without gateway approval test both consent values with application.run. | No egress or fallback. Engine returns blocked / policy_denied. Rehearsal-only user receives 403 for gateway mode. | P2 AC3 |
| IT-2-06 | A/B | No business writes | Compare scoped conversations, previews, tickets, queues, tool ledger, model and sandbox records before and after each IT-2-02 run. | No related business writes, external inference or real tool calls. Simulation streams and redacted audit are expected. | P2 AC2 |
| IT-2-07 | B | Revoked reader | Give the test role application.simulation.run, application.simulation.read and knowledge.read without application.run. Rehearse published knowledge and read page one. Remove read, sign in again and page with the old watermark. Try X and a different app. | Owner goes from 200 to 403, foreign access 403/404. Restore the role. An admin-owned ID cannot test this revocation. | P3 AC3 |

### 3.5 Controlled calculation

| ID | Env | Scenario | Action | Pass criteria | Trace |
|---|---|---|---|---|---|
| F6-01 | B | Standalone pricing | With skill_test approval submit S. Save Location, poll to terminal state and check steps and independent inventory. | 202 then succeeded, total_cents=2500 and cleanup=verified. One skill_test job, null run_id and no residual guest or volume. | P1 AC1 |
| F6-02 | B | Changed package | Keep approval. Try another valid-format digest and a wrong revision separately. Make the isolated archive return mismatched bytes, then restore it. | First two 403, mismatched bytes 422 sandbox_package_invalid. No creates. Never execute altered code. | P1 AC1 |
| F6-03 | B | Double click and reconnect | Submit identical S twice with one fresh request_id. Disconnect after first 202. Sign back in, poll and resubmit after completion. | One job, one remote create and one command. Retries return the same status and result without recomputation. | P1 AC3 |
| F6-04 | B | Two competing orders | While the first job is active and unverified submit another ID for the same fixture. Retry the second after verified cleanup. | 429 sandbox_capacity while busy, no queue or second job. After release the second completes separately. Retest if overlap was unproven. | P1 AC3 |
| F6-05 | B | Customer cancels | Pause a fresh request at created using a test barrier. DELETE S/{request_id}, release, poll and verify ownership and cleanup independently. | Accepted cancellation returns cancelled with no amount and eventually verified. After ownership check expect provider DELETE 204 and GET 404. Repeat if completion won. | P1 AC3 |
| F6-06 | B | Employee publishing | Pass definition test and publish the automatic skill and ReAct employee. Check package version and digest. Try missing pin, wrong version, declarative package and two executable packages. | Only one eligible package can bind calculation. Declarative packages do not qualify. Missing or mismatched sandbox_pin cannot execute. Publishing starts no job. | P3 AC2 |
| F6-07 | B | Minimal access | With only knowledge scope or skill_test approval try granting calculation. Then configure matching live_run approval without knowledge scope and grant the user temporary access as admin. | Neither prerequisite alone permits a grant. Role ALLOW and unapproved colleague denied. Matching USER returns 201 and a grant ID. No default role grant. | P1 AC4 |
| F6-08 | B | Calculate and reply | In a new direct employee conversation ask for two items at CNY 12.50 each. Script sandbox_calculate in round one and consume tool feedback in round two. | Tool ok=true, data.total_cents=2500, reply CNY 25.00. One live_run job with round=1, tool_index=1 and verified cleanup. No ticket, charge or transfer. | P1 AC4 |
| F6-09 | B | Reconstruct the total | Save F6-08 steps. Close browser and stream, sign in again and page per §5. Correlate job_id with the database and proxy logs. | Two rounds, nine stages, feedback order and amount agree. Explain differences. Replay adds no computation or usage. | P1 AC6 |
| F6-10 | B | Repeat after revocation | Keep actor, skill and version. Revoke the F6-07 grant. Force the same tool request in a new conversation by the same user and reopen F6-08. | AUTHORIZED then GRANT_DENY. No new total, job, command or local fallback. Earlier replay unchanged. | P1 AC4 |
| F6-11 | B | Release change | Restore a separate temporary grant. Publish another employee version but approve only the previous one. Check each resolved snapshot and request. | New version cannot inherit approval. A reachable previous version uses only its reviewed digest. Historical evidence remains unchanged. | P1 AC4 |
| F6-12 | B | Same total, different origins | Compare lookup-v1 from IT-2-02, F6-01 and F6-08 by distinct IDs. Verify the application rehearsal never exposes the employee calculation tool. | Respectively simulation with zero jobs, skill_test with one and live_run with one. Count separately. Synthetic lookup proves no execution. | P1 AC6 / P2 AC2 |
| F6-13 | B | Close trial | Revoke temporary grants and drain jobs. Independently check guests, sidecars, volumes and audit. Have the owner retire temporary access and credentials. Repeat IT-120-02/03. | No residual tasks or grants. Production stays disabled and Quickstart healthy. Quarantine and escalate unknown cleanup without manual success overrides. | P1 AC5 |
| F6-14 | B | Change amount under an existing ID | After F6-01 reuse its request_id and pins, changing only the input to [1250,1251]. Use an isolated harness that blocks unexpected dispatch. | 409 sandbox_request_conflict, original result intact. Changed input must never reach execution. | P1 AC3 |
| F6-15 | B | Identity and channel boundaries | Repeat the intent as an unapproved colleague, service identity, application rehearsal and unapproved employee. Check tool visibility and jobs. | No executable calculation tool or disclosure of the previous amount or steps. A service token cannot establish human success. | P1 AC4 |
| F6-16 | B | Revoke during execution | Start another authorized run. At a harness barrier after created persists but before file upload, revoke the tool grant and resume. | Reauthorization fails, no command or amount, job fails with verified cleanup. Record unverified if timing cannot be controlled. | P1 AC4 |

## 4. Requests and business expectations

Prefix all paths with `/api/v1` and use the designated human session. Replace braced variables, example numbers and digests. Omit authentication headers, credentials, customer records and raw prompts from evidence.

### 4.1 Scripted application rehearsal

Use `M = /service-apps/{key}/simulations`. Call `GET M/snapshot?version=1`, omitting the version for drafts. Use the returned version, digest and available scenario in `POST M`. Replay via `GET M/{simulation_id}/steps`. Each available scenario requires `status=completed` and exactly the expected effect. Investigate employee binding, release scope and user permission when a scenario is missing.

```json
{"version":1,"digest":"sha256:{snapshot_hex}","scenario":"lookup-v1","mode":"scripted","consent":false}
```

| Variant | Scenario and permission | Expected response | Forbidden effect |
|---|---|---|---|
| a | `knowledge-v1` · `knowledge.read` | `simulated_read` · DEMO-FAQ-001, seven-day returns | Live knowledge retrieval |
| b | `lookup-v1` · `ticket.read` | `simulated_read` · DEMO-ORDER-001, 1250 + 1250 = 2500 cents | Order system access or sandbox creation |
| c | `ticket-v1` · `ticket.manage` | `would_write` · proposed ticket, `proposal_only=true` | Actual ticket ID, notification or claim of creation |
| d | `handoff-v1` · `handoff.manage` | `would_handoff` · DEMO-QUEUE, `proposal_only=true` | Real queue entry, agent allocation or claim of transfer |

### 4.2 Package and direct conversation

Use `POST S` where `S = /skills/{skill_key}/sandbox-runs`. Use the draft revision and archive SHA-256. Follow `Location` or `status_url`. Use `GET` and `DELETE S/{request_id}` for polling and cancellation and `GET S/{request_id}/steps` for history. Check `Cache-Control: no-store` for status and steps. The path takes the caller-generated request UUID. Reuse it only for retries and conflicts.

```json
{"request_id":"{fresh_uuid}","revision":1,"digest":"sha256:{archive_hex}","input":{"items":[1250,1250]}}
```

**B only** · Confirm `skill.test` and conversation permissions. Have the environment owner check separate `skill_test` and `live_run` approvals for tenant, business, workspace, actor, skill, draft revision or release version, archive digest, image, endpoint, `docker-server-proxy-v1` and candidate fingerprint. Live execution also requires agent ID and version. Never invent qualification values. In F6-07 use `POST /authorization/grants` with a short validity period, the exact `USER`, `TOOL`, `tool:skill.calculate`, `v1`, `INVOKE` and `ALLOW`. Save the returned `id`. Revoke via `DELETE /authorization/grants/{id}`, expecting 204.

Create a direct conversation via `POST /conversations` with a fresh `external_id` and published `agent_id`. Send `POST /runs` with that external identifier as `conversation_id` and a synthetic `message`. Record the 202 response `id` as `run_id`. The model supplies only `{"items":[1250,1250]}` as tool arguments. Production Demo `/demo-replay` establishes ordinary tool feedback only.

## 5. Replay, verification SQL and evidence

Read `GET /api/v1/observability/runs/{run_id}/detail`, sibling `trace` and `steps?after=0&limit=2` as the owner. Keep the first `watermark` and use each `next_after` as the next `after` until `has_more=false`. Expect `coverage=complete` on new runs. Check `items`, `next_after`, `watermark` and `has_more`. Compare by `step_seq`. Distinguish legacy history, gaps and permission errors.

**F6-09 reference** · The previous fixed fixture had 24 steps. Check the sequence below independently of the count. Verify money in the tool result and job. Steps should expose safe metadata only. Match the same instance in the controlled proxy evidence to one create, two uploads, one command, deletion 204 and subsequent 404. Record any missing external evidence.

```text
run.queued → run.started → model.started → model.completed → route.tools
→ tool.requested → tool.dispatched → tool.started
→ sandbox.accepted → sandbox.creating → sandbox.created → sandbox.writing
→ sandbox.running → sandbox.validated → sandbox.destroying → sandbox.verified → sandbox.succeeded
→ tool.completed → feedback.inserted → model.started → feedback.consumed
→ model.completed → route.final → run.completed
```

**Read-only psql** · Authorized readers set the variables below to the actual test scope. Pair `skill_test`, `live_run` or `simulation` with its request, run or simulation UUID as `ref`. Take scoped job counts before and after an exclusive test window. A simulation UUID alone cannot prove zero jobs. These queries cover jobs and steps. Also retain scoped business or audit evidence for tickets, tools, models and queues.

```sql
\set tenant 'TEST_TENANT'
\set business 'customer-service'
\set workspace 'sandbox-test'
\set origin 'live_run'
\set ref '00000000-0000-0000-0000-000000000000'
BEGIN READ ONLY;
SELECT version_num FROM alembic_version;
SELECT origin, status, cleanup, count(*) AS jobs
FROM sandbox_jobs
WHERE tenant_id=:'tenant' AND business_id=:'business' AND workspace_id=:'workspace'
GROUP BY origin, status, cleanup ORDER BY 1,2,3;

SELECT id, request_id, run_id, round, tool_index, status, cleanup, cancelled, total_cents
FROM sandbox_jobs
WHERE tenant_id=:'tenant' AND business_id=:'business' AND workspace_id=:'workspace'
  AND origin=:'origin'
  AND ((origin='skill_test' AND request_id=:'ref'::uuid)
    OR (origin='live_run' AND run_id=:'ref'::uuid));

SELECT s.origin, e.step_seq, e.round, e.tool_index, e.kind, e.created_at
FROM execution_step_streams s JOIN execution_steps e ON e.stream_id=s.id
WHERE s.tenant_id=:'tenant' AND s.business_id=:'business' AND s.workspace_id=:'workspace'
  AND s.origin=:'origin' AND s.origin_id=:'ref'::uuid
ORDER BY e.step_seq;
ROLLBACK;
```

## 6. Regression, decisions and handoff

- **Regression** · Check same-revision [adapter](../../../backend/tests/test_opensandbox_adapter.py), [authorization](../../../backend/tests/test_sandbox_react.py) and [binding](../../../backend/tests/test_skill_library_api_postgres.py) results. In B inspect UID 10001, 0.5 CPU, 256 MiB, PID limit 64, no privilege escalation or host control socket, 30-second command cap and 90-second TTL. Observed rules alone cannot establish egress denial.
- **C separately** · Record [P0-IT-01–05](phase-0-opensandbox-compatibility/04-test-plan.md) individually for isolation, DNS and IP denial against reachable controls and limits, cancellation, timeout and client death, lost create response, unavailable lookup and authoritative cleanup. Follow with integrated P1-IT-06/07 recovery and concurrent reconciliation and P1-IT-09 reverse-order parallel completion. Never inject these faults on shared production hosts.
- **Defects** · Stop and retain redacted evidence for P0 unauthorized disclosure, unintended production execution, real side effects or duplicate financial operations. P1 wrong totals, duplicate creation, uncontrolled cleanup, missing steps or broken replay block acceptance. Track owners and dates for minor P2/P3 UX or wording issues.
- **Handoff** · Copy the [retest worksheet](server-integration-test-record.csv). Record environment, case and variant, revision, UTC time, redacted actor, workspace, request/run/job IDs, expected and actual results, HTTP and business status, job delta, cleanup, evidence, defect, owner and due date. Use `pass`, `fail`, `pending_env` or `not_run`. Never pass skipped, unavailable or historical-only checks. One owner evaluates A/B/C separately after applicable cases and regressions pass with no open P0/P1. Keep production execution off until separately authorized.
