# Phase 5 · Line D test report

> Local image checks complete · 2026-12-27 · Based on 04 and 08 · Codex developer self-check

## 1. Scope and environment

Docker Linux ARM64, Ubuntu 24.04, 2 CPUs, 3 GiB, no network, non-root task user. Target 64e507ad plus working tree. Local workload ID `1554d0104e274907d513fd4e16a685d6742fe300539e6f1030adaf6f7cd5be56`. All test names below refer to [test_tools.py](../../../../sandbox/tests/test_tools.py). Pending and out-of-scope items have no pass claim.

## 2. Summary

12 offline tests passed. All eight Skill ZIPs passed inspection locally and in the retained Quickstart app with identical digests. The inventory has 32 tool entries and 586 CycloneDX components.

## 3. Unit checks

| ID | Result and scope |
|---|---|
| P5-UT-01 | Attachment limits outside image scope |
| P5-UT-02 | PASS test_invalid_outputs rejects link, wrong type, forged XML, traversal and size excess |
| P5-UT-03 | Publication idempotency outside image scope |

## 4. Integration checks

| ID | Result and scope |
|---|---|
| P5-IT-01 | Remote attachment authorization pending |
| P5-IT-02 | test_workbook, test_document, test_slides and test_invalid_outputs passed locally. Private delivery pending |
| P5-IT-03 | Remote version reuse pending |

## 5. Common checks

| ID | Result and scope |
|---|---|
| P5-CM-01 | Partial. No Docker socket, read-only inputs and Skill mounts, offline synthetic data. Remote boundaries unverified. |
| P5-CM-02 | Pending. No workload release or remote rollback exercised. |

## 6. Regression

Ruff format and lint passed. Python, npm, javac, C++, Git, DuckDB and chart generation passed. Quickstart app tag `qa-sbv2d-1798351070-5544f3` passed its authenticated readiness check. Anonymous readiness returned 401 as expected. PostgreSQL and mock IDs remained ddfb497cc10e and 57cd7eb3e90e. Environment and port comparison found no drift. Database and Alembic head both reported 0123a_codex_gateway. No Line D migration.

## 7. Defects and recovery

The package mirror timed out during the first build. The retry reused the apt cache, completed installation and passed build-time checks. No open local fixture failure.

## 8. Remaining risks

File integration owner to verify private DB and S3 delivery, access revocation, migrations and immutable reuse before full phase acceptance. Only the ARM64 candidate was tested. No live model call, release scan or production authorization.

## 9. Evidence

Local execution only. See [reproduction commands](../../../../sandbox/README.md).

## Appendix A · Local output

```text
python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local
12 passed in 4.45s
```

## Line E · 2026-12-27 · Developer test addendum

Target 64e507ad plus working tree. Tests below refer to [test_sandbox_artifacts.py](../../../../backend/tests/test_sandbox_artifacts.py) against disposable Docker PostgreSQL 17, the Line C authorization fixture and synthetic OpenSandbox I/O. S3 ran through boto3 with Moto. Both Docker Hub and Quay denied MinIO pulls.

| ID | Evidence | Result |
|---|---|---|
| P5-UT-01 | test_budget | Pass at ten items and 100 MiB, excess item, byte and type limit rejected |
| P5-UT-02 | test_probe, test_workbook, test_budget | Pass for symlink, mislabeled XLSX and excess size |
| P5-UT-03 | test_edit_and_retry, test_s3 | Pass for double callback, single object and unchanged V1 |
| P5-IT-01 | test_stage_and_revoke, test_object_scope, test_s3 | Partial. Selected bytes, revocation, object scope and corruption checked. Real remote transport and MinIO pending |
| P5-IT-02 | test_workbook, Line D §4 | Partial. Parsed local XLSX with total 25 and rejected malformed input. No live CLI render |
| P5-IT-03 | test_publication, test_edit_and_retry | Partial. DB versions, chat history and owner isolation passed. Fresh remote chart edit pending |
| P5-CM-01 | test_migration, test_publication | Fresh migration, rollback and scope checks passed. Remote credential inspection pending |
| P5-CM-02 | test_migration, test_s3, test_publication | Populated downgrade blocked, hidden reservations and reauthorization verified. Remote drain pending |

Combined backend run with Moto installed via uv included workspace attachments, sandbox runs, gateway, document context and Skill API. 108 passed. Workspace build and 20 Playwright tests in assistant.spec.ts and library.spec.ts passed. Ruff lint, format on 14 touched files and architecture passed. Repository-wide format check identified 37 other files. The SDK stream requires awaiting the generator factory and a byte range header. The bridge and fixture use this interface.

The Phase 4 command adapter must issue the live grant, call SandboxFiles.stage or restore_project before execution, stop all writers before collection and return the publication callback from collect to CodexWorker.execute. The worker returns private references for ExecutionResult.artifacts. Never interpret model text as an authorized output manifest. Recheck actual read-only ownership and writer quiescence before enabling remote use. Image outputs without OCR are rejected.

## 6. Local Docker verification (2026-12-27, independent run)

Image suite: `python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local` → **12 passed in 5.43s**, including `test_workbook` (CSV 10+15=25), `test_document`, `test_slides`, `test_invalid_outputs` (symlink, forged XML, traversal, size overflow rejected), `test_analysis_chart`, `test_ocr_extract`, `test_media_convert`, `test_cancel_media`, `test_browser_research`. All 8 Skill ZIP digests match `sandbox/dist/1554d0104e27/skills/index.json`. Image workspace contract: `/workspace/input` root:root 755 (read-only for uid 1000), `/workspace/project`, `/workspace/tmp`, `/workspace/output` owned by `ubuntu:ubuntu`.

Backend suites on fresh PostgreSQL 17 DB `nexusdesk_sandbox_v2_check`: **266 passed, 1 skipped** (`test_sandbox_artifacts.py::test_s3` skipped because `moto` is not installed in this local `backend/.venv`; the developer's earlier uv-based run with Moto installed covered it).

Real SDK file path check over local Docker: `files.write_file("/workspace/project/trial.py", mode=444)` → 7 ms; `files.read_bytes` round-trip → true. Root `/workspace` is not writable for uid 1000 (see ISS-01 in Phase 0).

| Check | Result |
|---|---|
| P5-UT-01 / P5-UT-02 / P5-UT-03 | Pass (offline/backend suites) |
| P5-IT-01 | Partial | No bucket mount in workload container; DB/S3 revocation during transfer `pending_env` |
| P5-IT-02 | Pass (image offline) | Workbook total 25, CJK document/slides/PDF and invalid-output rejection passed; full CLI Office delivery pending |
| P5-IT-03 | `pending_env` | Cross-instance V1/V2 reuse and cross-user deny need live app flow |
| P5-CM-01 / P5-CM-02 | Pass (local) / `pending_env` | Fresh migration `0124_codex_artifacts`, no bucket credentials in workload env; live drain pending |

### Issues and blocking levels

| # | Level | Issue | Impact / action |
|---|---|---|---|
| ISS-04 | P2 | `moto` absent in local `backend/.venv` caused `test_s3` skip; S3 artifact path not exercised in this local run | Developer's uv+Moto run passed; install `moto` in local venv or verify S3/MinIO on real server |
| ISS-01 | P0-BLOCKER (associated) | `/workspace` root ownership causes `codex_trial.py` upload failure; staging under `/workspace/project` works | Fixed by trial path correction; see Phase 0 |

## Local retest addendum · 2026-12-27

ISS-01 fixed and ISS-04 S3 test passed with Moto. Synthetic workbook revision passed across instances. Authorized read-only input transfer remains open. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-04 | **Closed** | P2 → none | `moto[s3] 5.2.7` locked in dev group; backend regression run **268 passed, 0 skipped** including `test_sandbox_artifacts.py::test_s3` |
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux only | Shared fixture staged in `/workspace/project` passed 63/63 runs |
| Cross-instance workbook revision | **Pass (synthetic)** | — | `interaction_trial.py`: `create` workbook 25 (`sha256:9f80c188…`), `revise` verified parent digest and added 26 in a fresh instance (`sha256:9d02304a…`), both cleanup 404 |
| Authorized read-only input staging | **Open** | P0-BLOCKER for business path | `/workspace/input` remains root-owned 0755; no trusted staging mechanism for authorized attachments yet, and workload must not make it writable |

Image offline suite: 12 passed in 5.63 s; 8 Skill ZIP digests match index.

## Independent retest · 2026-12-29 (round 3)

Image offline suite re-passed (12 passed in 6.64 s); `interaction_trial` re-verified workbook 25 → parent digest check → +26 in a fresh instance; targeted artifact/attachment suites within 278 passed, 0 skipped (Moto S3 active). Server follow-up (`09-consolidated-process-report.md`) verified a synthetic read-only upload fixture (UID 0, mode 0444, 422/204/422 on wrong/valid/duplicate correlation), but that used the diagnostic image and did not qualify business attachment authorization or S3 path. Trusted input staging into `/workspace/input` and live MinIO/S3 remain **P0-BLOCKER (business path)**.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — MinIO access control, read-only staging and cross-instance XLSX revision passed separately. A complete Office Run remains pending.

## Independent QA verification · 2026-12-29 22:25

- 129 file management (`sandbox-test`, `X-Workspace-ID`): fixture `dcd90e56…` runner download 39 B (`sha256 6113755c…`), approver 403, admin 404; runner new upload `28b5265b…` 202 → ready → exact 28 B download → delete 204 → 404; approver upload 403; anonymous 401. `sandbox-limited` and `Sandbox QA Approval` roles unchanged; console admin-only.
- Local artifact/attachment suites within 278 passed (Moto S3), image offline 12 passed, `interaction_trial` create/revise workbook 25 → +26 passed.
- Trusted input staging, MinIO/S3 business path and one complete CSV → Excel V1 → V2 Business Run remain **P0-BLOCKER (ISS-03/ISS-05 business path)**; no business dispatch enabled.

## Independent live business acceptance · 2026-12-30

`qa/opensandbox/business_trial.py` against `sbv2-live-1230-07` passed end-to-end: CSV upload (`sales-qa.csv`), V1 `report.xlsx` (`2f00ff74…`, `=SUM(B2:B3)`, cached 25, charts 0), V2 (`d6654ee0…`, parent V1, charts 1), both SHA-verified, V1 unchanged; `sandbox_approver` download 403 and `sandbox_admin` 404. Source snapshot continuity verified separately (`main.py`/`helper.py`, SHA `23052375…`). Local artifact/attachment suites within 281 passed. **Trusted `/workspace/input` staging for arbitrary business attachments and MinIO/S3 cross-tenant download remain separate gates; untrusted execution stays closed.**

**Independent QA verification · 2026-12-30 11:00 (round 6):** `business_trial.run` against `default` workspace on `sbv2-live-1230-08` passed: CSV auto-ready without opening the file chip, V1 `e925bc38…` (`=SUM(B2:B3)`, cached 25, 0 charts) and V2 `265b4216…` (1 chart, parent V1, V1 immutable), both SHA-verified; MCP table read succeeded on first attempt in this trial. **Remaining gates unchanged:** arbitrary trusted `/workspace/input` staging, MinIO/S3 cross-tenant download and untrusted-tenant isolation; browser-side download/file-card verification accepted from `09-consolidated-process-report.md`.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** upload/read/generate/download/versioning passed again: CSV `94c10e8b…`, V1 `6b4d7ecb…` (`=SUM(B2:B3)`=25, 0 charts), V2 `b2f7d880…` (1 chart, parent V1, V1 immutable), both SHA-verified; cross-workspace isolation (`sandbox_admin` 200/200, `sandbox_runner` 403/200, `sandbox_approver` 403/403 for `default`/`sandbox-test`). **Remaining gates unchanged:** arbitrary trusted `/workspace/input` staging, MinIO/S3 cross-tenant download, untrusted-tenant isolation.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** project-source files staged/restored across two directories (`src/main.py`, `tests/main.py`) in fresh instance; Office output path unchanged from round 7. **Remaining gates unchanged:** arbitrary trusted `/workspace/input` staging, MinIO/S3 cross-tenant download, untrusted-tenant isolation.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** ops summary `artifact_count` verified (0 on all nine round-9 runs, 12 across all 39 visible runs) and rendered as 产物数量 in console; no Office/file regression in focused flows. **Remaining gates unchanged:** arbitrary trusted `/workspace/input` staging, MinIO/S3 cross-tenant download, untrusted-tenant isolation.
