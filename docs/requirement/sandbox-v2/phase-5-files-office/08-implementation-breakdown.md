# Line D implementation breakdown

> In development · 2026-12-27 · Phase 1, 5 and 7 plans 01–05 at 64e507ad plus working tree

## Tasks in dependency order

| ID | Work | Files | Depends on | Trace |
|---|---|---|---|---|
| T1 | Build non-root Ubuntu, tools and pinned CLI | sandbox/images/codex | Existing CLI pin | P1 FR-3 |
| T2 | Inventory versions, probe availability and match reviewed Skills | sandbox/toolchain, sandbox/manifests, sandbox/skills | T1 | P1 FR-3, P7 UT-02 |
| T3 | Verify office rendering, development, analytics, browser and media offline | sandbox/tests, sandbox/benchmarks | T2 | P5 FR-2, P7 FR-1/2 |

## Reconciliation

R1. Line C's local acceptance leaves remote enforcement pending. Use isolated synthetic fixtures only. Image contents confer no permissions. Keep private publication, remote grants, installation, scans and deployment qualification separate from this image self-check.

## Line E · 2026-12-27

| ID | Work | Files | Depends on | Trace |
|---|---|---|---|---|
| E1 | Version ledger and integrity | 0124, attachments/ingestion.py | 0123a | FR-3 |
| E2 | Bound transfer and publication | attachment_inputs.py, attachments/artifacts.py, codex_runs.py | E1 | FR-1–3 |
| E3 | Preview and reuse | attachment_routes.py, frontend-workspace | E2 | FR-3 |

R2. The workspace owns authenticated file history. The worker supplies a command port but has no qualified remote file client yet. Keep publication disabled by default.
