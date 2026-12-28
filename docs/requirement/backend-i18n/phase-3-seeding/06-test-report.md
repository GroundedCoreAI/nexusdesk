> Completed | 2026-12-28 | 04 test plan and local runs

# Test report

Codex ran targeted pytest groups on Windows with Python 3.13.14, temporary PostgreSQL 17 with pgvector, Alembic head and synthetic tenants. No external model calls.

## Results
160 distinct passes and two pre-existing skips across groups. The main regression run passed 112 cases. The companion run passed 40 and skipped two. A 33-case rerun added two new database cases. A 16-case rerun added six chunking and judge cases. Repeated cases count once.

|Case|Evidence under backend/tests unless specified|Expected and observed|
|---|---|---|
|P3-IT-01 / FR-1|test_quickstart_assistants.py, test_quickstart_catalog.py, test_seed_i18n.py|Repeat import preserved IDs and operator edits. Unrelated same-name resources were rejected.|
|P3-UT-01 / FR-2|test_seed_i18n.py, test_enterprise_identity.py, test_run_prompt.py|Locale-specific demo and operator messages passed with stable identifiers.|
|P3-IT-02 / FR-2|test_platform_postgres.py, test_seed_i18n.py, test_service_extensions.py, test_runtime_postgres.py|Selected handoff, ticket confirmation, event persistence, runtime and scoring checks passed.|
|P3-UT-02 / FR-3|test_seed_i18n.py source and resource fixtures|Invalid source and translations produced the expected errors.|
|P3-CM-01 / AC-1–3|Ruff 0.16.8, scripts/check_architecture.py, scripts/check_backend_i18n.py, git diff --check, CI YAML parse|Passed. Format check covered 43 changed Python files. Scan found 44 documented exceptions in 11 of 468 files.|

## Defects and exit
D-1 Windows held an open temporary package during cleanup. Closing the file before linking fixed WinError 32. D-2 Legacy team upgrades compared localized text with the active locale only. Matching the stored seed variant restored repeat imports. Both failed initially and passed on rerun.

No known open P0 or P1 in tested scope. Alembic emitted path_separator deprecation warnings. Cases P3-IT-01 and P3-IT-05 in test_memory_events_postgres.py skip at line 414 because channel releases cannot declare propose_ticket. Direct confirmation and memory tests cover the service path only. Full CI and live provider behavior remain unverified.
