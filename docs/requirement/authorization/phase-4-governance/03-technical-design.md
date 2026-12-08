# Phase 4 — Governance: Technical design

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Revised: 2026-12-08. The owner approved P4-D1–D5 for development and synthetic acceptance.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Implementation boundary

Current decision scope is JSONB, so explorer fields and indexes need a migration. UI and alert consumers call scoped backend interfaces.

## Implementation seams

Module references below are within `backend/src/agent_platform` unless stated. Short paths identify owning packages; proposed modules require review before creation.

| Responsibility | Existing or proposed integration seam | Trace |
|---|---|---|
| Decision explorer | `platform_services/observability/service.py` · `core_platform/authorization/ledger.py` | FR-1 |
| Grant and ACL administration | `customer_service/grant_routes.py` · `Phase 2 Knowledge ACL management API (future dependency)` · `admin settings UI (consumer only)` | FR-2 |
| Simulation and alerts | `authorization/shadow.py` · `authorization/repository.py` · `core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration)` | FR-3 |
| Emergency workflow | `authorization/repository.py` · `grant_routes.py` · `core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration)` | FR-4 |

### Decision schema and internal APIs

Proposed M-DECISION-INDEX: add nullable typed business/workspace columns to `authorization_decision_records`, index (tenant, business, workspace, created_at DESC, id DESC), backfill only validated JSONB scope and exclude unresolved legacy scope from scoped search. Write the full shared decision schema on new events, retaining only actual matched IDs. Join management audit to decision records by server-generated operation correlation ID when explicitly linked. Use a field allowlist CSV/JSON metadata export with expiry and retention policy; the owner/legal retention decision must specify duration, legal hold and delete versus access expiry. Test with a fixed clock and synthetic 30-day fixture, not a production retention mandate.

Explorer and simulation are internal authenticated, ownership-checked backend contracts. Admin UI is a narrowly scoped consumer, with no model/general policy endpoint. Rate-limit per actor/scope and use identical missing/foreign external errors. Reuse the pure rule evaluator for simulation; `shadow.py` may classify differences, but cannot supply an authoritative evaluator or live transport.

Proposed atomic bulk path: take the current tenant revision lock and compare signed/opaque preview ID, canonical batch hash and TTL; mutate all rows and increment the revision/row policy versions atomically. Roll back all rows and revision on any mutation failure and record the non-sensitive failure after rollback. Reject stale cache state at the next decision. Emergency authorization is separate, off by default, with strong authentication, distinct approver, time/intent binding, immutable audit, alerts and independent review.

### Policy decision record

The [approved T0 policies](#approved-t0-policies-2026-12-08) set the operator roles, explorer access interval, batch atomicity, alert thresholds and emergency drill constraints. The production release record names the retention owner, the strong-authentication issuer and the operational approvers.

## Migration allocation

See [migration allocation register](../migration-allocation-register.md) for `M-DECISION-INDEX`. Proposed identifiers are work keys and cannot be used as Alembic revision IDs.

## Modes, audit and invalidation

| Lane | off | shadow | enforce |
|---|---|---|---|
| Audit explorer and simulation (FR-1/3) | New endpoints closed; existing audit boundary unchanged | Compare filters and rules on authorized fixtures only | Authenticated scoped metadata only; simulation never dispatches Tools |
| Bulk management (FR-2) | Existing single-operation management only | Validate preview/revision without mutating grants | Commit only approved batches and invalidate stale decisions |
| Emergency access (FR-4) | Closed independently | Run synthetic approval/expiry drills without elevation | Separately approved exact intent and scope, with strong authentication, immutable audit and alerts |

CM-01 tests readiness, mode transitions and failures for these lanes. CM-02 tests the [shared decision contract](../shared-decision-contract.md) against architecture §12.1. Recheck live revision before protected decisions.

## Approved business direction

The requester approved administrator or delegated sub-administrator handling of governance. Sub-administrators operate only within explicit delegated scopes and actions. Emergency requests need a different authorized approver and expire automatically. Retention periods, emergency duration and operational approvals remain pending.

## Approved T0 policies (2026-12-08)

Development base is integration `6f95a2540096ac3079e55a5ff0bc82d08b0e343e`, with a single Alembic head `0090_application_tab_grants`. JackChow approved P4-D1–D5 as the implementation and synthetic acceptance target in the development chat. Production activation needs a separate approval record.

| Decision | Recommended policy | Verification and release dependency |
|---|---|---|
| P4-D1 Operator authority | Require a current, enabled human session. Resolve tenant, business and workspace on the server. Tenant administrators may manage authorized workspaces in their tenant. Sub-administrators need a live assignment for the exact workspace and operation. Separate explorer read/export, batch preview/commit, simulation, and emergency request/approve/review permissions. A delegation cannot create or extend delegations. Deny service credentials, absent scopes and scope mismatch before protected reads or mutations. | Crossed-scope and withdrawn-delegation cases in 04. Include the same external result for missing and inaccessible object IDs. Audit actions without copying request bodies. |
| P4-D2 Audit access and retention | Propose 90 days of explorer visibility, with rows retained for 180 days. Keep the existing 30-day synthetic fixture as a separate test parameter. Use only explicit metadata fields and a bounded JSON/CSV download, with reauthorization at export time and `Cache-Control: no-store`. Do not store export artifacts on the server. Legal hold suspends physical deletion for the held scope/data without extending ordinary explorer visibility. | Product owner approves access duration. A designated data-retention owner approves storage duration, hold controls and deletion before automatic purge can be enabled. Initially leave purge disabled. Time-bound tests use a fixed clock and cover the visibility/retention boundary. |
| P4-D3 Bulk mutation | Use one exact workspace and one owning store per batch, with 1–50 create/revoke operations. Show the operations and counts before confirmation. Bind a ten-minute preview to the actor, scope, operation digest and current revision. Reject stale previews before mutation. Commit all rows and one applicable revision change in the same database transaction. The commit returns one changed/no-op outcome per operation. An active grant with conflicting validity or reason is rejected. A no-op or idempotent replay makes no revision change. A failed write rolls back the whole batch and records one safe failure audit in a separate transaction. Bind a replay key to the request and keep the result for 24 hours. | A2 requires the owner decision and a fault on item two. Test concurrent commits, duplicate or mismatched replay keys and stale revision. Resource Grants and Knowledge ACLs each use their own repository/revision. Mixed-store batches return a validation error before preview. |
| P4-D4 Simulation and alerts | Compare two immutable revisions using the live rule evaluator over read-only, server-resolved fixtures. Apply a pilot budget of 30 discovery calls per authenticated actor/workspace per minute across explorer, export and simulation. Trigger repeated-denial alerts on the fifth denial in ten minutes for that workspace. Trigger broad-grant alerts on a new role-wide allow, and readiness, projection-failure and emergency-use alerts on the first corresponding event. Coalesce by tenant, workspace, trigger and ten-minute window. Persist the first emergency-use alert in the authorization transaction. | A3 proves parity and zero handler calls, rate-limit enforcement across replicas, per-scope coalescing and all five triggers. The alert payload contains trusted scope, trigger, timing and opaque correlation data. Thresholds and the pilot destination are reviewed before rollout. |
| P4-D5 Emergency access | Require a server-verified phishing-resistant step-up assertion no older than five minutes for request, approval and use. Bind approval to one tenant, workspace, immutable resource version, action and stated reason. The approver must be a different authorized account. Allow a maximum 15 minutes from approval, with immediate revocation, no renewal, no standing privilege, and independent post-use review within one business day. Preserve mandatory identity, tenant, resource and data checks. Deny if audit or alert persistence fails. | A4 requires synthetic approval, expiry and revocation drills and append-only evidence. The existing session contract has no trusted step-up evidence. Live use needs an approved issuer and trust contract, a designated approval pool and reviewer, and a signed recovery runbook. Keep the lane off until separately released. |

For the batch decision, the owner can instead request mixed-store transactions. That option requires a shared lock order and proof that both store revisions and all side effects roll back together. For retention, the owner can approve explorer access expiry alone while the retention owner settles purge and legal hold. For emergency access, the owner can choose to keep the entire lane disabled until the step-up source is selected. Each of those variations changes the execution or acceptance scope and should be recorded explicitly.

T1 reserves `0091_governance_explorer` and uses an opaque database cursor UUID resolved against the same validated tenant, workspace, visibility window and correlation filter. The cursor row supplies the ordered timestamp/ID pair. The scoped index is independent of the legacy correlation index.

## Implementation resolution (2026-12-08)

- `0091_governance_explorer` adds the typed exact-scope index, cursor, transactional discovery budget and delegation table. Decision scope is populated only when the ledger JSON agrees with the stored tenant and a workspace exists in the catalog. The metadata response excludes principal, payload, grant and ACL details. The default explorer visibility is 90 days. Physical decision purge remains pending retention and hold approval.
- `0092_governance_batch` stores digest-bound previews and scoped replay results. Resource grant and Knowledge ACL endpoints are separate. Shadow previews are ineligible for commit. Replays become unavailable after 24 hours. Delegated users cannot use a batch to grant access to themselves or their role, or remove a deny for either. Organizational ACL changes require a tenant administrator because they can affect the mandatory directory-freshness boundary.
- `0093_governance_simulation` adds immutable revision observations and coalesced alert rows. The first comparison contract covers the reviewed v1 Ticket Lookup Tool grant rule. Capture uses a live authorized scope, and comparison requires two observations of the same exact principal and resource. It dispatches no Tool. Monitoring applies a rolling ten-minute threshold to committed denials, then coalesces the resulting alerts into fixed ten-minute windows. It also projects role-wide grants, readiness and failures attributed to the exact enrolled directory stream. Emergency use persists the alert inside the use transaction.
- `0094_governance_emergency` adds an append-only request and event ledger. The workbench management endpoints require a registered emergency service. The protected-use hook takes injected mandatory resource/data boundaries and a trusted step-up verifier. The shipped application starts with the emergency lane closed. The [runbook](emergency-runbook.md) gives the synthetic drill and separate release record.
- Each lane defaults to `off` and uses an exact configured pilot workspace. The console opens the explorer and batch panel only after the server returns the caller's scoped capabilities. The local functional rollout tests use a single pilot. The deployment capacity and retention owner decisions remain separate.

## Code review dispositions

- RV4-01. The application factory accepts a release-owned step-up verifier and mandatory protected-use boundary. Enforce mode without both adapters refuses startup. Shadow and Off expose no live emergency endpoints. The standard application entrypoint supplies no adapters until a production release approves and wires them.
- RV4-02. The discovery quota is 30 accepted calls in any rolling 60 seconds across explorer, export and simulation. Each principal/workspace row holds at most 30 timestamps. A row lock serializes pruning and admission, and the database clock is sampled while holding the lock. A timestamp exactly 60 seconds old leaves the window. Unrelated principals and scopes have separate rows.
- RV4-03. One emergency approval authorizes one successful use. Expiry and revocation retain their existing denials. The row lock serializes use. The database guard rejects a new use event for a request with existing use evidence. A failed evidence transaction leaves the approval available for retry.
- RV4-04. The delivery continues to support the one configured pilot workspace. Multi-workspace rollout needs explicit enrollment and cross-workspace acceptance.
- `0095_governance_review` upgrades databases already on the previous Phase 4 candidate. It translates active fixed-window counts conservatively and retains historic emergency-use events while blocking a new repeat use.
- RV4-06–07. Split the Phase 4 tests by governance lane and keep the existing scenario names. Source formatting remains a local comparison against the integration baseline.
