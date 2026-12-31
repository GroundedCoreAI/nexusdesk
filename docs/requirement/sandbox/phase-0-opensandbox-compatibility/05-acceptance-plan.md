# Phase 0 · Compatibility acceptance plan

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [AC-1–AC-3](02-requirements.md#acceptance-criteria), [test plan](04-test-plan.md)
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## 1. Scope and responsibility

One owner may execute and decide. Reuse case evidence from the test report. The decision covers only this Linux combination and reviewed fixtures.

## 2. Environment and prerequisites

Require the isolated Linux environment, pinned inventory, independent observer, applicable test results, passing regressions and no open P0/P1. A missing functional environment is `pending_env` with a named follow-up. Desktop wiring cannot close Linux checks.

## 3. Functional checks

| ID | Step | Pass condition | Evidence |
|---|---|---|---|
| A1 / AC-1 | Verify fixed input, endpoint isolation and effective Linux controls. | 2500 cents and all required controls proven against valid reference targets. | P0-UT-01, P0-IT-01, P0-IT-02 |
| A2 / AC-2 | Reconstruct lost create, unavailable lookup, cancellation and client death. | Single create per attempt, verified cleanup, no replay or foreign deletion. | P0-UT-02, P0-IT-03, P0-IT-04, P0-IT-05 |
| A3 / AC-3 | Review the candidate handoff and withdrawal. | Matching versions, restricted scope, no outstanding instances or application changes. | P0-CM-01, P0-CM-02 |

## 4. Manual checks

- A2 · Confirm the independent observer can see every relevant state on the original deployment, including instances the test client cannot enumerate.
- A3 · Inspect the redacted handoff for reusable credentials or raw diagnostic payloads.

## 5. Hard gates

| ID | Boundary | Required evidence |
|---|---|---|
| C1 | Isolation and secrets | A1 and P0-CM-01 establish effective Linux controls, protected endpoints and clean withdrawal. |
| C2 | Ownership and cleanup | A2 establishes actual filter behavior and authoritative no-filter recovery. Unsupported filtering is acceptable only with the proven fallback. |
| C3 | Scope | A3 binds the decision to the exact tested combination. No application access granted. |

## 6. Decision and single record

Pass requires all A/C checks and zero open P0/P1. Conditional acceptance is limited to non-gate P2/P3 with owner and due date. Failed or skipped gates cannot pass. Retest after correction. Performance, CI and historical data are outside acceptance. Record the decision once in `07-acceptance-report.md` after acceptance. High-risk execution stays disabled pending independent security and operations approval bound to SHA, tenants, batch, evidence and revocation criteria.

| Owner | Executor | Date | SHA | Decision | Evidence and remaining work |
|---|---|---|---|---|---|
| TBD | May be owner | TBD | TBD | Pending | TBD |
