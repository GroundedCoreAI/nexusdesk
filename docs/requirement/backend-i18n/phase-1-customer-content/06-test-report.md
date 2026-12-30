> Completed | 2026-12-28 | 04 P1 test plan

# Test report
## Scope and environment
Windows, Python 3.13.14, repository sources via PYTHONPATH, disposable PostgreSQL 17 with pgvector and Alembic head. Synthetic data and simulated gateway responses.
## Execution summary
22 passed, 7 Alembic path_separator deprecation warnings. No skipped tests in the selected suite.
## Unit checks
|ID|Location in backend/tests/test_backend_i18n.py|Result|
|---|---|---|
|P1-UT-01|test_preferences, test_customer_language|Passed locally|
|P1-UT-02|test_wiki_language and test_wiki_m5.py::test_two_documents_and_invalid_citations|Passed locally|
## Integration checks
|ID|Location|Result|
|---|---|---|
|P1-IT-01|test_roundtrip, test_mixed_headers, test_reject_ambiguous, test_json_error_and_valid_row, test_localized_api|Passed in memory and PostgreSQL|
|P1-IT-02|test_transition_ledger, test_delivery_text|Passed with PostgreSQL ledger and simulated queue writes|
## Common checks
P1-CM-01 passed for changed files. Ruff 0.16.8 lint passed across src and tests. Architecture and git diff checks passed.
## Regression
Ran test_backend_i18n.py and test_wiki_m5.py, both workbook tests in test_platform_postgres.py, test_service_operations.py::test_service_result and test_service_extensions.py::test_conversation_transition_revision.
## Defects and risks
D1 Duplicate headers and ignored optional columns now fail before writes when ambiguous or unknown. D2 Leading equals signs now survive export as text. Round trips passed.
R1 Language inference on short text is approximate. No external delivery or live LLM was used.
## Local output
    22 passed, 7 warnings in 28.51s
    10 files already formatted
    architecture gate passed

Repository-wide src formatting identified 36 existing files, down from 37 in 402a2df5. No unrelated files reformatted. Full CI suite outside local scope.
