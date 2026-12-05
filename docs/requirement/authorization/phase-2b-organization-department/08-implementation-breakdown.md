# Phase 2b — Organization and department: Implementation breakdown

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md), [design](03-technical-design.md), [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

## Dependency-ordered tasks

| Task | Deliverable | Gate | Trace |
|---|---|---|---|
| T0 | Recheck integration code and inventory entry points. Close the phase entry decisions in 03. | [09 requirements-review sign-off](09-requirements-review.md), review passed — development authorized 2026-12-05 (JackChow) | All FR |
| T1 | Approve source contract and add additive identity schema. Integration: platform_services/identity; proposed organization membership store. | T0 | FR-1, AC-1, P2B-IT-01 |
| T2 | Build sync, revision invalidation and error audit. Integration: platform_services/identity; proposed source adapter and sync service. | T1 | FR-2, AC-2, P2B-IT-02 |
| T3 | Integrate subject resolution, rollout and replay regression. Integration: knowledge/acl.py (Phase 2 dependency); knowledge/retrieval.py. | T2 sync proof, accepted Phase 2 and separate Knowledge subject activation | FR-3, AC-3, P2B-IT-03 |

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `platform_services/identity/access.py::principal` | Resolves user/role, no organizational membership proof | Keep existing subject rejection until authorized sync projection. | JackChow (proposed document disposition owner; signature pending) |
| R2 | `authorization/repository.py::GrantRepository.evaluate` | Supports ROLE/USER only | Keep Tool grants unchanged in the initial scope. | JackChow (proposed document disposition owner; signature pending) |
| R3 | `agent_runtime/worker.py::RuntimeWorker` | Restores persisted run authorization context | Use live membership revision rather than trusting cached snapshot authority. | JackChow (proposed document disposition owner; signature pending) |
