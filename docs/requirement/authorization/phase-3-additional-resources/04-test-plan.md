# Phase 3 — Additional resource types: Test plan

> Status: Draft for requirements review. Implementation and verification have not started.
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Requirements](02-requirements.md) and [technical design](03-technical-design.md).

## Scope and fixtures

Use synthetic tenants, businesses, workspaces, users and resources. Run pure evaluator cases and targeted PostgreSQL cases using isolated Docker fixtures. Use local stub transports and fake model captures where a consumer exists. Advance expiry with the fixture clock rather than waiting. Scope CI and performance measurements as evidence outside acceptance gates.

## Cases

| ID | Invocation | Expected evidence | Trace |
|---|---|---|---|
| P3-UT-01 | Pure contract fixture for Reviewed Skill query adapter | Given active v2 and requested v1, resolve version mismatch; simulate with a provider that raises on any live call. | FR-1, AC-1 |
| P3-IT-01 | Synthetic API/worker fixture for Reviewed Skill query adapter | Test global publication, application release, simulator and direct gateway from the inventory; assert simulator and disabled paths have zero upstream calls and successful reviewed query has both decisions. | FR-1, AC-1 |
| P3-UT-02 | Pure contract fixture for Controlled aggregate Metric query | Build fixture with proposed k=5 and group counts 4 and 5; assert group 4 suppressed, group 5 only under approved disclosure profile. | FR-2, AC-2 |
| P3-IT-02 | Synthetic API/worker fixture for Controlled aggregate Metric query | Use synthetic counts total=8 and segment A=5, hidden B=3, with requests for total and A. Assert the release policy blocks a pair that would reveal B. Reject forbidden dimensions and foreign scopes. | FR-2, AC-2 |
| P3-UT-03 | Pure contract fixture for Application and Tab access | Map guessed Tab slug to no route and old release to version mismatch. | FR-3, AC-3 |
| P3-IT-03 | Synthetic API/worker fixture for Application and Tab access | Publish v2, revoke a synthetic tab grant, then call discovery, copied route and backing API with old v1 and foreign user. Assert no body and consistent reason records. | FR-3, AC-3 |
| P3-UT-04 | Pure contract fixture for Assistant/Profile view | Project hidden, archived and active versions; only an active version with actionable permission is visible. | FR-4, AC-4 |
| P3-IT-04 | Synthetic API/worker fixture for Assistant/Profile view | Try foreign and archived version admissions, then run an allowed Profile with ungranted ticket Tool. Assert no Tool handler call or grant rows for Profile. | FR-4, AC-4 |
| P3-CM-01 | Startup, rollout and rollback | Test each 03 mode with missing principal, invalid scope, stale revision, decision-store fault and unavailable ledger. Verify readiness denial, shadow parity, off rollback and row retention. Exercise clean/populated migration when applicable. | FR-1, AC-1; 03 modes |
| P3-CM-02 | Sample one ALLOW and one DENY plus a management mutation | Validate every field in the shared decision contract, actual matched IDs where applicable, correct scope/revision and absence of private payload; verify redacted export where in scope. | FR-1, AC-1; 03 audit |

Execute relevant Phase 0/1 regressions and record actual node IDs and results in 06.

Use the [shared decision contract](../shared-decision-contract.md) as draft evidence guidance under the architecture baseline.

Wrong-action fixtures must reject Skill INVOKE, Metric INVOKE and Tab READ before persistence. The approved pairs are SKILL/USE, METRIC/QUERY, APPLICATION/ACCESS and TAB/ACCESS. An approved Skill USE still needs TOOL/INVOKE on the underlying Tool.
