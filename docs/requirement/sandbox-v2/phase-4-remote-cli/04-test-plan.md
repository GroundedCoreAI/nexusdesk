# Sandbox v2 · Phase 4 · Run Codex CLI remotely and measure readiness — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 2.1, 3, 5 · [Roadmap](../README.md)

## 1. Scope and method

Run a bounded coding task in an exclusive sandbox and explain user-visible wait time. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Pinned image, real SDK, synthetic model and scoped Skill, Worker and Run Inspector. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P4-UT-01 | Parse split JSON lines and bound oversized output | Emit complete events in order and stop at the configured output bound | FR-1 |
| P4-UT-02 | Declare a tool present but unauthorized | Exclude the tool from the effective set despite its installation | FR-2 |
| P4-UT-03 | Feed missing and overlapping timestamps | Mark missing samples unknown and do not add overlapping intervals | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P4-IT-01 | Run a Python edit and test, interrupt a second run, then disconnect Server | Correct exit and ordered events, cancellation verified and zero local spawns | FR-1 / AC-1 |
| P4-IT-02 | Stage a signed-off Skill then change its digest and remove one required binary | Only validated Skill files reach the attempt and blocked variants never execute | FR-2 / AC-2 |
| P4-IT-03 | Compare cached small-input and delayed-model executions in Run Inspector | First response delay changes the model metric without inflating readiness. No raw prompt in events | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P4-CM-01 | Boundary and evidence | Observe host and sandbox processes. Codex and every child run inside the bound instance. Disabled and failed remote routes never use the local runner | FR-1–3 |
| P4-CM-02 | Exercise rollback and observe dispatch | Disable new Codex attempts, retain cleanup and historical event readers. Restore only a previously qualified remote image. Other engines keep their registrations. | AC-1–3 |

## 6. Regression

- [`backend/tests/agent_execution/test_codex_adapter_unit.py`](../../../../backend/tests/agent_execution/test_codex_adapter_unit.py)
- [`backend/tests/agent_execution/test_codex_registration.py`](../../../../backend/tests/agent_execution/test_codex_registration.py)
- [`backend/tests/agent_execution/test_codex_events.py`](../../../../backend/tests/agent_execution/test_codex_events.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
