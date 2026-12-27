# Employee teams · requirements

> Status — Proposed · Created 2026-12-13 · Basis — 01-business-goals

## User stories
US-1 An administrator can distinguish membership from execution eligibility. US-2 An operator knows who will receive the task. US-3 A reader can inspect past work after a configuration change.
## Functional requirements
| ID | Requirement | Acceptance |
|---|---|---|
| FR-1 | G1, US-2. Require an active, published, non-archived default member with a valid published Codex CLI configuration. Preserve all runtime policy checks. | AC-1 Only CLI queues. A denial creates no conversation, message, run or task. |
| FR-2 | G2, US-1/3. Allow mixed membership. Require eligibility for new or changed defaults. Preserve existing save checks for unchanged defaults. | AC-2 Legacy non-CLI teams remain visible and repairable. No silent reassignment. |
| FR-3 | G3, US-1/2. Show executor, eligibility and localized remediation on cards, rows, editor and detail. | AC-3 Empty, filtered, blocked and eligible states have distinct actions. |
| FR-4 | G1, US-2. Preserve actor-scoped idempotency and recheck new submissions under lock. | AC-4 A retry returns its original task. Changed content conflicts. New IDs use current publication. |
## Nonfunctional requirements
Preserve tenant, business, workspace, actor and role boundaries. Never expose configuration or credential references. No opt-out switch or new session-mode restriction.

## Revision 2026-12-13 · P2 and P3
US-4 / FR-5 / AC-5 Operators choose single, sequential or parallel execution. Assign 1–10 distinct CLI members explicit instructions. Sequential work receives prior results. The default employee synthesizes successful contributions. Show ordered steps, status, outputs and conversation links. Block dependent work on failure.
