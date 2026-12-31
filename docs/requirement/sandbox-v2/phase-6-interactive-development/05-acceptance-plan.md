# Sandbox v2 · Phase 6 · Support App Server and project continuity — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 5, 6 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess a resumed coding session with reproducible changes and no inherited credentials. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 5](../phase-5-files-office/05-acceptance-plan.md) and confirmed Phase 0 duplex support.

Environment · Authenticated relay, two isolated project fixtures, pinned Git, Python and Node toolchain, two owners. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Initialize, start, approve, interrupt and disconnect two concurrent turns | Correct turn receives the control exactly once, no silent protocol switch | AC-1 | P6-IT-01 |
| A2 | Edit sample Python and Node projects and run one failing then corrected test | Failure is visible, corrected tests pass and the exported changes reproduce the edit | AC-2 | P6-IT-02 |
| A3 | Destroy the original sandbox and resume the approved project in a different instance | Previous edits persist, unauthorized sessions fail and runtime secrets are absent | AC-3 | P6-IT-03 |

## 4. Manual check

A3 · Verify that a user can identify the restored version and cannot mistake a stale approval for an active request.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Check tenant and version binding on every restore. Neither approval messages nor session snapshots contain upstream keys or reusable tokens | P6-CM-01 |
| C2 | Drain interactive turns and disable the protocol. Retain readable project versions. Explicitly chosen CLI tasks may run independently, never as a hidden protocol switch. | P6-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
