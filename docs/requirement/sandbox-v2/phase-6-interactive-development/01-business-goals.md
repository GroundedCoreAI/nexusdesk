# Sandbox v2 · Phase 6 · Support App Server and project continuity — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 5, 6 · [Roadmap](../README.md)

## Problem

App Server uses local duplex process I/O. Restoring conversation state alone does not restore edited files.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Duplex turns — Correct turn receives the control exactly once, no silent protocol switch |
| G-2 | Project execution — Failure is visible, corrected tests pass and the exported changes reproduce the edit |
| G-3 | Resume — Previous edits persist, unauthorized sessions fail and runtime secrets are absent |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| A resumed coding session with reproducible changes and no inherited credentials | No v2 evidence for this scope | Continue a software project in a fresh sandbox while preserving interactive approval and interruption. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md) and confirmed Phase 0 duplex support.
- Deliverable: A resumed coding session with reproducible changes and no inherited credentials.
- Outside this phase: Long-lived personal containers, raw home backups and unrestricted package installs.
- Main risk control: Check tenant and version binding on every restore. Neither approval messages nor session snapshots contain upstream keys or reusable tokens.
- Schedule after dependency review. No timing estimate is a release condition.
