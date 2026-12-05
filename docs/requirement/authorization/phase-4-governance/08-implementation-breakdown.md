# Phase 4 — Governance: Implementation breakdown

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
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
