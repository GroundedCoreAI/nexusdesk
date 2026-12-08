# Phase 4 — Governance: Implementation breakdown

> Status: **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [07 §7](07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). Production activation remains a separate approval.
> Revised: 2026-12-05; owner T0 approval and stage acceptance both recorded 2026-12-08.
> Revised: 2026-12-08. Rechecked the development baseline, integration seams and Phase 4 entry decisions at T0.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md), [design](03-technical-design.md), [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

## Dependency-ordered tasks

| Task | Deliverable | Gate | Trace |
|---|---|---|---|
| T0 | Recheck integration code and inventory entry points. Close the phase entry decisions in 03. | [09 requirements-review sign-off](09-requirements-review.md), review passed — development authorized 2026-12-05 (JackChow) | All FR |
| T1 | Add protected query API, read UI and retention review. Integration: platform_services/observability/service.py; authorization/ledger.py. | T0 | FR-1, AC-1, P4-IT-01 |
| T2 | Build admin UX, impact preview and batch execution. Integration: customer_service/grant_routes.py; Phase 2 Knowledge ACL management API (future dependency); admin settings UI (consumer only). | T1 | FR-2, AC-2, P4-IT-02 |
| T3 | Add revision-bound simulation and alert tests. Integration: authorization/shadow.py; authorization/repository.py; core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration). | T2 | FR-3, AC-3, P4-IT-03 |
| T4 | Approve runbook, deliver gated workflow and rehearse expiry/rollback. Integration: authorization/repository.py; grant_routes.py; core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration). | T3 | FR-4, AC-4, P4-IT-04 |

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `core_platform/platform_services/observability/service.py::ObservabilityService.audit; core_platform/authorization/ledger.py::DecisionLedger.record` | Management audit exists; decision scope fields are in JSONB | Add scoped index and versioned metadata contract before explorer. | JackChow (proposed document disposition owner; signature pending) |
| R2 | `authorization/repository.py::GrantRepository.create_many` | Existing transaction bumps revision on grant mutations | Preserve same revision semantics for approved bulk batches. | JackChow (proposed document disposition owner; signature pending) |
| R3 | `authorization/shadow.py::classify_candidate` | Classifies comparison results only | Reuse for labels; build simulation over pure evaluators. | JackChow (proposed document disposition owner; signature pending) |

## T0 development kickoff (2026-12-08)

Branch `feat/authorization-phase-4-governance` was created from `origin/integration` at `6f95a2540096ac3079e55a5ff0bc82d08b0e343e`. `uv run --locked alembic heads` reported `0090_application_tab_grants` as the sole head. M-DECISION-INDEX is reserved as `0091_governance_explorer` against the verified head. T1–T4 follow the approved [P4-D1–D5](03-technical-design.md#approved-t0-policies-2026-12-08).

| ID | Verified integration seam | Implication for development |
|---|---|---|
| R4 | `core_platform/authorization/ledger.py::DecisionLedger.record` and `business_capabilities/knowledge/acl_reads.py::AclReads` write decision evidence through different paths. `ObservabilityService.audit` reads management events separately. | Inventory each decision writer and validate tenant/business/workspace at ingestion. Keep untrusted or unresolved legacy rows outside scoped results. Explicitly join management events only on a server-generated operation ID. |
| R5 | `core_platform/authorization/repository.py::GrantRepository.create_many` owns one grant transaction, while `_insert` increments the tenant revision per inserted grant. `business_capabilities/knowledge/routes.py::{create_acl_binding,revoke_acl_binding}` already exist. `AclRepository` owns a separate workspace revision. | Reuse store validation and writes, with a batch transaction that captures and advances the applicable revision once. P4-D3 proposes separate store-specific batches. Existing individual operations remain part of regression coverage. |
| R6 | `GrantRepository._evaluate` reads current rows and applies ALLOW/DENY precedence itself. `shadow.py::classify_candidate` compares results. `MonitoringService.scan` evaluates periodic checks. | Extract the live decision rule for use by both runtime and simulation. Design immutable, scope-bound revision inputs. Immediate emergency-use alerting needs durable transaction-time event persistence. |
| R7 | `core_platform/platform_services/identity/access.py::principal` returns local and SSO principals. `Principal` has no strong-authentication level or assertion time, and the fixed-role catalog has no workspace-scoped governance assignment. | Add a trusted, revocable delegation source and a verified step-up contract. Use an injected synthetic identity provider for drills. Activation of the emergency lane depends on binding that contract to an approved issuer. |

### Baseline regression

Executed the non-PostgreSQL selection of `tests/test_authorization_phase_0.py`, `tests/test_authorization_phase_1.py`, `tests/test_authorization_phase_2b_directory.py`, `tests/test_authorization_phase_3_profiles.py`, and `tests/test_authorization_phase_3_metric_disclosure.py` from `backend/` using `uv run --locked pytest -q -m 'not postgres'`. Result `54 passed, 29 deselected, 1 warning in 2.33s`. The warning is the existing Alembic configuration deprecation. This is a pre-development regression baseline. The Phase 4 `06` and `07` reports follow execution of the implemented candidate against `04` and `05`.

### Implementation sequence after policy approval

- T1: Add `backend/migrations/versions/0091_governance_explorer.py`, the shared scope and operator checks in `core_platform/authorization/governance.py`, and the explorer in `core_platform/authorization/explorer.py`. Mount it through `applications/customer_service/governance_routes.py`. Exercise crossed cursors, tied rows, legacy scope, export, audit failure and rollback in `backend/tests/test_authorization_phase4_explorer.py` and the shared Phase 4 test fixtures.
- T2: Bind preview and replay to the current actor and store revision. Route through the owning Grant or Knowledge repository in the same transaction. Fault the second mutation and verify rollback, safe audit, retry and one revision bump before adding UI consumers.
- T3: Extract the Grant evaluator's precedence rule and compare stored revision inputs without involving the Gateway. Wire durable alerts to the five sources and verify coalescing before connecting the monitoring consumer.
- T4: Implement exact-scope emergency lifecycle with a trusted step-up verifier and an append-only ledger. Drive the synthetic drill through use, expiry, revocation and independent review. Confirm all default flags and run applicable 04/05 checks.
