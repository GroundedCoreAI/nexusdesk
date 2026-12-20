# Phase 0 · Compatibility test plan

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-4 and AC-1–AC-3](02-requirements.md), [SDK procedure](03-technical-design.md)
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## 1. Scope and principles

Qualify one pinned upstream deployment with synthetic fixtures. Use independent observations for enforcement and cleanup. Distinguish a control failure from a missing environment.

## 2. Environments and fixtures

Use an isolated Linux Docker node, official client, disposable test credentials, two separate fixture identities, a private fault-injection proxy and controlled reachable domain and IP targets. Use a separately owned sentinel outside the pilot slot for the metadata check. Its owner removes it before the exclusive zero-active fallback window. Never raise the application concurrency limit for this probe. Desktop checks cover wiring only.

## 3. Unit cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P0-UT-01 | Compare candidate manifests with a missing pin, policy, endpoint credential or finite TTL. | Identify each invalid combination before submission. No secret in the handoff. | FR-1, FR-4, AC-1 |
| P0-UT-02 | Classify synthetic inventory with one owned, foreign, multiple, partial, late and empty results. | Only one proven owned match permits destruction. Expiry without proof remains unknown. | FR-2, AC-2 |

## 4. Integration cases

| ID | Case | Expected | Trace |
|---|---|---|---|
| P0-IT-01 | Test both endpoint paths with valid and invalid identities. Write, run and inspect a standard-library fixture, then check a fresh instance. | Valid result of 2500 cents. Unauthorized requests fail. No previous files, host socket, mounts or secret canary. | FR-1, FR-4, AC-1 |
| P0-IT-02 | Verify reachable controls, then test domain and direct-IP denial, non-root identity, CPU, memory, PID, writable storage and bounded streams. | Linux evidence demonstrates each effective limit and both denials. A missing policy blocks eligibility. | FR-1, FR-4, AC-1 |
| P0-IT-03 | Cancel, exceed deadline, interrupt destroy acknowledgement and kill the SDK client separately. | Observer verifies explicit termination or actual TTL removal. Client close or timeout alone never counts. | FR-2, AC-2 |
| P0-IT-04 | Drop a successful create response. Query paginated metadata with a foreign sentinel. Compare against authoritative inventory. | Count exactly one create and zero script calls. Record actual filter behavior. Never delete a foreign or ambiguous match. | FR-2, AC-2 |
| P0-IT-05 | Disable filtered lookup. Compare early empty and partial reads to complete post-bound inventory and exclusive-deployment proof. | No blind retry or early release. Confirm an authoritative fallback after latest possible acceptance plus TTL and margin. Escalate unresolved cases. | FR-2, AC-2 |

## 5. Common checks

| ID | Check | Expected | Trace |
|---|---|---|---|
| P0-CM-01 | Reconcile all test instances, remove test access and compare application config, grants, dependencies and schema. | No residual instance or application drift. Redacted evidence identifies the exact configuration and any failed control. | FR-3, FR-4, AC-3 |
| P0-CM-02 | Compare the handoff with actual candidate, recovery evidence and scope. | Matching pins, fallback, restrictions and repeat conditions. Record available timing observations separately. | FR-3, AC-3 |

## 6. Regression scope

Repeat affected controls after candidate changes. Check that no application provider, Quickstart service or production routing changed. The integrated request, reservation and ReAct checks belong to [Phase 1](../phase-1-execution-isolation/04-test-plan.md).

## 7. Severity and exit

P0 covers escape, exposure and foreign deletion. P1 covers uncontrolled execution, failed enforcement, duplicate dispatch or unresolved cleanup. Fix and retest both. Track minor usability and documentation issues as P2/P3 with owner and due date. Require passing applicable functional cases and regressions with no open P0/P1. Record each result, test location, environment and evidence in `06-test-report.md` after execution. P95, sample count, CI and historical data have no bearing on the decision.
