# Phase 2b — Organization and department: Test plan

> Status: Executed and accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Positive Tool verification belongs to the separate Knowledge ACL follow-on.
> Revised: 2026-12-06 (Asia/Shanghai). Refreshed after development review.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [technical design](03-technical-design.md).

## Scope and fixtures

Use synthetic tenants, businesses, workspaces, users and resources. Run pure evaluator cases and targeted PostgreSQL cases using isolated Docker fixtures. Use local stub transports and fake model captures where a consumer exists. Advance expiry with the fixture clock rather than waiting. Scope CI and performance measurements as evidence outside acceptance gates.

## Cases

| ID | Invocation | Expected evidence | Trace |
|---|---|---|---|
| P2B-UT-01 | Pure contract fixture for Resolve organization identity | Resolve tenant A and B external department dept-01; assert different canonical UUIDs, and reject A→B parent and manager edges. | FR-1, AC-1 |
| P2B-IT-01 | Synthetic API/worker fixture for Resolve organization identity | Build ORG-ISO-01 with A/B identical external IDs, add reporting-only edge, then read protected content. Assert no B document or audit visible to A and no membership from reporting. | FR-1, AC-1 |
| P2B-UT-02 | Pure contract fixture for Synchronize and revalidate | Apply cursor 10 removal then cursor 9 addition and duplicate 10; tombstone and revision remain unchanged after replay. | FR-2, AC-2 |
| P2B-IT-02 | Synthetic API/worker fixture for Synchronize and revalidate | Move a member, restart worker and resume two Runs with old membership/changed policy revisions. Inject clock beyond fixture freshness bound and assert old department denied, no handler call and current revision recorded. | FR-2, AC-2 |
| P2B-UT-03 | Pure contract fixture for Enable organizational ACL subjects | Evaluate DEPARTMENT while disabled and while source stale; assert distinct reason codes and no grant match. | FR-3, AC-3 |
| P2B-IT-03 | Synthetic API/worker fixture for Enable organizational ACL subjects | POST ORGANIZATION and DEPARTMENT to grant and Knowledge ACL APIs with gate off; assert no rows. With gated Knowledge fixture, move the member and replay historical read; verify new scope only. | FR-3, AC-3 |
| P2B-CM-01 | Startup, rollout and rollback | Test each 03 mode with missing principal, invalid scope, stale revision, decision-store fault and unavailable ledger. Verify readiness denial, shadow parity, off rollback and row retention. Exercise clean/populated migration when applicable. | FR-1, AC-1; 03 modes |
| P2B-CM-02 | Sample one ALLOW and one DENY plus a management mutation | Validate every field in the shared decision contract, actual matched IDs where applicable, correct scope/revision and absence of private payload; verify redacted export where in scope. | FR-1, AC-1; 03 audit |

Execute relevant Phase 0/1 regressions and record actual node IDs and results in 06.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.
