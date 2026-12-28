> Completed | 2026-12-28 | 04 P2 test plan

# Operations test report
## Environment and scope
Windows, Python 3.13, synthetic messages, isolated PostgreSQL 17 with pgvector, migrated to head. Simulated models and channel payloads.
## Execution
110 tests passed in the combined run. A separate Wiki extractor regression passed 8 tests. 11 warnings came from Alembic's legacy path separator default.
## Unit tests
|ID|Location in backend/tests/test_operations_i18n.py|Result|
|---|---|---|
|P2-UT-01|test_monitoring|Passed. Known snapshots translated, custom text and raw evidence preserved.|
|P2-UT-02|test_metadata, test_builtin_translation_resources|Passed. Default provider metadata, enum values, menu resources and imported names preserved.|
|P2-UT-03|test_memory, test_memory_prompt_contracts|Passed. Facts, IDs, escalation, vocabulary and length constraints preserved.|
## Integration
P2-IT-01 passed. test_http_locales exercised alternating provider requests, module overrides and OpenAPI preview. PostgreSQL regressions covered summary rollover, customer memory, menu authorization and phase 1 flows.
## Common checks
P2-CM-01 passed. Ruff 0.16.8 checked backend/src and tests. Formatting checked changed Python files. Architecture and diff gates passed.
## Regression
Included API, memory, channel adapter, menu, tool POST, evaluation, conversation and Wiki M1/M5 suites or selected cases. No full CI run.
## Findings and remaining risks
Fixed a shadowed test variable before final execution. No known P0 or P1 failures. Locale inference is heuristic. Traditional Chinese resources started from offline script conversion with terminology edits. No native-speaker acceptance, live LLM or external delivery.
## Local output
    110 passed, 11 warnings in 68.74s
    8 passed in 0.81s
    architecture gate passed
