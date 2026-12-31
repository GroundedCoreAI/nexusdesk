# Phase 5 · Line D acceptance record

> Local image scope passed · Full phase pending · 2026-12-27 · Based on 05 and [06](06-test-report.md)

## 1. Scope and responsibility

Developer verification of image content and Skill compatibility only. No remote service qualification or independent user acceptance.

## 2. Environment

Linux ARM64 workload 1554d0104e27, isolated Docker fixtures and retained Quickstart on HTTPS port 46437.

## 3. Functional checks

| ID | Decision and evidence from 06 §4 |
|---|---|
| A1 / AC-1 | Pending full integration. Remote attachment authorization pending |
| A2 / AC-2 | Pending full integration. test_workbook, test_document, test_slides and test_invalid_outputs passed locally. Private delivery pending |
| A3 / AC-3 | Pending full integration. Remote version reuse pending |

Visual review of the fixture renders confirmed the Chinese report, workbook values 10, 15 and 25, both Chinese slide titles and the browser result 25. The browser test pairs its PNG with the synthetic page URL and digest.

## 4. Hard gates

| Gate | Decision |
|---|---|
| C1 | pending_env · P5-CM-01 covers only local isolation |
| C2 | pending_env · P5-CM-02 requires a qualified environment |

## 5. Outstanding work

L1 · File integration owner to verify private DB and S3 delivery, access revocation, migrations and immutable reuse before phase sign-off.

## 6. Decision and record

| Owner and executor | Date | Revision | Conclusion |
|---|---|---|---|
| Codex developer self-check | 2026-12-27 | 64e507ad plus working tree | Line D offline checks passed. Phase 5 remains pending per L1. |

Keep remote grants disabled. Production routing and untrusted execution require separate approval.

## Line E · Local verification · 2026-12-27

Codex developer self-check on 64e507ad plus working tree. Quickstart image qa-sbv2e-1798365383-09312d. No drift in the existing app environment. Compose retained PostgreSQL and mock-business container IDs and volumes. The app became healthy with a single 0124_codex_artifacts head after 0123a_codex_gateway. See [06](06-test-report.md) for test references.

| Check | Decision |
|---|---|
| A1 | Local transfer fixture passed. Remote revocation and read-only ownership pending |
| A2 | Local workbook and private file flow passed. HTTPS 46437 returned 202 then ready for synthetic CSV. List, no-store preview, exact download, deletion and subsequent 404 passed. Full CLI Office workflow pending |
| A3 | Immutable retry, edit, chat display and owner checks passed locally. Fresh remote execution pending |
| C1 | Fresh and retained migrations passed. Remote credential inspection pending |
| C2 | Downgrade guard and hidden reservations passed. Live object storage and drain pending |

Decision: local file implementation verified, full phase pending. L1 remains with the file integration owner before remote enablement. Qualify private MinIO or S3 and execute all remote scenarios with the Phase 4 adapter. Keep publication disabled. Core maintainer review is required for migration and authorization changes before release.

## 6. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | Partial / `pending_env` | No S3/bucket mount in workload container; live selected-attachment transfer and revocation pending real server |
| A2 | Pass (image offline) | 12/12 offline tests including workbook 25, CJK Word/slides/PDF, invalid-output rejection |
| A3 | `pending_env` | Cross-instance version reuse and cross-owner denial require real app flow |
| C1 | Pass (local) / `pending_env` | `0124_codex_artifacts` fresh migration; no bucket credentials in workload env; live download response pending |
| C2 | `pending_env` | Publication stop/drain and quarantine rehearsal belongs to Phase 9 |

**Issues in this phase:** ISS-04 **P2** (`moto` missing in local venv, 1 skipped; developer's uv+Moto run covered it); ISS-01 **P0-BLOCKER (associated, Phase 0)**. **Decision: local image/backend checks pass, full phase not passed.**

## Local retest addendum · 2026-12-27

ISS-01 fixed and ISS-04 S3 test passed with Moto. Synthetic workbook revision passed across instances. Authorized read-only input transfer remains open. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-04 closed**: 268 passed, 0 skipped with Moto installed; S3 artifact path no longer skipped.
- **ISS-01 closed locally**; synthetic cross-instance workbook revision verified (25 → parent-digest check → +26).
- **Remaining P0-BLOCKER (business path)**: trusted staging of authorized read-only attachments into root-owned `/workspace/input`; live MinIO/S3 and cross-user download checks still pending.
- **Decision: local S3/workbook blockers cleared; full Phase 5 acceptance pending real storage and input staging.**

**2026-12-29 round 3:** local Moto S3, 12 offline image tests and synthetic cross-instance workbook revision re-passed. Server-side read-only upload fixture passed only with the diagnostic image; business attachment authorization, MinIO/S3 path and trusted input staging remain **P0-BLOCKER**.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — MinIO access control, read-only staging and cross-instance XLSX revision passed separately. A complete Office Run remains pending.

**Independent QA verification · 2026-12-29 22:25:** 129 upload/download/delete and owner isolation verified end-to-end; local Moto S3 and synthetic workbook revision re-passed. **A complete authorized Office Business Run and trusted `/workspace/input` staging remain P0-BLOCKER**; full Phase 5 acceptance not granted.

**Independent live business acceptance · 2026-12-30:** real CSV → Excel V1 (SUM=25, 0 charts) → V2 (1 chart, immutable V1) passed with SHA and cross-account isolation checks. **Decision: core Office deliverable QA flow passed;** browser UI confirmation, arbitrary trusted input staging and untrusted-tenant isolation remain separate gates.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace V1 `e925bc38…` / V2 `265b4216…` passed with SHA, formula, total 25, chart 0→1 and immutable V1; CSV auto-ready fix confirmed and engineering Chromium verified download/file-card checks. **Decision: core Office QA flow passed;** arbitrary trusted `/workspace/input` staging, MinIO/S3 cross-tenant download and browser walkthrough by testers remain separate gates.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** upload/read/generate/download/versioning and file isolation passed (`6b4d7ecb…` → `b2f7d880…`, SUM 25, charts 0→1, SHA verified). **Decision: Office QA flow passed; arbitrary trusted input staging, MinIO/S3 cross-tenant download and tester browser walkthrough remain separate gates.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** two-directory project file restore passed; no Office regression. **Decision unchanged: Office QA flow passed; remaining file/tenant gates open.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** artifact-count receipt passed; no Office regression. **Decision unchanged: Office QA flow passed; remaining file/tenant gates open.**
