# Sandbox v2 · Phase 3 · Mediate inference and external actions — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## 1. Scope and method

Keep durable secrets off the workload and retain control over every external effect. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Two tenants, private TLS endpoints, scripted streaming provider, mock business service and synthetic secret markers. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P3-UT-01 | Change audience, attempt and budget independently | Each invalid scope denies forwarding and records only a safe reason | FR-1 |
| P3-UT-02 | Mutate the target after approval | Approval no longer matches and no write is sent | FR-2 |
| P3-UT-03 | Expire a grant during an active turn | Subsequent calls fail and cancellation is signaled | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P3-IT-01 | Stream a synthetic answer then attempt a different model and tenant | Only the allowed request reaches the provider and usage is attributed to the correct Run | FR-1 / AC-1 |
| P3-IT-02 | Request an approved mock write twice, then edit its parameters | One effect, one durable receipt and a fresh approval required for changed parameters | FR-2 / AC-2 |
| P3-IT-03 | Revoke mid-turn and inspect observer and tool receipts | No subsequent authorized call, direct management access or late publication | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P3-CM-01 | Boundary and evidence | Inspect requests, logs, artifacts and child environments. No upstream or management key appears. Simulation and replay issue zero live operations | FR-1–3 |
| P3-CM-02 | Exercise rollback and observe dispatch | Revoke active grants, stop issuing scoped identities and drain in-flight requests. Reconcile outstanding business receipts. Never restore direct provider access for sandbox clients. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_codex_model_gateway_route.py`](../../../../backend/tests/test_codex_model_gateway_route.py)
- [`backend/tests/test_codex_credential_error_classification.py`](../../../../backend/tests/test_codex_credential_error_classification.py)
- [`backend/tests/test_sandbox_simulation_checks.py`](../../../../backend/tests/test_sandbox_simulation_checks.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
