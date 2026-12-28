> Planned | 2026-12-28 | 02 and 04

# Developer acceptance
## Scope and environment
One developer reviews local tests on synthetic data.
|Scenario|Criterion|Evidence|
|---|---|---|
|A1 / AC-1|Preserve resource identity|IT-01|
|A2 / AC-2|Localized copy without semantic changes|UT-01 and IT-02|
|A3 / AC-3|Reject new violations|UT-02 and CM-01|
## Manual checks and gates
C-1 Inspect SQL scope and resource ownership. C-2 Confirm no changes to authentication, approvals or deployment. Require no P0/P1. Record scope, owner, date, evidence and outstanding work in 07. CI and authentication-adjacent changes require maintainer review before merge.
