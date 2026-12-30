# Sandbox v2 · Phase 5 · Deliver private files and office outputs — Tests

> Proposed · 2026-12-27 · P0 · [Design](03-technical-design.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 4.1 · [Roadmap](../README.md)

## 1. Scope and method

Generate a verified editable workbook and reuse its exact version after instance destruction. Use controlled synthetic data. Compare default, scoped enablement and rollback. Record the tested SHA, settings without secrets, image pins and observed outcomes. Use controlled clocks for expiry.

## 2. Environment

PostgreSQL-only Quickstart fixture and private S3 or MinIO fixture, two principals and a CSV with values 10 and 15. Capture independent receipts where remote effects are possible. Never use production credentials or retained user data.

## 3. Unit tests

| ID | Stimulus | Expected | Trace |
| --- | --- | --- | --- |
| P5-UT-01 | Check exact count and total boundaries and one excess byte | Accept valid totals through 100 MiB and ten items subject to type limits. Reject either excess | FR-1 |
| P5-UT-02 | Validate a symlink, a mismatched format and a size overflow | Reject all three before storing a reference | FR-2 |
| P5-UT-03 | Repeat a publish callback for the same logical output | One immutable reference and one object for the same verified content | FR-3 |

## 4. Integration tests

| ID | Scenario | Expected | Trace |
| --- | --- | --- | --- |
| P5-IT-01 | Run DB and S3 fixtures with selected and unrelated files, then revoke during transfer | Only selected verified files appear. No bucket mount or inherited access. Revocation stops transfer | FR-1 / AC-1 |
| P5-IT-02 | Produce XLSX from CSV, exercise Word, slides and PDF with CJK text, submit a malformed variant | Workbook total equals 25, other files render legibly and invalid output has no public reference | FR-2 / AC-2 |
| P5-IT-03 | Destroy original instance, add a chart in a fresh one, then request V1 as another user | V1 hash unchanged, V2 contains the chart, cross-user read denied and retry publishes once | FR-3 / AC-3 |

## 5. Common checks

| ID | Check | Expected | Trace |
| --- | --- | --- | --- |
| P5-CM-01 | Boundary and evidence | Migrate both fresh and existing fixtures. Verify no bucket credentials, foreign attachment or deleted version in the workload or download response | FR-1–3 |
| P5-CM-02 | Exercise rollback and observe dispatch | Stop publication, preserve authorized reads and historical versions, and quarantine incomplete uploads. Keep both storage locations readable. Do not drop artifact rows on downgrade. | AC-1–3 |

## 6. Regression

- [`backend/tests/test_workspace_attachments.py`](../../../../backend/tests/test_workspace_attachments.py)
- [`backend/tests/test_workspace_attachments_postgres.py`](../../../../backend/tests/test_workspace_attachments_postgres.py)
- [`backend/tests/test_skill_library_api_postgres.py`](../../../../backend/tests/test_skill_library_api_postgres.py)

Preserve the offline calculation and mock-only simulation paths. Treat listed files as starting points for regression coverage. New scenarios above have no recorded result yet.

## 7. Exit criteria

P0 includes isolation failure, data loss or repeated effects. P1 includes broken primary behavior or controls. Resolve both and rerun affected tests before acceptance. Record owners and dates for P2 quality and P3 presentation issues. Require applicable unit, integration, common and regression evidence. Missing evidence stays pending. Timing and capacity measurements guide tuning only.
