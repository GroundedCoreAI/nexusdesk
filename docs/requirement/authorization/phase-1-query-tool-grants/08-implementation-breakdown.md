# Phase 1 — Query-only Tool grants

> Status: Accepted candidate; owner signed full acceptance on 2026-12-05. See [06](06-test-report.md) and [07](07-acceptance-report.md) for evidence and decision.
> Updated: 2026-12-05.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§5–7, 10, 12, 14–15; Phase 1 requirements review.
> Phase: 1; source checkout: e2683e7.

## 1. Dependency-ordered tasks

Planning tasks D1–D3 are complete for this revision: contracts, allowlist, state boundary and executable coverage were revised. Coding follows T1–T5; reports follow execution.

| Task | Deliverable | Files | Integration points | Depends on | Trace |
|---|---|---|---|---|---|
| T1 | Exact resource key parser, mapping resolver and version contract | `backend/src/agent_platform/core_platform/authorization/resources.py` | `core_platform/tool_gateway/registry.py` | D1–D3; Phase 0 acceptance | FR-1, AC-1 |
| T2 | Grant repository, authenticated seed/lifecycle, audit and tenant revision | `backend/src/agent_platform/core_platform/authorization/repository.py` | SQLAlchemy repositories/migration | T1 | FR-2, AC-2 |
| T3 | Five-check cumulative authorization and non-read fixture | `backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py` | `platform_tools.py`, Profile/ExecutionPolicy | T2 | FR-3, AC-3 |
| T4 | Immutable run/baseline and live revision revalidation | `backend/src/agent_platform/core_platform/authorization/bindings.py`; `authorization/repository.py` | `agent_runtime/repository.py` | T3 | FR-4, AC-4 |
| T5 | Shadow taxonomy, cutover and rollback | `backend/src/agent_platform/core_platform/authorization/shadow.py` | settings, `grant_routes.py` and `authorization/ledger.py` | T4 | FR-5, AC-5 |
| T6 | Implement and run P1 UT/IT/CM; write actual report | `backend/tests/test_authorization_phase_1.py` (proposed), `06-test-report.md` | all above | T1–T5 | 04 all cases |
| T7 | Evaluate A/C and record one acceptance decision | `07-acceptance-report.md` | evidence from T6 | T6 | 05 all gates |

## 2. Reviewed exact allowlist and seed artifact

This appendix is the authoritative review input for the seed command. Before implementation, replace `pending` references with exact Registry UUID/module evidence and record approver/date; a row without all required fields is excluded and cannot seed.

| Candidate/resource key | Registry name or built-in module ID | Registry UUID/internal reference | Subject roles | Effect/action | Conditions | Include? | Review evidence / approver / effective date |
|---|---|---|---|---|---|---|---|
| `tool:customer.ticket.lookup` | `ticket_lookup` | `builtin:customer_service.ticket_lookup` | `viewer`, `operator` | ALLOW / INVOKE | conversation-scoped; tenant/business/workspace match | Approved for Phase 1 | Phase 0 mapping and scope tests; JackChow, 2026-12-05 |
| `tool:knowledge.search` | `knowledge_search` | `builtin:knowledge.knowledge_search` | `viewer`, `operator` | ALLOW / INVOKE | search invocation only; existing access control required; no document ACL/content grant | Include after access-control review | architecture §5.1.1; approver/date required |
| `tool:platform.operations.status.read` | `sample_operations_status` | `builtin:sample_operations.status` | none until review | ALLOW / INVOKE | Exclude until active registration, read-only behavior and scope are confirmed | Exclude pending evidence | architecture §5.1.1 |
| `tool:platform.alert.read` | registered alert query, if present | Registry UUID only if registered | none until review | ALLOW / INVOKE | Exclude unless implemented, registered and read-only | Exclude pending implementation | architecture §5.1.1 |
| `P1-FIX-NONREAD` | synthetic non-read fixture | test-only ID | none | DENY / INVOKE | non-read manifest + write handler + proposal path | Exclude | `04-test-plan.md`, test owner |

Reviewed seed artifact: [allowlist.yaml](allowlist.yaml). The ticket row records the existing Phase 0 mapping (`authorization/resources.py`, capability `customer-service`, invocation `ticket_lookup`, IAM permission `ticket.read`), with an explicit proposed Phase 1 version `v1`. The customer-service handler retains conversation and tenant/business/workspace predicates. JackChow approved this row effective 2026-12-05. All other production candidates remain excluded. The seed endpoint consumes a packaged copy of this artifact, checked for equality by the manifest contract test. Provisioning must be idempotent, require an administrative actor and reject rows marked pending/excluded. The contract test fails if an active grant does not resolve to exactly one active Tool/version.

## 3. Reality differences and dispositions

### R1 — Built-in Tool identity

Built-in keys use `tool:<stable_module_id>.<invocation_name>` and a separate immutable version. A version change requires a reviewed mapping and explicit grant migration; no active grant silently follows a changed handler.

### R2 — Snapshot and revision boundary

Reuse compatible `agent_runtime/schemas.py` contracts. Immutable run fields and live fields are defined in 02. `tenant_authorization_revisions` is the proposed authoritative revision store; if migration review selects an equivalent existing table, update 02/03 before coding.

### R3 — Candidate data is not an existing Tool

`ticket_lookup` is conversation-scoped; `sample_operations_status` is not platform monitoring. Alert/knowledge candidates remain excluded until the appendix has exact evidence and approval. Never seed speculative grants.

### R4 — Deferred scope

Document ACL/content authorization and operational execution are excluded. INVOKE is only the internal action for an approved read query. Grant administration and audit persistence do not expand user business permissions.
