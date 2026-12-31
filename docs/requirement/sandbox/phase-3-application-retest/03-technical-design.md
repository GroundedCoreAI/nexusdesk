# Design
> In progress · 2026-12-21 · 02 FR1–5

## Data and flow
Under backend/src/agent_platform, core_platform/agent_runtime/admission.py records trusted service identity in the server snapshot. applications/platform_runtime/api/routes.py scopes audit to observability. business_capabilities/skill_library/agent_bindings.py resolves immutable packages for the existing calculation handler. business_capabilities/customer_service/service_apps/routes.py splits published rehearsal checks using the identity catalog. DemoModel uses a synthetic read-only tool request. frontend/src/app/App.tsx selects scope before remount.

## Delivery
Use existing JSON and role action stores at 0114. No migration or new settings. Verify with PostgreSQL and browser then replace only Quickstart app. Revert app and revoke added custom actions for rollback.

> Revised 2026-12-22 · Machine audit must never open the owner-only SSE stream or expose raw trace fields.

ObservabilityPage reads the existing step timeline and run metadata for service runs. The audit trace uses the same allowlist as run_detail. Retain ordinary owner access checks for every control endpoint. The business selector remains available in the authorization console and differs from its target workspace picker. PublishedRehearsal accepts a key and version on the enterprise workspace for restricted testers.
