> Planned | 2026-12-28 | 02 AC-1–3

# Test plan
## Scope and environment
Use synthetic data and temporary PostgreSQL. No live provider calls.
|ID|Case|Expected|Trace|
|---|---|---|---|
|P3-IT-01|Seed then change language|Same resource IDs and no edits|FR-1|
|P3-UT-01|Demo and operator text|Correct locale and unchanged identifiers|FR-2|
|P3-IT-02|Service workflows|Correct messages, existing authorization and confirmation|FR-2|
|P3-UT-02|Invalid resources and source fixtures|Fail with actionable diagnostics|FR-3|
|P3-CM-01|Ruff, architecture and repository scan|No new violations|AC-1–3|
## Regression and exit
Block on data loss, scope or approval bypass (P0), language and gate regressions (P1).
