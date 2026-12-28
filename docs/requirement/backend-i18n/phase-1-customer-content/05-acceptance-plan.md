> Planned | 2026-12-28 | 02 AC-1–3 and 04

# Acceptance plan
## Owner and environment
One developer verifies the local branch with synthetic data.
## Scenarios
|ID|Action|Pass criterion|Evidence|
|---|---|---|---|
|A1 / AC-1|Round-trip all locales|No silent field loss|UT-01, IT-01|
|A2 / AC-2|Close and reopen|Consistent delivery and ledger text|IT-02|
|A3 / AC-3|Inspect model input|No arbitrary instructions or translated evidence|UT-02|
## Manual checks and gates
C-1 Review tenant scoping and existing write order. C-2 Confirm unchanged limits and citation checks. Require all scenarios and CM-01 with no open P0/P1.
## Record
Record owner, date, base, evidence and remaining risks once in 07. No release authorization.
