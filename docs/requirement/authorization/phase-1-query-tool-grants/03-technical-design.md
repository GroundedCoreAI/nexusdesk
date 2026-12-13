# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## Change overview

Paths are relative to the repository root. The current candidate stores baseline fields in `bindings.py`, evaluates live grants in `authorization/repository.py`, and composes policy and dispatch in `platform_tools.py`.

| New or modified file | Change | Integration point | Trace |
|---|---|---|---|
| `backend/src/agent_platform/core_platform/authorization/resources.py` (existing) | Canonical key parser and exact mapping resolver; reject malformed/ambiguous/unavailable/version-mismatched keys. | `core_platform/tool_gateway/registry.py` | FR-1 |
| `backend/src/agent_platform/core_platform/authorization/repository.py` (new) | Grant lifecycle, idempotent seed, expiry transition, tenant revision increment and audit write. | existing SQLAlchemy repositories / migration | FR-2 |
| `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py` | Five-check cumulative evaluator and deterministic deny precedence. | `platform_services/integrations/business_tools/platform_tools.py` | FR-3 |
| `backend/src/agent_platform/core_platform/authorization/bindings.py` (existing) | Immutable run fields, baseline and live revision comparison. | `agent_runtime/repository.py` | FR-4 |
| `backend/src/agent_platform/core_platform/authorization/shadow.py` (new) | Scenario/mismatch classification and safe cutover decision. | `authorization/ledger.py` / settings | FR-5 |
| `backend/src/agent_platform/core_platform/agent_runtime/repository.py` | Carry authorization payload only where existing snapshot contracts cannot. | existing snapshot schemas | FR-4 |
| `backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py` | Consume Phase 0 readiness and expose server-owned mode. | existing settings path | FR-5 |

## Data model, revision and migrations

Integration synchronization (2026-12-05): `0082_knowledge_draft_index` is now the existing head. Phase 0 uses `0083_authorization_bindings` after it. Phase 1 reserves `0084_authorization_grants` after the verified head `0083_authorization_bindings` on integration commit `2ada9dd`.

Use baseline `resource_grants` columns, active partial unique index including effect, tenant lookup index and lifecycle checks. Database-backed Tools use Registry UUID; built-in Tools use the canonical key `tool:<stable_module_id>.<invocation_name>` plus a separate immutable `tool_version`. A version change does not silently follow an existing grant: it creates a new reviewed mapping/version and requires explicit migration of grants.

Store the live revision in an additive `tenant_authorization_revisions` row keyed by tenant (or the approved equivalent after migration review). Grant/config/resource mutations increment it atomically with the mutation and its management audit. The candidate reads the revision, live role, resource state and active grants in one PostgreSQL statement. Membership role/enable changes, agent publication, and the tenant-scoped ticket query availability toggle increment the revision in the mutation transaction. If the revision differs from the run baseline, it re-evaluates live state before dispatch. Role membership changes must use the same revision protocol or invalidate the tenant revision transactionally.

## Core flow

Phase 0 ownership binding → first-message authorization baseline → immutable run fields → live revision read → IAM → ExecutionPolicy → grant set and deny precedence → Profile → handler scope → ledger → query handler. Ownership binding and baseline creation are distinct events; opening the UI performs neither protected authorization decision nor baseline creation.

## Trust boundary and audit

The initial management transport uses authenticated HTTP: POST `/api/v1/authorization/grants`, POST `/api/v1/authorization/grants/seed`, and DELETE `/api/v1/authorization/grants/{grant_id}`. It accepts local or SSO enterprise users and rechecks their live admin role in the target tenant. The seed endpoint consumes the packaged copy of the reviewed manifest and creates the batch in one transaction. The CLI delegates seed and revoke operations to these authenticated endpoints. Run `uv run python -m agent_platform.applications.authorization_cli --base-url <server> seed` or `revoke <grant-id>` with `NEXUSDESK_GRANT_ADMIN_TOKEN` injected from a local environment file. Missing or non-admin identity returns `ADMIN_REQUIRED` before any grant mutation. Every accepted/rejected operation writes `audit_records` with actor, tenant, subject type/ID, resource key/version, action, effect, reason, outcome and timestamp; values are secret-free. Expired ACTIVE rows transition to EXPIRED before a replacement insert.

## Reviewed allowlist and fixtures

The authoritative allowlist and seed artifact are the appendix in `08-implementation-breakdown.md`. A row is seedable only when it has mapping evidence, subject/effect/condition, approver and effective date. Architecture candidates not included in that appendix are explicitly excluded with a reason. The negative fixture is `P1-FIX-NONREAD`: a synthetic Tool with a non-read manifest, write-capable handler stub and proposal path; it must invoke zero handlers in all modes.

## Rollout and rollback

> **Status change 2026-12-13.** `AGENT_AUTHORIZATION_MODE` (off/shadow/enforce) and
> `AGENT_AUTHORIZATION_READINESS_ID` were removed. L2 authorization is always
> enforced and the reviewed grant set is its only input: `PUT /api/v1/authorization/grants/seed`
> prepares a deployment, and there is no readiness reference or mode switch in
> front of dispatch. The paragraph below records the rollout flow that applied
> while the three modes existed; it is no longer the operating procedure.

Apply migrations with mode off and Phase 0 protections on. Flag-only rollback sets mode off and retains grants/audits/revisions. Destructive downgrade is allowed only before any production grant is written or after approved export with row-count/audit-retention evidence; it is not ordinary rollback. Five business days is advisory scenario observation, not a gate or traffic quota. An independently approved rollout supplies the server-owned
`AGENT_AUTHORIZATION_READINESS_ID`. An authenticated admin prepares that
reference via PUT `/api/v1/authorization/grants/readiness` while the service
runs in shadow and both reviewed role grants are effective in the selected
scope. Enforce startup and protected dispatch require the matching tenant
marker. DELETE on the same endpoint clears the marker; restart in off for
flag rollback. The marker alone never changes the server mode. PUT `/api/v1/authorization/grants/ticket-query` toggles the reviewed resource for Phase 1 decisions. Shadow records the candidate outcome while off retains the Phase 0 baseline.
