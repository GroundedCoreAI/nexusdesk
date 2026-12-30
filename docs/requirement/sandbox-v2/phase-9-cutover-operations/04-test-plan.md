# Sandbox v2 · Phase 9 · Rehearse remote-only cutover and rollback — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2, 5, 6 · [Roadmap](../README.md)

## 1. Scope and method

Remove local Codex launch from the supported deployment while preserving unrelated services and recoverability. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Isolated production-like Linux pair, retained test data, previous qualified release and blocked remote endpoint. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P9-UT-01 | Resolve removed local target settings for a Codex Run | Never select a local target, even with a legacy configuration | FR-1 |
| P9-UT-02 | Select rollback with an incompatible image set | Retain the disabled state and continue original cleanup | FR-2 |
| P9-UT-03 | Evaluate missing, expired and wrong-tenant release bindings | Deny all unmatched grants and keep ordinary services available | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P9-IT-01 | Inspect both deployment images and disconnect OpenSandbox during a Run | No app-side Codex binary or spawn, unrelated ReAct remains available | FR-1 / AC-1 |
| P9-IT-02 | Roll forward and back with an active task and an unconfirmed destroy | No duplicate side effect, no lost record and a disabled route if no qualified release exists | FR-2 / AC-2 |
| P9-IT-03 | Exercise a controlled batch, revoke it, run reviewed offline calculation, simulation and replay | Only scoped attempts dispatch. Calculation contract preserved, no new simulation or replay calls | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P9-CM-01 | Boundary and evidence | Prove host process inventory, applied resource and egress limits, independent rollback, historical reads and no wider grants after upgrade | FR-1–3 |
| P9-CM-02 | Exercise rollback and observe dispatch | Freeze new attempts, drain or quarantine residual work and revoke temporary authority. Restore only an approved remote combination. With no compatible release, keep Codex disabled and maintain the original cleanup path. Never reverse migrations automatically. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_sandbox_react.py`](../../../../backend/tests/test_sandbox_react.py)
- [`backend/tests/test_sandbox_simulation_checks.py`](../../../../backend/tests/test_sandbox_simulation_checks.py)
- [`backend/tests/agent_execution/test_codex_registration.py`](../../../../backend/tests/agent_execution/test_codex_registration.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
