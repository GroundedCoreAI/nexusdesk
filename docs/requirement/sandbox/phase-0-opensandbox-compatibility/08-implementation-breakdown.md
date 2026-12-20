# Phase 0 · Compatibility task breakdown

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [01](01-business-goals.md) · [02](02-requirements.md) · [03](03-technical-design.md) · [04](04-test-plan.md) · [05](05-acceptance-plan.md) · [review](../../../architecture/sandbox/sandbox-architecture-review.md) · `codex/docs-unified-roles-review` at `618862e`<br>
> Constraint · Official upstream tools on an isolated test deployment. No application integration.
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)
>
> Revised · 2026-12-20 · [Test report](06-test-report.md) · [Acceptance decision](07-acceptance-report.md) · [Linux retest matrix](retest.md). Phase 0 remains pending_env. Live Phase 1B dispatch remains blocked.

## 1. Tasks in dependency order

Pin the candidate, establish controlled access, run the normal path, then inject faults. Serialize instance tests within the pilot limit. Keep the independent observer until all instances are accounted for. Planned files below are test assets or sanitized evidence, never service configuration containing secrets.

| ID | Task and completion condition | Files or artifacts | Depends on | Trace |
|---|---|---|---|---|
| T1 | Resolve server, client and image versions. Inventory effective limits and negative configuration examples. | New test workspace `candidate.json` | — | FR-1, FR-4, AC-1, P0-UT-01, R1 |
| T2 | Prepare reviewed fixture, private endpoints, observer and reachable network controls. Validate input and result. | New fixture `scripts/main.py`, `input.json`, `endpoint-checks.json` | T1 | FR-1, AC-1, P0-IT-01 |
| T3 | Verify effective resource limits, filesystem separation and default-deny egress on Linux. | New `linux-controls.json` and sanitized host observations | T2 | FR-1, FR-4, AC-1, P0-IT-02 |
| T4 | Measure explicit teardown, timeout, cancellation and independent expiry after client death. | New `lifecycle.jsonl` with stage times and removal proof | T3 | FR-2, AC-2, P0-IT-03 |
| T5 | Drop successful create responses. Compare filtered and independent lookup, check foreign sentinel and exercise the no-filter path. | New `recovery.jsonl` and redacted request counts | T4 | FR-2, AC-2, P0-UT-02, P0-IT-04, P0-IT-05, R2 |
| T6 | Account for every instance and revoke test credentials. Attach manifest, recovery decision and timing observations to the test report. | Future `06-test-report.md` | T5 | FR-3, FR-4, AC-3, P0-CM-01, P0-CM-02 |
| T7 | Decide A1–A3 and C1–C3. Hand off qualified pins or record the blocking control. | Future `07-acceptance-report.md` | T6 | AC-1, AC-2, AC-3 |

## 2. Baseline discrepancies and decisions

### R1 · Trusted Host and external qualification

The [Host contract, lines 1–12](../../../../backend/src/agent_platform/core_platform/agent_execution/host/sandbox_provider.py#L1) explicitly limits local protections. The [application dependencies, line 10](../../../../backend/pyproject.toml#L10) do not qualify a remote service. Use the isolated SDK procedure in 03. Leave the application lockfile and Host unchanged.

### R2 · Declared lookup and actual recovery

The [adapter design](../phase-1-execution-isolation/03-technical-design.md#5-ambiguous-outcomes-and-bounded-recovery) identifies a metadata filter. Its presence in the SDK does not establish visibility on the candidate deployment. Record support, paging and fallback under 04 P0-IT-04/05. Reuse this evidence for Phase 1 C4 and repeat the integrated failure with a real application request.

## Development order update · 2026-12-20

Follow the [owner’s revised sequence](../README.md#development-sequence-update--2026-12-20). Develop with controlled doubles first. Keep qualification and deployment gates for real execution. See [local evidence and limitations](../local-verification.md).
