# Sandbox v2 · Line A implementation notes
> In progress · 2026-12-27 · Baseline 64e507ad · [Tests](04-test-plan.md)

| ID | Deliverable | Dependency | Trace |
|---|---|---|---|
| T1 | Fixed synthetic CLI and App Server fixtures under qa/opensandbox | Pinned CLI | FR-2, FR-3 |
| T2 | Candidate checks and remote SDK transport | T1, private HTTPS endpoint | FR-1–3 |
| T3 | Independent service composition and cache preparation in deploy/opensandbox | Release pins | Phase 1 FR-1–3 |
| T4 | Readiness and protocol regression tests | T1–3 | P0-UT, P1-UT |

## Scope decisions

Local Docker Desktop can demonstrate protocol behavior only. Keep service activation explicit until a dedicated Linux qualification is recorded. Do not alter the retained project topology. A synthetic loopback server in the fixture replaces real inference and never handles customer input. Separate CLI, local duplex and remote duplex evidence. Pooling remains disabled pending Phase 4 timing and ownership evidence.
