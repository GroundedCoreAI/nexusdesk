# Sandbox v2 · Phase 9 · Rehearse remote-only cutover and rollback — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2, 5, 6 · [Roadmap](../README.md)

## Problem

The app image still carries a local CLI and rollout settings reference local or Docker execution.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Cutover — No app-side Codex binary or spawn, unrelated ReAct remains available |
| G-2 | Recovery — No duplicate side effect, no lost record and a disabled route if no qualified release exists |
| G-3 | Release controls — Only scoped attempts dispatch. Calculation contract preserved, no new simulation or replay calls |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Remote-only deployment rehearsal, rollback record and scope-specific release recommendation | No v2 evidence for this scope | Remove local Codex launch from the supported deployment while preserving unrelated services and recoverability. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 6](../phase-6-interactive-development/05-acceptance-plan.md).
- Deliverable: Remote-only deployment rehearsal, rollback record and scope-specific release recommendation.
- Outside this phase: Production enablement by acceptance alone, deletion of other engines and automatic failover.
- Main risk control: Prove host process inventory, applied resource and egress limits, independent rollback, historical reads and no wider grants after upgrade.
- Schedule after dependency review. No timing estimate is a release condition.
