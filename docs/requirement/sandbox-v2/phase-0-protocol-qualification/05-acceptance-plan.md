# Sandbox v2 · Phase 0 · Qualify the remote protocols — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess separate CLI and duplex verdicts with capability gaps. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

Independent fixture.

Environment · Dedicated Linux Docker host, isolated gateway, synthetic model, SDK 1.3.1 and CLI 0.177.0 as trial inputs. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Create a candidate and check the permitted model fixture and prohibited peer path | Only the approved endpoint works and no management credential reaches the workload | AC-1 | P0-IT-01 |
| A2 | Run a fixed file task, observe an event before exit, then cancel a second run | One correct file and exit, cancellation stops children and both instances are verified absent | AC-2 | P0-IT-02 |
| A3 | Round-trip an approval and interruption, then drop the channel | Evidence identifies a usable duplex route or documents a blocked route with no local or CLI substitution | AC-3 | P0-IT-03 |

## 4. Manual check

A3 · Confirm a blocked duplex verdict names the missing behavior and does not claim App Server support.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Reconcile observed instance IDs with test intents. An unrelated sentinel must survive all fault cases | P0-CM-01 |
| C2 | Remove only owned trial instances after verification. Invalidate the candidate evidence on any pin change. Keep unsupported protocols closed. | P0-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
