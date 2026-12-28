> Planned | 2026-12-28 | 02 FR-1–3

> Revised 2026-12-28 after WinError 32 in test_local_skill_store. Close the temporary package before linking and deleting it in core_platform/platform_services/storage/objects.py. Preserve exclusive linking and digest checks.

# Implementation
## Components under backend/src/agent_platform
|Area|Change|
|---|---|
|applications/quickstart_assistants.py and resource_loader/importer.py|Use normalized seed locale and scoped creation records or reviewed aliases. Keep restart locks.|
|business_capabilities/conversation, human_handoff, customer_service, memory|Share customer language resolution, bind ticket labels as SQL values, localize fixed templates only.|
|core_platform/platform_services/model_gateway and open_platform/enterprise_routes.py in business_capabilities|Select demo and login text without changing tool authority or callback security.|
|scripts/check_backend_i18n.py and .github/workflows/ci.yml at repository root|AST checks with exact documented exceptions and JSON validation.|
## Data, configuration and rollback
Reuse AGENT_SEED_LOCALE. No migration. Preserve old names, tenant boundaries and explicit overrides. Revert code to roll back. Validate fresh and repeated initialization, messages, catalog coverage and CI failures.
