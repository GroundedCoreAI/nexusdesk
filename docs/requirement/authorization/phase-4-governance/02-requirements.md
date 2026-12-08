# Phase 4 — Governance: Requirements

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Functional contracts

### FR-1 — Scoped decision explorer

| Field | Contract |
|---|---|
| Trigger | Internal authenticated search or export |
| Trusted inputs | actor, trusted tenant/business/workspace, bounded filter, timestamp/ID cursor and approved retention policy |
| Output and state | Read metadata-only scope-filtered records; apply per-principal/scope rate limits and non-enumerating missing/foreign behavior. Export uses explicit field allowlist. |
| Denial and audit | AUDIT_NOT_AVAILABLE; DISCOVERY_RATE_LIMITED; audit protected operation, redact internal IDs when unauthorized |
| Trace | US-1, G1, AC-1 |

### FR-2 — Atomic bulk administration

| Field | Contract |
|---|---|
| Trigger | Preview or commit bounded batch |
| Trusted inputs | actor, canonical batch digest, resource/scope, current tenant revision, expiring preview ID and idempotency key |
| Output and state | All-or-nothing batch within one owning store. Under revision lock validate preview, mutate grants and revision atomically; invalidate decision cache. On failure preserve pre-batch state and record failed management outcome separately. |
| Denial and audit | BATCH_PREVIEW_STALE; BATCH_COMMIT_FAILED; no partial grant change |
| Trace | US-2, G2, AC-2 |

### FR-3 — Simulation and alerts

| Field | Contract |
|---|---|
| Trigger | Internal comparison or authorization event |
| Trusted inputs | scoped actor, two policy revisions, trusted resource fixture, correlation/join ID and alert policy |
| Output and state | Use same pure evaluators as live path without handler transport. Rate-limit and scope-bind simulation. Alert on repeated denials, broad grants, readiness changes, projection failures and emergency use. |
| Denial and audit | SIMULATION_NOT_AVAILABLE; DISCOVERY_RATE_LIMITED; redact comparison/audit and coalesce alerts by tenant, trigger and window |
| Trace | US-3, G3, AC-3 |

### FR-4 — Emergency authorization

| Field | Contract |
|---|---|
| Trigger | Request, independent approval, use, expiry or revoke |
| Trusted inputs | strong-auth actor, distinct approver, exact tenant/resource/action, reason, expires_at, approval reference |
| Output and state | Default off. Require strong authentication and distinct approver; immutable append-only audit, immediate alerts on use and independent post-use review. Retain mandatory resource/data checks and revoke immediately. |
| Denial and audit | EMERGENCY_APPROVAL_REQUIRED; EMERGENCY_EXPIRED; LEDGER_WRITE_FAILED; deny bypass, alert only with safe metadata |
| Trace | US-4, G4, AC-4 |

## User outcomes

- **US-1** — Audit operators can explain decisions without seeing customer payloads.
- **US-2** — Grant administrators can safely preview and commit a batch.
- **US-3** — Policy operators can compare decisions and receive useful alerts without running Tools.
- **US-4** — Incident owners can use narrowly approved recovery access and review it afterwards.

## Governance actors

Administrator or explicitly delegated sub-administrator may handle governance operations inside their authorized scope. Administrator status alone does not waive strong authentication or the separate-approver rule for emergency access. A delegated actor cannot extend their own authority or approve their own emergency request. Reject unauthorized action or scope before returning protected data or committing a change.

## Cross-cutting requirements

Use the architectural baseline in §§6.3, 10.3 and 12.1–12.3. The [shared decision contract](../shared-decision-contract.md) is a draft traceability profile; phase-specific lane behavior is specified in [03](03-technical-design.md).

## Acceptance criteria

| ID | Outcome | Trace |
|---|---|---|
| AC-1 | AUDIT-PAGE: tied timestamps page without duplicates; a foreign correlation ID is indistinguishable from missing, and export contains only allowlisted metadata. | G1, US-1, FR-1 |
| AC-2 | BULK-FAULT: after preview of two grants, failure on item two leaves zero new rows, unchanged revision and one failed audit event under the approved atomic policy. | G2, US-2, FR-2 |
| AC-3 | SIM-ALERT: compare two revisions, observe zero handler calls and one coalesced alert for each of the five injected triggers; a foreign probe returns unavailable. | G3, US-3, FR-3 |
| AC-4 | EMERGENCY-EXPIRY: distinct strong-auth approver yields one use alert and append-only evidence; same-person approval, expiry and revocation all deny subsequent use. | G4, US-4, FR-4 |

## Approved business direction

The requester approved administrator or delegated sub-administrator handling of governance. Sub-administrators operate only within explicit delegated scopes and actions. Emergency requests need a different authorized approver and expire automatically. Retention periods, emergency duration and operational approvals remain pending.
