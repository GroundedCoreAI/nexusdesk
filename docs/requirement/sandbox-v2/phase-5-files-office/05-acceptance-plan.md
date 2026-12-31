# Sandbox v2 · Phase 5 · Deliver private files and office outputs — Acceptance

> Proposed · 2026-12-27 · P0 · [Tests](04-test-plan.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 4.1 · [Roadmap](../README.md)

## 1. Scope and responsibility

One acceptance owner can execute and decide. Assess cSV to verified workbook to authorized next-Run edit on both stores. Reuse the [test plan](04-test-plan.md) results. No separate UAT round.

## 2. Preconditions

[Phase 4](../phase-4-remote-cli/05-acceptance-plan.md).

Environment · PostgreSQL-only Quickstart fixture and private S3 or MinIO fixture, two principals and a CSV with values 10 and 15. Record environment, synthetic scope and target revision. Require all applicable test results and no open P0/P1 defects.

## 3. Functional acceptance

| ID | Action | Pass criterion | Trace | Evidence |
| --- | --- | --- | --- | --- |
| A1 | Run DB and S3 fixtures with selected and unrelated files, then revoke during transfer | Only selected verified files appear. No bucket mount or inherited access. Revocation stops transfer | AC-1 | P5-IT-01 |
| A2 | Produce XLSX from CSV, exercise Word, slides and PDF with CJK text, submit a malformed variant | Workbook total equals 25, other files render legibly and invalid output has no public reference | AC-2 | P5-IT-02 |
| A3 | Destroy original instance, add a chart in a fresh one, then request V1 as another user | V1 hash unchanged, V2 contains the chart, cross-user read denied and retry publishes once | AC-3 | P5-IT-03 |

## 4. Manual check

A2 · Open the workbook, slide deck and rendered PDF. Check formulas, CJK readability and clipping.

## 5. Hard gates

| Gate | Pass criterion | Evidence |
| --- | --- | --- |
| C1 | Migrate both fresh and existing fixtures. Verify no bucket credentials, foreign attachment or deleted version in the workload or download response | P5-CM-01 |
| C2 | Stop publication, preserve authorized reads and historical versions, and quarantine incomplete uploads. Keep both storage locations readable. Do not drop artifact rows on downgrade. | P5-CM-02 |

## 6. Decision

Pass with all applicable A/C evidence and no open P0/P1. Only non-gating P2/P3 items with owner and deadline permit conditional acceptance. A failed gate requires correction and retest. Skipped or missing checks remain pending. No performance or CI provenance threshold. Production routing and untrusted tenant execution require separate security and operations approval tied to SHA, scope, batch, evidence and revocation conditions. Keep them disabled otherwise.

| Owner | Executor | Date | Environment / SHA | Decision | Evidence / follow-up |
| --- | --- | --- | --- | --- | --- |
| TBD | May be owner | TBD | TBD | Pending | TBD |
