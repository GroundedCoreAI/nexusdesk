# Sandbox v2 · Phase 7 · Extend tools under scoped policies — Goals

> Proposed · 2026-12-27 · P1 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 3, 5 · [Roadmap](../README.md)

## Problem

The common image cannot safely imply unrestricted web or dependency access.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Browser and research — Approved page and source are traceable, denied destination receives no request |
| G-2 | Media — Known text and playable clip delivered, no partial file after cancellation |
| G-3 | Dependencies — Only the pinned fixture installs in scope, with no persistence or extra network grant |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Reproducible research, media and package policy evidence | No v2 evidence for this scope | Research authorized pages and transform media without widening permissions. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md).
- Deliverable: Reproducible research, media and package policy evidence.
- Outside this phase: General internet access, unattended business writes and arbitrary system installs.
- Main risk control: Inspect DNS and egress receipts. Denied destinations have zero application requests. Offline calculations stay offline.
- Schedule after dependency review. No timing estimate is a release condition.
