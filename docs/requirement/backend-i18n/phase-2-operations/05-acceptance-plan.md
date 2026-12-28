> Planned | 2026-12-28 | 02 and 04

# Local acceptance
## Responsibility and environment
One developer reviews local synthetic tests and differences against 9b24dab7.
|Scenario|Check|Evidence|
|---|---|---|
|A1 / AC-1|Compare alert payloads and counts|UT-01|
|A2 / AC-2|Inspect menu keys, provider values and preview names|UT-02, IT-01|
|A3 / AC-3|Compare injection IDs and instructions|UT-03|
## Gates
C-1 Review authorization and credential boundaries. C-2 Check that no database changes or customer text translations occur. Require all checks and no open P0/P1. Record one developer conclusion in 07 without release authorization.
