# Sandbox v2 · Phase 7 · Extend tools under scoped policies — Tests

> Proposed · 2026-12-27 · P1 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 3, 5 · [Roadmap](../README.md)

## 1. Scope and method

Research authorized pages and transform media without widening permissions. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Controlled HTTPS site with redirects, authorized search fixture, private package mirror, synthetic image and short media clip. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P7-UT-01 | Resolve an allowed URL followed by a denied redirect | Block the redirect before connecting to its destination | FR-1 |
| P7-UT-02 | Disable one binary in the probed manifest | Mark the affected capability unavailable and leave independent tools usable | FR-2 |
| P7-UT-03 | Change a dependency hash in the lock | Reject before downloading the modified package | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P7-IT-01 | Use a synthetic dynamic page and capture a screenshot and sources, then encounter a denied redirect | Approved page and source are traceable, denied destination receives no request | FR-1 / AC-1 |
| P7-IT-02 | Extract fixture text and convert a short clip, then cancel another transformation | Known text and playable clip delivered, no partial file after cancellation | FR-2 / AC-2 |
| P7-IT-03 | Attempt an install with the flag off, authorize a pinned fixture, then create a fresh instance | Only the pinned fixture installs in scope, with no persistence or extra network grant | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P7-CM-01 | Boundary and evidence | Inspect DNS and egress receipts. Denied destinations have zero application requests. Offline calculations stay offline | FR-1–3 |
| P7-CM-02 | Exercise rollback and observe dispatch | Disable the affected grant, drain that image and restore its qualified predecessor. Remove transient dependencies with each instance. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_execution_sandbox.py`](../../../../backend/tests/test_execution_sandbox.py)
- [`backend/tests/test_skill_library_contracts.py`](../../../../backend/tests/test_skill_library_contracts.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
