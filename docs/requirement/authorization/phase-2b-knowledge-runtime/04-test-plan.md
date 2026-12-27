# Knowledge Phase 2B — Test plan

> Status: Proposed for design review.
> Created: 2026-12-09 (Asia/Shanghai).
> Basis: [Requirements](02-requirements.md) and [technical design](03-technical-design.md).

## Environment

Use an isolated PostgreSQL instance with pgvector in Docker, scoped synthetic users and libraries, and controlled embedding, reranking and model fixtures that capture requests at their actual integration boundaries. Use a separate quickstart Compose project for seed verification and the authorized integration test server for deployed smoke tests.

| ID | Test | Pass condition | Trace |
|---|---|---|---|
| P2B-UT-01 | Candidate set, bounds and relevance | Only the exact allowed published set contributes to candidate selection and reranker IDs. Invalid thresholds and unsupported modes return defined errors. | FR-1 |
| P2B-UT-02 | Replay sanitation | Revoked, expired, stale-version and unknown provenance omit dependent messages and summaries. Valid turns retain well-formed message sequences. | FR-2 |
| P2B-IT-01 | Live HTTP search | Keyword, pgvector and hybrid return the authorized chunk despite closer denied candidates. Capture reranker input. Reject unsupported and stale index states before embedding and search. | AC-1 |
| P2B-IT-02 | ReAct next model request and resume | Capture first positive disclosure, revoke it, then inspect model inputs after next turn and worker resume or retry. Verify projection-only refresh invokes no embedding. | AC-2 |
| P2B-IT-03 | Protected Tool through normal dispatch | Vary IAM, policy, Profile, exact grant, document permission, ledger availability and ownership independently. Assert scope, resource version, handler count and metadata-only decision. | AC-3 |
| P2B-CM-01 | Off, on and rollback | Scope and runtime readiness enforced. Existing direct Knowledge reads and legacy flows retain their prior behavior. Rollback retains evidence. | AC-4 |
| P2B-CM-02 | Isolation and concurrent changes | Cross tenant, business or workspace access fails before disclosure. Inject revocation during retrieval and before model handoff. Inspect audit and event records for absent protected text. | AC-1–AC-4 |
| P2B-IT-04 | Quickstart and server | After A1–A4, run clean install and repeat startup. Execute allowed, denied and revoke scenarios on the deployed integration SHA. | AC-5 |

## Exit criteria

The scoped retrieval, replay and Tool scenarios and applicable isolation and rollback checks pass. Existing ACL, grant, Worker and Knowledge regression tests pass. No open P0/P1 remains in the phase. Record automated evidence before producing sample datasets and record server results separately from local acceptance.
