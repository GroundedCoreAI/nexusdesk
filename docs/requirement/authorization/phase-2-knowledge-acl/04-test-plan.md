# Phase 2 — Knowledge ACL: Test plan

> Status: Requirements baseline approved. Phase 2A fully accepted by owner JackChow on 2026-12-06; Phase 2B is a separate subsequent delivery.
> Revised: 2026-12-05; acceptance recorded 2026-12-06 in [07 §12](07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06).
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [technical design](03-technical-design.md).

## Scope and fixtures

Use synthetic tenants, businesses, workspaces, users and resources. Run pure evaluator cases and targeted PostgreSQL cases using isolated Docker fixtures. Use local stub transports and fake model captures where a consumer exists. Advance expiry with the fixture clock rather than waiting. Scope CI and performance measurements as evidence outside acceptance gates.

## Cases

| ID | Invocation | Expected evidence | Trace |
|---|---|---|---|
| P2-UT-01 | Pure contract fixture for Evaluate protected KB and Document access | Feed the proposed evaluator an empty protected ACL and a linked document; expect ACL_DENY with no matched IDs. | FR-1, AC-1 |
| P2-IT-01 | Synthetic API/worker fixture for Evaluate protected KB and Document access | Enroll synthetic KB A and B and link one document to both; fetch using a denied parent path and with an empty ACL, then assert 404 and scoped deny rows. Run ACL-PATH: A succeeds with independent authority, B denies; then a document-wide deny makes both deny. | FR-1, AC-1 |
| P2-UT-02 | Pure contract fixture for Manage ACL and guard direct reads | Normalize two identical active binding keys; assert same key; reject ORGANIZATION while only USER/ROLE are supported. | FR-2, AC-2 |
| P2-IT-02 | Synthetic API/worker fixture for Manage ACL and guard direct reads | POST the same binding twice, revoke it, then GET source/download/preview; assert one active ID before revoke, revision advances and no body is returned after revoke. | FR-2, AC-2 |
| P2-UT-03 | Pure contract fixture for Filter protected retrieval | Give adapter scope version r2 and projection r1; assert no vector call. Assert maximum candidate count is enforced. | FR-3, AC-3 |
| P2-IT-03 | Synthetic API/worker fixture for Filter protected retrieval | Seed higher-ranked denied chunks and one allowed chunk; capture pgvector plans, Milvus filter where supported and reranker inputs; assert exact allowed IDs and no denied excerpts. Simulate backend outage. | FR-3, AC-3 |
| P2-UT-04 | Pure contract fixture for Revoke and revalidate history | Pass a prior result with a revoked source and a legacy summary without provenance; assert both omitted from protected input. | FR-4, AC-4 |
| P2-IT-04 | Synthetic API/worker fixture for Revoke and revalidate history | Pause projection at r1, revoke at r2 and resume a queued run. Capture next model request. Restart projection worker, assert document filter metadata reaches r2 and embedding calls stay zero. | FR-4, AC-4 |
| P2-UT-05 | Pure contract fixture for Gate the knowledge query Tool | Combine a Tool allow with an ACL deny; assert composed denial despite a matching grant. | FR-5, AC-5 |
| P2-IT-05 | Synthetic API/worker fixture for Gate the knowledge query Tool | Run an authorized synthetic query in the protected lane, revoke Document access and repeat. Fail the ledger, then roll back; assert zero provider calls on required ledger fault and preserved ACL/audit rows. | FR-5, AC-5 |
| P2-UT-06 | Pure contract fixture for Enroll libraries explicitly | Resolve a missing disposition and an enrolled KB with no ALLOW; assert neither authorizes protected retrieval. | FR-6, AC-6 |
| P2-IT-06 | Synthetic API/worker fixture for Enroll libraries explicitly | Populate legacy KB A and protected candidate B; migrate, apply reviewed disposition for B, then query with local/SSO, service and missing principals. Compare A before/after and inspect B deny records. | FR-6, AC-6 |
| P2-CM-01 | Startup, rollout and rollback | Test each 03 mode with missing principal, invalid scope, stale revision, decision-store fault and unavailable ledger. Verify readiness denial, shadow parity, off rollback and row retention. Exercise clean/populated migration when applicable. | FR-1, AC-1; 03 modes |
| P2-CM-02 | Sample one ALLOW and one DENY plus a management mutation | Validate every field in the shared decision contract, actual matched IDs where applicable, correct scope/revision and absence of private payload; verify redacted export where in scope. | FR-1, AC-1; 03 audit |
| P2-CM-03 | Enumerate content entry points and register a synthetic unguarded endpoint | The inventory test fails on the new endpoint and is green with an approved ACL/disabled disposition and behavior case. | FR-2, FR-5, AC-2, AC-5 |

Execute relevant Phase 0/1 regressions and record actual node IDs and results in 06.

Freeze depends on [AUTH-06](adr-auth-06-collection-boundary.md), the [library disposition](library-enrollment-disposition.md) and the [content inventory](content-entrypoint-inventory.md).

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.
