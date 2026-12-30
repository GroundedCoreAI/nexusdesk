# Sandbox v2 · Phase 8 · Optimize allocation with optional clean standby — Goals

> Proposed · 2026-12-27 · P1 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2.1, 4.1, 5 · [Roadmap](../README.md)

## Problem

Cached image starts still pay creation cost. Pooling only helps if that cost dominates the observed wait.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Measurement — P50 and P95 dimensions are interpretable, user wait is separate and Quickstart keeps zero idle |
| G-2 | Single-use standby — One owner, no preloaded user material, used instance destroyed and never reissued |
| G-3 | Pool exhaustion — No duplicate instance, no bypass of quota and no user data in a disputed instance |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Segmented timing report and a decision to retain zero idle or enable a bounded trial | No v2 evidence for this scope | Reduce idle wait without reusing user instances or hiding capacity costs. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md).
- Deliverable: Segmented timing report and a decision to retain zero idle or enable a bounded trial.
- Outside this phase: Persistent user containers, generic S3 mounts and guaranteed latency commitments.
- Main risk control: Reconcile every idle, claimed, draining and unknown instance against the shared budget. No completed instance returns to idle.
- Schedule after dependency review. No timing estimate is a release condition.
