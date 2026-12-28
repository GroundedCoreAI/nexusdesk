> Planned | 2026-12-28 | 02 FR-1–3

> Revised 2026-12-28 to retain leading equals signs as text during export and data-only reimport.

# Technical design
## Changes under backend/src/agent_platform
|Layer|Path|Behavior|
|---|---|---|
|Shared|core_platform/platform_services/i18n.py|Stateless locale lookup and preference weighting|
|Excel|applications/platform_runtime/api/routes.py and business_capabilities/evaluation/{service,workbook}.py|Optional locale query, Accept-Language fallback, localized resources and canonical keys|
|Chat|applications/platform_runtime/api/schemas.py, applications/customer_service/customer_routes.py and business_capabilities/conversation/service.py|Optional customer_locale before versioned reply_language, then recent user text with Chinese fallback|
|Wiki|business_capabilities/knowledge/wiki/synthesis.py|Optional output_language selected from fixed options, default source language|
## Data and configuration
No migration or new settings. Neither KB nor conversation has a stored locale. Preserve old API fields. Reject duplicate mappings and populated unknown columns before writes.
## Model and tests
Keep the gateway and validators. Test requests, file round trips and transition writes.
## Rollout and rollback
Review before merge. Revert code to roll back. Retain original spreadsheets and existing message history.
