# Phase 3 · Line C acceptance record

> Developer verification complete, full acceptance pending · 2026-12-27 · [Acceptance plan](05-acceptance-plan.md) · [Test evidence](06-test-report.md)

## 1. Scope and responsibility

Codex performed a local developer check. The [Phase 2 record](../phase-2-ownership-recovery/07-acceptance-report.md) still requires live SDK evidence. No production or untrusted execution was enabled.

## 2. Environments

| Environment | Scope |
|---|---|
| Docker PostgreSQL, synthetic adapters, local TLS | A1–A3, C1–C2 within the platform boundary |
| Retained Quickstart 46437 | Only app replaced. PostgreSQL ddfb497cc10e and mock-business 57cd7eb3e90e retained. All healthy. Migration and isolated transaction verified. |

## 3. Functional evidence

| ID | Decision | Evidence |
|---|---|---|
| A1 | Local pass | P3-IT-01. Budget and provider key isolation verified against the scripted stream. |
| A2 | Local pass | P3-IT-02. One committed reservation per tenant and operation. Only the trusted service can approve or reconcile. |
| A3 | Partial, pending_env | P3-IT-03. Rejection, cancellation and final publication fence passed. Sidecar enforcement and remote interrupt remain unobserved. |

Manual A2 inspection covered the fixture target fixture/A and amount 3. The digest binds the attempt, tool, version, risk, schema, target, arguments and operation. The receipt stores the digest and approval reference without argument values. No live approval UI was exercised.

## 4. Hard gates

| ID | Decision | Evidence |
|---|---|---|
| C1 | pending_env | P3-CM-01 covers platform data. Inspect actual remote environment, files and egress before release. |
| C2 | Local pass | P3-CM-02. Stop admission on all replicas, drain issued authority, keep the original recovery worker running and reconcile unknown operations. |

## 5. Outstanding items

| ID | Owner and due point | Evidence needed |
|---|---|---|
| L1 | Lines A/B/C before remote acceptance | Qualified host, workload image, verified egress, interruption receipts and a sandbox-originated inference call. |
| L2 | Platform integrator before enabling business tools | Supply the reviewed target authorization and business receipt adapter and bind the trusted approval workflow. Repeat against isolated business fixtures. |

## 6. Decision

Full Phase 3 acceptance remains pending. Keep the feature disabled. A core maintainer must review authorization, credentials, migration and execution boundaries. Production routing and untrusted tenant execution require separate authorization.

| Owner and executor | Date | Target | Evidence |
|---|---|---|---|
| Codex, developer self-check | 2026-12-27 | 64e507ad plus working tree, image 628e5f48f0ac | [Test report](06-test-report.md), L1–L2 |

## 5. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | Pass (synthetic upstream) | 266 passed run including `test_sandbox_gateway.py` budget/audience/tenant checks |
| A2 | Pass (synthetic business handler) | One committed reservation per tenant/operation; parameter tampering denied |
| A3 | Partial / pending_env | Platform revocation and publication fence passed; live sidecar enforcement and remote interrupt unobserved |
| C1 | Pass (local container boundary) | No upstream/management key in workload env, no docker.sock or bucket mount, default-deny egress confirmed (`DENIED URLError`) |
| C2 | `pending_env` | Live grant revocation/drain belongs to Phase 9 |

**Blocking issue in this phase:** ISS-03 **P0-BLOCKER (production routing)** — live proxy/sidecar/interrupt evidence absent; production routing remains disabled. **Decision: local platform checks pass, full phase not passed.**

## Local retest addendum · 2026-12-27

ISS-03 remains open for live inference, MCP enforcement and revocation. Synthetic App Server controls do not qualify the private gateways. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-03 remains P0-BLOCKER for production routing.** Synthetic App Server controls passed locally (`interaction_trial.py` 6/6 scenarios) but do not substitute for live inference proxy, MCP sidecar enforcement, mid-stream revocation or concurrent-turn evidence.
- Local platform checks: 268 passed, 0 skipped; container-level isolation confirmed.
- **Decision: unchanged — full Phase 3 acceptance blocked pending real-server gateway enforcement.**

**2026-12-29 round 3:** local checks re-passed (278 targeted tests, synthetic controls). Server follow-up confirms the 120 workload still cannot reach the 129 model/MCP private listeners (TCP timeout) and no live provider call or business Run was authorized. **ISS-03 P0-BLOCKER remains open; production routing stays disabled.**


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The 120 workload reached both 129 listeners over TLS (204 readiness, 403 anonymous operations). ISS-03 still requires live authorized enforcement.

**Independent QA verification · 2026-12-29 22:25:** 129 worker probe `configuration_required`, 0 tool calls in gateway observability, account/file isolation verified. **ISS-03 P0-BLOCKER unchanged**; TLS reachability does not constitute live authorized provider/MCP enforcement, so production routing remains closed.

**[Engineering retest after 22:25 QA](../line-f-integration/09-consolidated-process-report.md)** — The private relay tests are reproducible on 129. Both gateways returned 204 for readiness and 403 for anonymous operations from 120. No business grants were issued.

**Independent live business acceptance · 2026-12-30:** scoped model/MCP gateway use verified through real business Runs and approval-bound single `pwd`; cross-account isolation passed. **ISS-03 remains open** for full live revocation, concurrent turns and untrusted-tenant enforcement; untrusted execution stays closed pending independent review.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace scoped MCP table read, `export_workbook` and approve/deny/cancel passed; MCP tool-call guidance improved and engineering retest passed. **Decision: scoped QA governance passed; ISS-03 residual P0-BLOCKER unchanged** for live revocation, concurrent turns, general shell escalation and untrusted-tenant enforcement.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** real Codex + MCP tool calls, approval-bound `inspect_project_directory` and account/workspace isolation passed. **Decision: scoped QA governance passed; ISS-03 residual P0-BLOCKER unchanged.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** scoped tool authority, approval isolation and revocation fencing passed. **Decision: scoped QA governance passed; ISS-03 residual P0-BLOCKER unchanged.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** scoped operator authority and redaction passed; no additional role grant. **Decision: scoped QA governance passed; ISS-03 residual P0-BLOCKER unchanged.**
