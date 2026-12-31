# Phase 1 · Execution isolation tests

> Status · Phase 1A implemented locally. Phase 1B onward and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-6 and AC-1–AC-6](02-requirements.md), [design](03-technical-design.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Make database-only ReAct replay a mandatory acceptance condition.<br>
> Revised · 2026-12-19 · Trace Phase 0 evidence, restart polling and independent Skill step reads. See the [task breakdown](08-implementation-breakdown.md).
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## 1. Scope and principles

Test ungranted, explicitly granted, revoked, unavailable and rollback states. Assert denial before spawn and after ownership changes. Simulate deadlines using a clock. Use real container evidence for enforced limits.

## 2. Environments and fixtures

| Environment | Purpose |
|---|---|
| Unit | Fake clock, SDK and authorization decisions |
| Disposable PostgreSQL and S3-compatible store | Two tenants and sibling workspaces, draft and published pins, synthetic order lines |
| Docker Desktop | Development wiring only. No network acceptance credit. |
| Dedicated Linux Docker node with isolated OpenSandbox | Approved fixture image, dummy credentials outside the job, bounded control checks and recovery |

## 3. Unit cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P1-UT-01 | Change scope, permission, digest, metadata, path or revision | Deny before SDK dispatch. | FR-1, AC-1 |
| P1-UT-02 | Omit endpoint, authentication, grant, image pin or required limit | Zero local or container starts. | FR-2, FR-5, AC-2 |
| P1-UT-03 | Invalid schema, excess streams, stale approval and duplicate key | Stable failure, no raw data, no duplicate execution. | FR-2, FR-3, AC-3 |
| P1-UT-04 | Alter tool mapping or revoke access before result | No unapproved schema, invocation or result. | FR-4, AC-4 |
| P1-UT-05 | Substitute a protocol test double and exercise cancel-before-create, timeout, missing controls and unknown IDs | Stable outcomes, no SDK types in public payloads, no cross-backend handle use or retry. | FR-3, FR-5, AC-3, AC-5 |
| P1-UT-06 | Advance a fake clock through verification failures, delayed creation and expiry. Race two pollers. | Retries after 1, 2 and 4 seconds respect deadlines. One count per round, minimum 10 seconds between counts. No time-only release or duplicate claim. | FR-3, AC-3 |
| P1-UT-07 | Resolve an unsupported dependency, change a digest mid-run, exhaust the tool budget during setup | Reject unavailable imports without installation. Preserve the original pin. No execution with zero remaining budget. | FR-2, FR-4, AC-2, AC-4 |

## 4. Integration cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P1-IT-01 | Submit two line items of 1250 cents, then replace the object or detach it | Approved fixture returns 2500 cents. Altered input binding refused. Definition release evidence unchanged. | FR-1, AC-1 |
| P1-IT-02 | Inspect container and run bounded file, network, identity, SDK file transfer, DNS and direct-IP denial, and quota fixtures | Limits effective, no shared files, scratch bounded, no control socket, outbound connection or canary. | FR-2, AC-2 |
| P1-IT-03 | Concurrent duplicate, explicit cancellation, deadline, overflow, disconnect, client crash, upstream TTL expiry and failed destruction | At most one start per key. Correct terminal state, quarantine when needed, no unrelated cleanup. | FR-3, AC-3 |
| P1-IT-04 | Invoke with allowed agent, foreign workspace, revoked grant and cancelled parent | Exactly one authorized data result. No tool effect or cross-scope visibility. | FR-4, AC-4 |
| P1-IT-05 | Roll forward from 0112, exercise grant and revocation, then roll back with active job | Drain or quarantine safely. Old app works with retained tables. No unsupported fallback. | FR-5, AC-5 |
| P1-IT-06 | P0-1. Drop a real successful create response. Test matching metadata across pages, delayed visibility, multiple or foreign matches, missing filters and lost handle persistence. | Exactly one upstream create, zero script replays, no foreign deletions. Verify one match by ownership or hold capacity until TTL plus margin and authoritative absence. Escalate when impossible. | FR-3, AC-3 |
| P1-IT-07 | P0-2. Interrupt destroy acknowledgement and inspection. After process loss, race authorized status GETs for the same due job alongside unauthorized and steps GETs. Expire a claim and deliver a stale result. Admit another Skill with spare test capacity. | One owner per due round. No SDK call from losing, unauthorized or steps reads. No stale overwrite or script replay. A single fault alerts only the job. Three spaced failed rounds pause the affected workspace Skill. Verified post-expiry absence reopens it automatically. Uncertainty retains its slot without altering the failed outcome. | FR-3, AC-3 |
| P1-IT-08 | Compare asynchronous draft submission, disconnect, poll and cancellation with synchronous ReAct calls under tight parent and tool deadlines. | 202 and Location, authorized redacted polls, cancellation persisted. No false success or stale agent data. Capture per-instance full lifecycle P95 separately from functional assertions. | FR-1, FR-3, FR-4, AC-1, AC-3, AC-4 |
| P1-IT-09 | Persist two rounds, two parallel tools completed in reverse order, one sandbox and two observations. Close the browser. Reopen by Run ID with a fresh reader and clean client, using only PostgreSQL for history. Disable SSE and external execution. | Compare with an independent fixture oracle. Require completion O2 then O1, insertion O1 then O2, both consumed in round two, every sandbox stage, cleanup, terminal state, timing and usage. Assert zero new model, tool or sandbox calls and zero usage delta. | FR-6, AC-6 |
| P1-IT-10 | Denial, cancellation, duplicate delivery, stale lease, database failure, client death and late cleanup | One record per delivery, explicit gaps, no terminal mutation or extra public events. | FR-6, AC-6 |
| P1-IT-11 | Page beyond 200 steps during inserts, reconnect, prune, revoke access and change scope. Call `GET /skills/{skill_key}/sandbox-runs/{request_id}/steps` across actors and repeated IDs in different origins. Exercise historical Codex. | Only the owned stages, no fabricated Run or provider call. No skips within the watermark. Recheck grants, mark gaps and keep old UI. No payload leaks or artificial rounds. | FR-6, AC-6 |

## 5. Common checks

| ID | Check | Expected | Trace |
|---|---|---|---|
| P1-CM-01 | Upgrade to steps alone, then jobs. Check nonempty downgrade and deletion | Single head, all three step origins usable before jobs, evidence preserved and no orphaned active job. | FR-3, FR-6, AC-3, AC-5, AC-6 |
| P1-CM-02 | Read/cancel across scopes, inspect audit, traces and UI | No foreign access, secrets, raw payload or misleading success. | FR-1, FR-3, FR-6, AC-1, AC-3, AC-6 |
| P1-CM-03 | App and OpenSandbox defaults, invalid TLS, revoked image, native package policy | Gates independent, invalid deployment closed, no unapproved staging in pilot. | FR-4, FR-5, AC-4, AC-5 |
| P1-CM-04 | Record pinned Linux versions, sidecar policy and reachable control targets. Test DNS and direct-IP denial, private endpoints and limits. | Dedicated Linux evidence mandatory. Unsupported controls refuse launch. Repeat on Kata before future adoption. | FR-2, FR-5, AC-2 |

Split P1-IT-06 into two evidence sets. Reuse [Phase 0 P0-IT-03 through P0-IT-05](../phase-0-opensandbox-compatibility/04-test-plan.md#4-integration-cases) for the SDK trial. Before product integration, use only the pinned upstream SDK with a synthetic correlation ID to observe filtering, dropped responses, positive TTL and independent expiry evidence. Record unsupported features explicitly. Repeat after integration to assert durable intent, lost handle writes, no replay and capacity retention in NexusDesk. Run P1-IT-07 on the integrated application.

For P1-IT-08, collect baseline timing via SDK before integration and repeat inside the actual tool budget after integration. Separate cache-hit and pull cohorts, count errors and timeouts, and compute the nearest-rank P95 on completed fresh-instance totals from create start through confirmed teardown. Include write, run, destroy and inspection spans. Report unmeasured data honestly. Calibrate 30-second command and 90-second TTL settings without introducing a latency or sample-count gate.

Repeat the real integration cases on a compatible host before a future CubeSandbox rollout. A test double proves only interface separation. No CubeSandbox acceptance is claimed for Phase 1.

## 6. Regression scope

Under `backend/tests/` include `test_run_inspector.py`, `test_execution_governance_observability_postgres.py`, `test_execution_r19_replay_terminal.py`, `test_execution_sandbox.py`, `test_agent_execution_phase4_runtime_host.py`, `test_skill_package_importing.py`, `test_skill_library_api_postgres.py` and `test_service_application_v2_preview_api.py`. Exercise localized UI, ordinary definition tests, publish, known Codex pins and tool authorization.

## 7. Severity and exit

P0 covers escape, cross-scope disclosure, data loss or unexpected business effects. P1 covers failed limits, grants, cleanup, authorization or outcomes. Both require a fix and regression. Track nonblocking P2 usability and P3 copy issues with owner and due date. Require passing applicable cases and regressions, unchanged baseline behavior and no open P0/P1. Capacity, latency, CI provenance and historical samples are outside acceptance.
