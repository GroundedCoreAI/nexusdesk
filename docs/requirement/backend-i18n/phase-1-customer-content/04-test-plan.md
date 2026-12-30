> Planned | 2026-12-28 | 02 AC-1–3

# Test plan
## Scope and environment
> Revised 2026-12-28 to exercise real storage in a disposable container.

Local pytest, synthetic workbooks, isolated PostgreSQL storage and deterministic model requests.
## Unit, integration and common checks
|ID|Case|Expected|Trace|
|---|---|---|---|
|P1-UT-01|Locale selection|Weights and fallback respected|FR-1|
|P1-UT-02|Wiki prompts and citations|Only approved instructions, exact quotes|FR-3|
|P1-IT-01|Excel round trips and errors|All fields preserved, ambiguous input rejected|AC-1|
|P1-IT-02|Transition with a linked business ledger|One consistent message|AC-2|
|P1-CM-01|Lint, format and architecture|No violations|FR-1–3|
## Regression and exit
Run existing Wiki unit tests. Block on failed checks, data loss (P0) or incorrect language selection (P1).
