# Sandbox v2 · Phase 2 · Own and recover sandbox attempts — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Problem

Migration 0114 limits a deployment to one unverified calculation. Codex needs separate attempts and recovery.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Reservation — One create receipt for the winning attempt, no instance for a cancelled queue entry |
| G-2 | Uncertain effects — No second create or repeated effect, no sentinel deletion, stale epoch rejected |
| G-3 | Termination — One terminal event. Capacity returns only on confirmed absence, with no late result |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Attempt and cleanup ledger with admission and recovery evidence | No v2 evidence for this scope | Assign each execution one owner and preserve safe cleanup through faults. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 1](../phase-1-deployment-images/05-acceptance-plan.md).
- Deliverable: Attempt and cleanup ledger with admission and recovery evidence.
- Outside this phase: Changing offline reservations, adding a container scheduler or pooling.
- Main risk control: Migrate clean and populated databases. Preserve the 0114 index and verify a stale worker cannot finalize another attempt.
- Schedule after dependency review. No timing estimate is a release condition.
