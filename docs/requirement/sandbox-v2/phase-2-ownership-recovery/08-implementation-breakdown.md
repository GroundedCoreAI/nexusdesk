# Sandbox v2 · Phase 2 · Line B implementation

> In progress · 2026-12-27 · [Design](03-technical-design.md) and 01–05 at 64e507ad plus local Line A

## 1. Dependency order

| ID | Change | Requires | Trace |
|---|---|---|---|
| T1 | 0123_codex_sandbox_runs, settings and environment example | 0122 | FR-1, CM-01 |
| T2 | integrations/sandbox/codex_runs.py queue, fencing, terminal records | T1 | FR-1–3 |
| T3 | SDK lifecycle, scoped inspection and restart reconciliation | T2 | FR-2–3 |
| T4 | tests/test_codex_sandbox_runs.py and isolated migration exercises | T1–3 | 04 |

## 2. Decisions

R1. Alembic reports a single 0122 head. Keep 0114 unchanged. Use a separate durable terminal event keyed by correlation.

R2. Line A has no approved execution host in this checkout. SDK metadata cannot independently prove host limits. Require a trusted host check before allocation and before use. Leave live dispatch disconnected. Keep unacknowledged create reservations when a listing is empty.

R3. The owner confirmed Line B covers only Phase 2. The concrete SDK binding and live fault injection await Line A qualification. T3 delivers the lifecycle contract and worker with synthetic receipts. The future adapter must normalize transport failures to OSError or TimeoutError and supply effective controls from the trusted host. The operator must run recovery with the original deployment client during rollback.

R4. The legacy business retest pinned an earlier script. The committed fixture and fixture.sha256 agree. Keep the assertion and update its expected digest to the reviewed fixture.
