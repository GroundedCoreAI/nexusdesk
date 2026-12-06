# Phase 2b — Organization and department: Implementation breakdown

> Status: Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). T3 protected Runtime and Tool delivery remain a separate Knowledge ACL follow-on; production activation remains a separate approval.
> Revised: 2026-12-06 (Asia/Shanghai). Recorded branch, merged baseline, code seams and executed baseline evidence.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md), [design](03-technical-design.md), [test plan](04-test-plan.md) and [acceptance plan](05-acceptance-plan.md).

## Dependency-ordered tasks

| Task | Deliverable | Gate | Trace |
|---|---|---|---|
| T0 | Recheck integration code and inventory entry points. Close the phase entry decisions in 03. | [09 requirements-review sign-off](09-requirements-review.md), review passed — development authorized 2026-12-05 (JackChow) | All FR |
| T1 | Add directory storage and approved development-scope input. Implemented in `0086_directory_projection.py` and `identity/directory.py`. | T0 | FR-1, AC-1, P2B-IT-01 |
| T2 | Implement trusted snapshot ingestion, tenant revision invalidation, import audit and live membership proof. Protected Run and Tool revalidation depend on the consumer work. | T1 | FR-2, AC-2, P2B-IT-02 |
| T3 | Integrate subject resolution, rollout and replay regression. Scoped organization ACL management, direct reads, keyword retrieval and stale worker rejection implemented. Positive Runtime replay and protected Tool dispatch remain open. | T2 sync proof, accepted Phase 2 and separate Knowledge subject activation | FR-3, AC-3, P2B-IT-03 |

## Reality register

| ID | Code seam | Observed behavior | Adjudication | Reviewer |
|---|---|---|---|---|
| R1 | `core_platform/platform_services/identity/access.py::principal`, `identity/staff.py::StaffDirectory` | Resolve or manage tenant users and roles. The current identity and staff paths provide no organization membership proof. | Keep subject rejection until there is an approved directory source and a verified projection. | Owner disposition pending |
| R2 | `applications/customer_service/grant_routes.py::create_grant` and `core_platform/authorization/repository.py::GrantRepository.evaluate` | Grant request validation and the `0084` constraint accept USER/ROLE only. The evaluator reads live user and tenant revision data. | Preserve the Tool grant subject boundary. Reuse tenant revision for membership changes. | Owner disposition pending |
| R3 | `core_platform/agent_runtime/worker.py::RuntimeWorker._execute` and `agent_runtime/engine.py::RuntimeEngine._prepared_messages` | The worker restores the persisted Run binding. It contains no live directory proof. | Verify live membership at protected decisions and before dispatch. Test restart and historical replay under T2/T3. | Owner disposition pending |
| R4 | `business_capabilities/knowledge/routes.py::create_acl_binding` and `knowledge/acl_reads.py::AclReads.require_document/disclosure` | Phase 2A provides protected direct reads, a disclosure revision check and a Knowledge-owned USER/ROLE table in `0085`. | Carry forward the [Phase 2 inventory](../phase-2-knowledge-acl/content-entrypoint-inventory.md). Any approved organization lane must recheck directory proof under the same disclosure contract. | Separate T3 disposition pending |
| R5 | `business_capabilities/knowledge/retrieval.py::Retrieval.search` and `knowledge/tools.py::KnowledgeToolContribution._search` | Retrieval filters to legacy libraries. The Phase 2A verdict records the remaining protected retrieval, runtime and replay scope. | Keep the protected lanes closed until end-to-end, revocation and replay checks exist for those consumers. | Separate T3 disposition pending |

> The rows above preserve the T0 baseline observations. For the accepted
> candidate, the stage gate is closed by [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06):
> R1–R4 are evidenced in the scoped directory and Knowledge HTTP lanes, and
> R5's positive protected Tool delivery belongs to the separate Knowledge ACL
> follow-on. Production directory disposition remains a production-activation
> prerequisite.

## T0 baseline and verification

- Local development branch `feat/authorization-phase-2b-organization-department` starts at `origin/integration` commit `ebf0d122c5eee3b740f1e860bb2175fe84e6cb0e`. The tree includes PR #211 and has a single Alembic head, `0085_knowledge_acl`. [Phase 2A owner acceptance](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) applies to the recorded Knowledge scope.
- Non-PostgreSQL tests on local Python 3.12.13 covered Phase 0 and 1 authorization and the Knowledge ACL evaluator, routes, inventory and persistence modules. The six selected modules returned **37 passed, 20 deselected** using `-m 'not postgres'`.
- A new test database on the local PostgreSQL 17 pgvector container upgraded cleanly to head. The four selected Phase 0/1 and Knowledge ACL routes/persistence modules returned **20 passed, 29 deselected** using `-m postgres`. Alembic reported 10 configuration deprecation warnings.
- An in-process ASGI probe against the registered grant and Knowledge ACL POST routes used synthetic UUIDs. Both `ORGANIZATION` and `DEPARTMENT` returned HTTP 422 on `body.subject_type` at both routes. The Knowledge dependency was stubbed and the probe had no database. This is request-validation evidence for the existing rejection behavior. P2B-IT-03 still requires persisted row counts and gated Knowledge replay.
- Backend Ruff lint and the architecture gate passed. This evidence covers the merged baseline. A1–A3 and C1–C3 still require implementation and application of the phase-specific test plan to the candidate.

Baseline regression commands from `backend/`. The PostgreSQL run used
`TEST_DATABASE_URL` and `AGENT_DATABASE_URL` from the same private test
environment file.

```sh
uv run pytest -q -m 'not postgres' tests/test_authorization_phase_0.py \
  tests/test_authorization_phase_1.py tests/test_knowledge_acl.py \
  tests/test_knowledge_acl_routes.py tests/test_knowledge_acl_inventory.py \
  tests/test_knowledge_acl_persistence.py
uv run alembic upgrade head
uv run pytest -q -m postgres tests/test_authorization_phase_0.py \
  tests/test_authorization_phase_1.py tests/test_knowledge_acl_routes.py \
  tests/test_knowledge_acl_persistence.py
uv run ruff check src tests
uv run python ../scripts/check_architecture.py
```

## Development decisions and remaining dependency

The requester directed development to continue on 2026-12-06. The development
candidate uses the [trusted synthetic source contract](03-technical-design.md#implemented-slice-contract).
The [allocation register](../migration-allocation-register.md) reserves
`0086_directory_projection` against `0085_knowledge_acl`. PostgreSQL owns the
tenant-local graph and the transaction boundary. External identifiers retain
their UUID and subject kind across removals and retries.

The signed Phase 2A scope covers direct reads and legacy-lane fail-closed
behavior. It explicitly excludes Phase 2B protected retrieval, historical
replay and the Knowledge Tool. The organization/department phase is
architecture Phase 2b. Its T3 still requires those protected consumers and a
separate Knowledge subject decision. The review candidate expands Knowledge ACL constraints in `0087`, under a
default-off scoped gate. Generic Tool grants retain USER/ROLE.

See the [test report](06-test-report.md) for executed cases and the
[acceptance report](07-acceptance-report.md) for the candidate verdict.
