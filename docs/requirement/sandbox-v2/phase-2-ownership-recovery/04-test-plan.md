# Sandbox v2 · Phase 2 · Own and recover sandbox attempts — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and method

Assign each execution one owner and preserve safe cleanup through faults. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

PostgreSQL, two Workers, disposable instances, unrelated sentinel and dropped-response fixture. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P2-UT-01 | Submit one execution key with two different fingerprints | Reject the conflicting second request without a second reservation | FR-1 |
| P2-UT-02 | Supply duplicate matches on separate pages | Report ambiguous ownership and perform no adoption or deletion | FR-2 |
| P2-UT-03 | Deliver late success after cancellation | Keep cancellation terminal and suppress publication | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P2-IT-01 | Race two workers for one attempt and queue a second at capacity | One create receipt for the winning attempt, no instance for a cancelled queue entry | FR-1 / AC-1 |
| P2-IT-02 | Drop create and command acknowledgements separately and restart the owner | No second create or repeated effect, no sentinel deletion, stale epoch rejected | FR-2 / AC-2 |
| P2-IT-03 | Cancel a long job, drop destroy acknowledgement and query original endpoint | One terminal event. Capacity returns only on confirmed absence, with no late result | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P2-CM-01 | Boundary and evidence | Migrate clean and populated databases. Preserve the 0114 index and verify a stale worker cannot finalize another attempt | FR-1–3 |
| P2-CM-02 | Exercise rollback and observe dispatch | Stop admissions and retain the reconciliation worker, records and capacity holds until absence is proven. Do not downgrade away unresolved rows. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_sandbox_business_retest.py`](../../../../backend/tests/test_sandbox_business_retest.py)
- [`backend/tests/test_sandbox_react.py`](../../../../backend/tests/test_sandbox_react.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
