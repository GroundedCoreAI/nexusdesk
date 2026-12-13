# Employee teams · acceptance plan

> Status — Proposed · Created 2026-12-13 · Basis — 04-test-plan

## Responsibility and prerequisites
One acceptance owner may execute and decide. Use the isolated fixtures from 04 and record the tested SHA. This plan contains no test results.
| Scenario | Evidence | Pass condition |
|---|---|---|
| A1 / AC-1 | UT-1, IT-1 | Only CLI admitted, no denied side effects |
| A2 / AC-2 | IT-2 | Repair without losing history |
| A3 / AC-3 | IT-4 | Appropriate actions and clear reasons |
| A4 / AC-4 | IT-3 | Current version enforced with safe replay |
## Manual checks
Confirm an operator can identify the actual executor and an administrator can correct a blocked team without guessing. Check narrow layout and translated messages.
## Hard gates and decision
C-1 scope and secret isolation (CM-1). C-2 transaction integrity (IT-1/3). C-3 rollback retains denial and historical access. Require all A and C checks and no open P0/P1. Record owner, date, SHA, evidence, decision and remaining issues with owners and due dates. Missing environment evidence stays pending. Production Codex enablement requires separate approval.

## Revision 2026-12-13 · P2 and P3
A5 / AC-5 Require IT-5 and inspect step results and session navigation. C-4 Verify restart, no duplicated downstream runs, scoped identity and rollback after draining.
