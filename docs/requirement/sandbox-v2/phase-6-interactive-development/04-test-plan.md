# Sandbox v2 · Phase 6 · Support App Server and project continuity — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 5, 6 · [Roadmap](../README.md)

## 1. Scope and method

Continue a software project in a fresh sandbox while preserving interactive approval and interruption. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Authenticated relay, two isolated project fixtures, pinned Git, Python and Node toolchain, two owners. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P6-UT-01 | Replay a response from an earlier turn | Ignore the stale response and preserve the pending request | FR-1 |
| P6-UT-02 | Filter a manifest containing hidden credentials and dependency trees | Omit sensitive paths, caches and dependencies from the export | FR-2 |
| P6-UT-03 | Supply a mismatched project digest | Refuse the restore before exposing any file | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P6-IT-01 | Initialize, start, approve, interrupt and disconnect two concurrent turns | Correct turn receives the control exactly once, no silent protocol switch | FR-1 / AC-1 |
| P6-IT-02 | Edit sample Python and Node projects and run one failing then corrected test | Failure is visible, corrected tests pass and the exported changes reproduce the edit | FR-2 / AC-2 |
| P6-IT-03 | Destroy the original sandbox and resume the approved project in a different instance | Previous edits persist, unauthorized sessions fail and runtime secrets are absent | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P6-CM-01 | Boundary and evidence | Check tenant and version binding on every restore. Neither approval messages nor session snapshots contain upstream keys or reusable tokens | FR-1–3 |
| P6-CM-02 | Exercise rollback and observe dispatch | Drain interactive turns and disable the protocol. Retain readable project versions. Explicitly chosen CLI tasks may run independently, never as a hidden protocol switch. | AC-1–3 |

## 6. Regression

- [`backend/tests/agent_execution/test_codex_app_server.py`](../../../../backend/tests/agent_execution/test_codex_app_server.py)
- [`backend/tests/agent_execution/test_codex_controls.py`](../../../../backend/tests/agent_execution/test_codex_controls.py)
- [`backend/tests/agent_execution/test_codex_contract.py`](../../../../backend/tests/agent_execution/test_codex_contract.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
