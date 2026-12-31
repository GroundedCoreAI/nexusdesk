# Sandbox v2 · Phase 7 · Extend tools under scoped policies — Acceptance

> Proposed · 2026-12-27 · P1 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 3, 5 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess reproducible research, media and package policy evidence. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 5](../phase-5-files-office/05-acceptance-plan.md).

Environment · Controlled HTTPS site with redirects, authorized search fixture, private package mirror, synthetic image and short media clip. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Use a synthetic dynamic page and capture a screenshot and sources, then encounter a denied redirect | Approved page and source are traceable, denied destination receives no request | AC-1 | P7-IT-01 |
| A2 | Extract fixture text and convert a short clip, then cancel another transformation | Known text and playable clip delivered, no partial file after cancellation | AC-2 | P7-IT-02 |
| A3 | Attempt an install with the flag off, authorize a pinned fixture, then create a fresh instance | Only the pinned fixture installs in scope, with no persistence or extra network grant | AC-3 | P7-IT-03 |

## 4. Manual check

A1 · Compare the displayed citation and screenshot with the approved fixture.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Inspect DNS and egress receipts. Denied destinations have zero application requests. Offline calculations stay offline | P7-CM-01 |
| C2 | Disable the affected grant, drain that image and restore its qualified predecessor. Remove transient dependencies with each instance. | P7-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
