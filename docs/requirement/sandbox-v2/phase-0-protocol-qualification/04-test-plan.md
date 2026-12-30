# Sandbox v2 · Phase 0 · Qualify the remote protocols — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and method

Identify which Codex protocols can safely run in a disposable instance. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Dedicated Linux Docker host, isolated gateway, synthetic model, SDK 1.3.1 and CLI 0.177.0 as trial inputs. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P0-UT-01 | Alter the pinned image and expiry in a fake response | Reject before upload and keep the candidate unqualified | FR-1 |
| P0-UT-02 | Split one JSON event across reads and inject a truncated tail | Emit one complete record, flag the incomplete tail and never synthesize success | FR-2 |
| P0-UT-03 | Reject unexpected JSON-RPC response IDs | Discard unmatched replies without advancing a turn | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P0-IT-01 | Create a candidate and check the permitted model fixture and prohibited peer path | Only the approved endpoint works and no management credential reaches the workload | FR-1 / AC-1 |
| P0-IT-02 | Run a fixed file task, observe an event before exit, then cancel a second run | One correct file and exit, cancellation stops children and both instances are verified absent | FR-2 / AC-2 |
| P0-IT-03 | Round-trip an approval and interruption, then drop the channel | Evidence identifies a usable duplex route or documents a blocked route with no local or CLI substitution | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P0-CM-01 | Boundary and evidence | Reconcile observed instance IDs with test intents. An unrelated sentinel must survive all fault cases | FR-1–3 |
| P0-CM-02 | Exercise rollback and observe dispatch | Remove only owned trial instances after verification. Invalidate the candidate evidence on any pin change. Keep unsupported protocols closed. | AC-1–3 |

## 6. Regression

- [`qa/opensandbox/test_retest.py`](../../../../qa/opensandbox/test_retest.py)
- [`backend/tests/test_opensandbox_adapter.py`](../../../../backend/tests/test_opensandbox_adapter.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
