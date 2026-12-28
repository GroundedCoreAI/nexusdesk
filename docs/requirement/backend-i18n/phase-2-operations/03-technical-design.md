> Planned | 2026-12-28 | 02 FR-1–3

> Revised 2026-12-28 after tracing rolling summaries and fact extraction. memory/summary.py and memory/extraction.py reuse the published profile query to read reply_language. In auto mode prefer the last user utterance. Preserve the JSON vocabulary, output limits and retry behavior.

> Revised 2026-12-28 to keep model-extracted Wiki topics in the source language. Changing knowledge/wiki/extractor.py changes the gateway fingerprint, so prior results can be recomputed on the next build. Offline parsing is unchanged.

# Technical design
## Changes under backend/src/agent_platform
|Path|Change|
|---|---|
|core_platform/platform_services/i18n.py|Shared request preferences and static translation lookup|
|core_platform/platform_services/monitoring/routes.py|Translate checklist and notification display fields, map historical summaries to keys|
|applications/customer_service/{routes,menu_routes}.py|Localize module and built-in menu responses|
|applications/platform_runtime/api/routes.py and core_platform/tool_gateway/{routes,openapi}.py|Localize provider metadata and preview defaults|
|business_capabilities/memory/{injection,service}.py|Render trusted template strings using the agent language|
## Flow and configuration
Use locale then Accept-Language then simplified Chinese for operator surfaces. Customer language is independent. Keep scan writes, authorization and model calls unchanged. No migration or deployment configuration. Roll back by reverting the patch.
## Tests
Compare payloads across locales, validate memory instructions and run the affected regression suites.
