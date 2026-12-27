# Knowledge Phase 2B — Acceptance plan

> Status: Proposed for design review.
> Created: 2026-12-09 (Asia/Shanghai).
> Basis: [Goals](01-business-goals.md), [requirements](02-requirements.md) and [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner records the result against the tested SHA. The operator may also execute the tests. Phase acceptance certifies synthetic scoped behavior. Production activation requires a separate decision.

| ID | Acceptance operation | Pass evidence |
|---|---|---|
| A1 | Check each supported protected search mode and blocked backend state. | P2B-IT-01 shows only permitted excerpts at caller and ranker boundaries. |
| A2 | Revoke access after the first protected answer and replay. | P2B-IT-02 shows no revoked excerpt or derivative in the actual model payload after revocation. |
| A3 | Run the reviewed Knowledge Tool with cumulative allow and independently denied decisions. | P2B-IT-03 captures the live workflow and auditable denial before handler when applicable. |
| A4 | Exercise pilot readiness, baseline and rollback. | P2B-CM-01/02 establish safe defaults, preserved evidence, concurrency and scope isolation. |
| A5 | Verify repeatable examples and the deployed build after A1–A4 pass. | P2B-IT-04 records seed idempotency, the actual deployed SHA, and per-scenario HTTP and browser results. |

## Hard gates

- **C1** — No cross-scope disclosure or stale protected excerpt at the reranker, model, Tool result or export boundaries. Reuse P2B-IT-01–03 and P2B-CM-02.
- **C2** — Default-off and rollback preserve protected data and audit records. Any migration upgrades existing data without granting access. Reuse P2B-CM-01.
- **C3** — Deployment verification uses an isolated synthetic scope in the integration test environment. Match the deployed SHA to the acceptance evidence and record any inaccessible scenario as pending.

## Acceptance record

Record functional acceptance after A1–A4 and C1–C2. Then create quickstart examples and record A5/C3 as the final integration handoff. Record responsible owner, executor, date, SHA, result and remaining items. A successful deployment health check is evidence of availability only.
