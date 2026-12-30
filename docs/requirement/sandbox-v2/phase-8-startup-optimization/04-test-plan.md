# Sandbox v2 · Phase 8 · Optimize allocation with optional clean standby — Tests

> Proposed · 2026-12-27 · P1 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2.1, 4.1, 5 · [Roadmap](../README.md)

## 1. Scope and method

Reduce idle wait without reusing user instances or hiding capacity costs. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Two Workers, shared atomic claim state, one pinned policy group, cancellation and store outage fixtures. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P8-UT-01 | Separate overlapping spans in a synthetic timeline | Compute time until both engine and input readiness from allocation start, excluding queue and model | FR-1 |
| P8-UT-02 | Check a mismatched digest and insufficient TTL | Discard the candidate before binding data | FR-2 |
| P8-UT-03 | Distinguish empty, unavailable and uncertain claim results | Only confirmed empty allows quota-checked new creation | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P8-IT-01 | Compare cached small input, larger file transfer and delayed model fixtures | P50 and P95 dimensions are interpretable, user wait is separate and Quickstart keeps zero idle | FR-1 / AC-1 |
| P8-IT-02 | Race workers for one standby and inspect before staging and after completion | One owner, no preloaded user material, used instance destroyed and never reissued | FR-2 / AC-2 |
| P8-IT-03 | Exercise a miss, queue cancellation, state store loss and a lost claim response | No duplicate instance, no bypass of quota and no user data in a disputed instance | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P8-CM-01 | Boundary and evidence | Reconcile every idle, claimed, draining and unknown instance against the shared budget. No completed instance returns to idle | FR-1–3 |
| P8-CM-02 | Exercise rollback and observe dispatch | Set maximum idle to zero, drain obsolete blank instances by verified ownership, allow active runs to finish and reconcile unknowns. Retain on-demand OpenSandbox execution when safe. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_opensandbox_adapter.py`](../../../../backend/tests/test_opensandbox_adapter.py)
- [`backend/tests/test_sandbox_business_retest.py`](../../../../backend/tests/test_sandbox_business_retest.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
