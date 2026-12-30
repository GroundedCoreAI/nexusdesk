# Sandbox v2 · Phase 3 · Mediate inference and external actions — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess scoped provider usage and independently authorized MCP receipts. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 2](../phase-2-ownership-recovery/05-acceptance-plan.md).

Environment · Two tenants, private TLS endpoints, scripted streaming provider, mock business service and synthetic secret markers. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Stream a synthetic answer then attempt a different model and tenant | Only the allowed request reaches the provider and usage is attributed to the correct Run | AC-1 | P3-IT-01 |
| A2 | Request an approved mock write twice, then edit its parameters | One effect, one durable receipt and a fresh approval required for changed parameters | AC-2 | P3-IT-02 |
| A3 | Revoke mid-turn and inspect observer and tool receipts | No subsequent authorized call, direct management access or late publication | AC-3 | P3-IT-03 |

## 4. Manual check

A2 · Inspect the approval summary for target and arguments without credential values.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Inspect requests, logs, artifacts and child environments. No upstream or management key appears. Simulation and replay issue zero live operations | P3-CM-01 |
| C2 | Revoke active grants, stop issuing scoped identities and drain in-flight requests. Reconcile outstanding business receipts. Never restore direct provider access for sandbox clients. | P3-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
