# Sandbox v2 · Phase 5 · Deliver private files and office outputs — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 4.1 · [Roadmap](../README.md)

## Problem

Attachments already support database originals and optional S3 archival. ExecutionResult has an artifacts field but no complete remote delivery path.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Scoped inputs — Only selected verified files appear. No bucket mount or inherited access. Revocation stops transfer |
| G-2 | Output quality — Workbook total equals 25, other files render legibly and invalid output has no public reference |
| G-3 | Versioned delivery — V1 hash unchanged, V2 contains the chart, cross-user read denied and retry publishes once |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| CSV to verified workbook to authorized next-Run edit on both stores | No v2 evidence for this scope | Generate a verified editable workbook and reuse its exact version after instance destruction. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 4](../phase-4-remote-cli/05-acceptance-plan.md).
- Deliverable: CSV to verified workbook to authorized next-Run edit on both stores.
- Outside this phase: Bucket mounts, expanded attachment limits and persistent user home directories.
- Main risk control: Migrate both fresh and existing fixtures. Verify no bucket credentials, foreign attachment or deleted version in the workload or download response.
- Schedule after dependency review. No timing estimate is a release condition.
