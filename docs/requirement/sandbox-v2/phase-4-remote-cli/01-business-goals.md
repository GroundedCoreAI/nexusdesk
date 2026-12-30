# Sandbox v2 · Phase 4 · Run Codex CLI remotely and measure readiness — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2.1, 3, 5 · [Roadmap](../README.md)

## Problem

CodexCliAdapter uses local RuntimeHost, a local home and a read-only launch policy. Remote execution needs scoped file writes and real state events.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Remote CLI — Correct exit and ordered events, cancellation verified and zero local spawns |
| G-2 | Skills and capabilities — Only validated Skill files reach the attempt and blocked variants never execute |
| G-3 | Readiness — First response delay changes the model metric without inflating readiness. No raw prompt in events |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| First controlled remote CLI trace and end-to-end startup timeline | No v2 evidence for this scope | Run a bounded coding task in an exclusive sandbox and explain user-visible wait time. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 3](../phase-3-model-tool-authority/05-acceptance-plan.md).
- Deliverable: First controlled remote CLI trace and end-to-end startup timeline.
- Outside this phase: Interactive App Server, production activation and automatic fallback.
- Main risk control: Observe host and sandbox processes. Codex and every child run inside the bound instance. Disabled and failed remote routes never use the local runner.
- Schedule after dependency review. No timing estimate is a release condition.
