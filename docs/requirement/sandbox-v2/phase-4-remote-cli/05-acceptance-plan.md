# Sandbox v2 · Phase 4 · Run Codex CLI remotely and measure readiness — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2.1, 3, 5 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess first controlled remote CLI trace and end-to-end startup timeline. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 3](../phase-3-model-tool-authority/05-acceptance-plan.md).

Environment · Pinned image, real SDK, synthetic model and scoped Skill, Worker and Run Inspector. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Run a Python edit and test, interrupt a second run, then disconnect Server | Correct exit and ordered events, cancellation verified and zero local spawns | AC-1 | P4-IT-01 |
| A2 | Stage a signed-off Skill then change its digest and remove one required binary | Only validated Skill files reach the attempt and blocked variants never execute | AC-2 | P4-IT-02 |
| A3 | Compare cached small-input and delayed-model executions in Run Inspector | First response delay changes the model metric without inflating readiness. No raw prompt in events | AC-3 | P4-IT-03 |

## 4. Manual check

A3 · Check localized queue, preparation and service failure labels and ensure the model delay is distinct.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Observe host and sandbox processes. Codex and every child run inside the bound instance. Disabled and failed remote routes never use the local runner | P4-CM-01 |
| C2 | Disable new Codex attempts, retain cleanup and historical event readers. Restore only a previously qualified remote image. Other engines keep their registrations. | P4-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
