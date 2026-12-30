# Sandbox v2 · Phase 1 · Deploy the service and pin the images — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 2.1, 3 · [Roadmap](../README.md)

## 1. Scope and method

Provision the same verified service for Quickstart and production without coupling its lifecycle to app upgrades. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

Two fresh Compose projects and a separately managed HTTPS endpoint, POSIX and PowerShell launchers. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P1-UT-01 | Derive distinct names for two installation IDs | Project, network and state names differ and are stable on rerun | FR-1 |
| P1-UT-02 | Reject invalid mode or plaintext URL | Reject configuration before starting or modifying services | FR-2 |
| P1-UT-03 | Compare manifest against a mismatched cache inventory | Report missing digest and deny admission without pulling in the request path | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P1-IT-01 | Run both launchers twice and perform an app-only update | Each installation keeps its own server identity, keys and state across reruns | FR-1 / AC-1 |
| P1-IT-02 | Select an external endpoint and repeat with a wrong key | Successful verification changes no resources and bad credentials block only sandbox readiness | FR-2 / AC-2 |
| P1-IT-03 | Start with a missing helper, then prepare the complete set and run an authorized probe | Preparing changes to ready only after validation. Health alone grants no execution | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P1-CM-01 | Boundary and evidence | Compare networks, volumes, service IDs and credentials across projects. No management socket in app, Worker or task containers | FR-1–3 |
| P1-CM-02 | Exercise rollback and observe dispatch | Drain before changing server versions. Restore the last qualified manifest and retained state. Never delete volumes or mutate an external deployment on app rollback. | AC-1–3 |

## 6. Regression

- [`qa/opensandbox/README.md`](../../../../qa/opensandbox/README.md)
- [`backend/tests/test_opensandbox_adapter.py`](../../../../backend/tests/test_opensandbox_adapter.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
