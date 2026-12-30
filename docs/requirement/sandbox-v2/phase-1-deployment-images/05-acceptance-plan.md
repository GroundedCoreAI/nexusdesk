# Sandbox v2 · Phase 1 · Deploy the service and pin the images — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 2.1, 3 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess version manifest, deployment inventory and separate health indicators. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 0](../phase-0-protocol-qualification/05-acceptance-plan.md).

Environment · Two fresh Compose projects and a separately managed HTTPS endpoint, POSIX and PowerShell launchers. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Run both launchers twice and perform an app-only update | Each installation keeps its own server identity, keys and state across reruns | AC-1 | P1-IT-01 |
| A2 | Select an external endpoint and repeat with a wrong key | Successful verification changes no resources and bad credentials block only sandbox readiness | AC-2 | P1-IT-02 |
| A3 | Start with a missing helper, then prepare the complete set and run an authorized probe | Preparing changes to ready only after validation. Health alone grants no execution | AC-3 | P1-IT-03 |

## 4. Manual check

A1 · Compare installation names and operator diagnostics on both launchers. There must be no manual key editing or secret display.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Compare networks, volumes, service IDs and credentials across projects. No management socket in app, Worker or task containers | P1-CM-01 |
| C2 | Drain before changing server versions. Restore the last qualified manifest and retained state. Never delete volumes or mutate an external deployment on app rollback. | P1-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
