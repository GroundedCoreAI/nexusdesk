# Sandbox v2 · Phase 0 · Qualify the remote protocols — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Problem

Existing evidence covers a fixed offline script returning total_cents. The local adapters rely on process pipes.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Isolation — Only the approved endpoint works and no management credential reaches the workload |
| G-2 | CLI transport — One correct file and exit, cancellation stops children and both instances are verified absent |
| G-3 | Duplex feasibility — Evidence identifies a usable duplex route or documents a blocked route with no local or CLI substitution |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Separate CLI and duplex verdicts with capability gaps | No v2 evidence for this scope | Identify which Codex protocols can safely run in a disposable instance. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: Independent fixture.
- Deliverable: Separate CLI and duplex verdicts with capability gaps.
- Outside this phase: Customer workloads, production credentials and routing changes.
- Main risk control: Reconcile observed instance IDs with test intents. An unrelated sentinel must survive all fault cases.
- Schedule after dependency review. No timing estimate is a release condition.
