# Phase 3 — Additional resource types: Test plan

> Status: Assistant/Profile slice approved for synthetic implementation and verification.
> Revised: 2026-12-06. Detailed Assistant/Profile test evidence mapping.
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

## Assistant/Profile verification (2026-12-06)

Use `tests/test_authorization_phase_3_profiles.py` on an isolated migrated PostgreSQL database, with an ASGI client and a scripted model response. The Profile selector carries the exact Agent UUID and published version. Both requests explicitly use the configured workspace. Exercise the following local cases before A4:

- P3-UT-04. Check Settings defaults and readiness preconditions. In the projection fixture, publish an eligible Agent, create a draft, archive a published Agent, disable a registered Tool, and publish an Agent in a separate tenant. Compare the returned fields and versions with the active publish pointer.
- P3-IT-04. Submit each denied candidate through the Run API and assert zero queued runs for those attempts. Publish a new version and verify both a subsequent old-version request and a previously queued Profile Run are stopped. Run an allowed Profile with a scripted request for the ungranted reviewed Tool and capture zero protected handler calls and zero Profile grant rows.
- P3-CM-01 (Profile). Compare off and shadow rejection, legacy admission and pre-feature fingerprint compatibility. Clear readiness, simulate decision-store failure, change the live authorization revision, and roll Profile mode back to off with a queued Run retained. Confirm the new-only fingerprint fences older workers.
- P3-CM-02 (Profile). Inspect allowed admission, stale-version rejection and worker restore records, plus a publication management audit. Fail a mandatory ledger write and verify the Run and conversation transaction unwinds. Check exact identity, scope, revision, action, outcome and payload redaction.

A1–A3 stay on their independent plans and await implementation evidence.


## Metric disclosure increment (2026-12-07)

P3-UT-02 exercises the internal immutable partition with groups of four and five, including the exact boundary of five. Exercise P3-IT-02's complementary-disclosure and foreign-scope assertions against the internal contract using the same snapshot for all query shapes. Require an exact day, catalog version and allowed dimension. This increment does not supply the serving-path, grant, audit or live-source evidence required by P3-IT-02 and A2.

## Assistant/Profile review follow-up (2026-12-07)

The P3-IT-04 follow-up exercises the real Profile HTTP surface with a workbench session issued for a synthetic SSO identity. It traverses a two-profile catalog one page at a time, checks that a non-ReAct snapshot with a model binding remains excluded, and changes the user's role after queuing a Run. The worker must refuse the Run before runtime construction. The test uses the existing enterprise identity service and does not involve an external identity provider.

For the P3-CM-01 compatibility observation, load the pre-Profile worker implementation from the recorded base commit in the isolated test harness and claim one Profile Run and one ordinary Run against the same PostgreSQL queue. Verify that the worker refuses the Profile Run at the fingerprint check and still processes the ordinary Run.

## A1 publication prerequisite verification (2026-12-07)

Exercise the Phase 3 ticket lookup contract through the authenticated Skill draft test, readiness and publish APIs. Prove default-off and cross-workspace denial, local UUID input validation, approved fixture output, output-schema rejection, and exact dependency matching. A passed offline test must support a real immutable publish without touching the model gateway, retrieval, Tool invocation or customer ticket handler. Treat this as P3-IT-01 publication evidence. Worker dispatch, release binding and the `SKILL/USE` ledger still need separate tests.
