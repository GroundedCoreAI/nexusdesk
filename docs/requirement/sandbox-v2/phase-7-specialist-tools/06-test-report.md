# Phase 7 · Line D test report

> Local image checks complete · 2026-12-27 · Based on 04 and 08 · Codex developer self-check

## 1. Scope and environment

Docker Linux ARM64, Ubuntu 24.04, 2 CPUs, 3 GiB, no network, non-root task user. Target 64e507ad plus working tree. Local workload ID `1554d0104e274907d513fd4e16a685d6742fe300539e6f1030adaf6f7cd5be56`. All test names below refer to [test_tools.py](../../../../sandbox/tests/test_tools.py). Pending and out-of-scope items have no pass claim.

## 2. Summary

12 offline tests passed. All eight Skill ZIPs passed inspection locally and in the retained Quickstart app with identical digests. The inventory has 32 tool entries and 586 CycloneDX components.

## 3. Unit checks

| ID | Result and scope |
|---|---|
| P7-UT-01 | test_browser_research blocked a client-side redirect in Playwright. Remote policy pending |
| P7-UT-02 | PASS test_inventory removed the OCR command. Only ocr-extract became unavailable |
| P7-UT-03 | Install lock enforcement pending |

## 4. Integration checks

| ID | Result and scope |
|---|---|
| P7-IT-01 | Offline page, URL, screenshot hash and denied navigation passed. Live egress pending |
| P7-IT-02 | test_ocr_extract, test_media_convert and test_cancel_media passed locally. Remote cancellation pending |
| P7-IT-03 | Private registry fixture pending |

## 5. Common checks

| ID | Result and scope |
|---|---|
| P7-CM-01 | Partial. No Docker socket, read-only inputs and Skill mounts, offline synthetic data. Remote boundaries unverified. |
| P7-CM-02 | Pending. No workload release or remote rollback exercised. |

## 6. Regression

Ruff format and lint passed. Python, npm, javac, C++, Git, DuckDB and chart generation passed. Quickstart app tag `qa-sbv2d-1798351070-5544f3` passed its authenticated readiness check. Anonymous readiness returned 401 as expected. PostgreSQL and mock IDs remained ddfb497cc10e and 57cd7eb3e90e. Environment and port comparison found no drift. Database and Alembic head both reported 0123a_codex_gateway. No Line D migration.

## 7. Defects and recovery

The package mirror timed out during the first build. The retry reused the apt cache, completed installation and passed build-time checks. No open local fixture failure.

## 8. Remaining risks

Line C and runtime integrator to verify destination enforcement, cancellation and private dependency policies before full phase acceptance. Only the ARM64 candidate was tested. No live model call, release scan or production authorization.

## 9. Evidence

Local execution only. See [reproduction commands](../../../../sandbox/README.md).

## Appendix A · Local output

```text
python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local
12 passed in 4.45s
```

## 6. Local Docker verification (2026-12-27, independent run)

Image suite: `python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local` → **12 passed in 5.43s** (workload `1554d0104e27`): `test_browser_research` (offline page/URL/screenshot hash/denied redirect), `test_ocr_extract` (chi_sim+eng), `test_media_convert` and `test_cancel_media` (no partial file after cancel), `test_inventory` (OCR command removal degrades only `ocr-extract`). All 8 Skill ZIP digests match `sandbox/dist/1554d0104e27/skills/index.json`.

Backend regressions (`test_execution_sandbox.py`, `test_skill_library_contracts.py`, all phase regressions): **266 passed, 1 skipped**. Real SDK container check: `NetworkPolicy(defaultAction="deny", egress=[])` blocked a workload request to the gateway (`DENIED URLError`); `PIP_NO_INDEX=1`, `npm_config_offline=true`, no docker.sock and no management key in env.

| Check | Result |
|---|---|
| P7-UT-01 / P7-UT-02 | Pass (offline) | `test_browser_research` blocked client-side redirect; `test_inventory` degraded capability mapping |
| P7-UT-03 | `pending_env` | Private registry / lock hash enforcement not exercised |
| P7-IT-01 | Pass (offline) / `pending_env` (live) | Offline page, URL, screenshot hash and denied navigation passed; live egress pending |
| P7-IT-02 | Pass (offline) / `pending_env` (remote) | OCR, media convert and cancellation passed locally; remote cancellation pending |
| P7-IT-03 | `pending_env` | Dynamic install flag off / pinned private fixture pending |
| P7-CM-01 | Pass (local) / `pending_env` (DNS receipts) | Default-deny egress confirmed; denied destinations received zero application requests locally |
| P7-CM-02 | `pending_env` | Grant disable/drain and predecessor rollback belongs to Phase 9 |

### Issues and blocking levels

No new P0/P1 defect found in image-local checks. Associated blockers: ISS-01 **P0-BLOCKER (Phase 0)** blocks the authorized trial path; ISS-03 **P0-BLOCKER (Phase 3/9)** blocks live egress/proxy enablement. Live research egress, private package mirror and remote cancellation remain `pending_env` and are P1 scope — keep grants disabled until qualified.

## Local retest addendum · 2026-12-27

ISS-01 fixed in the shared Codex fixture. No additional specialist tool permissions were enabled. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux only | Shared `codex_trial.py` fixture staged in `/workspace/project`; 63/63 runs passed |
| Image offline specialist checks | **Pass** | none | 12 passed in 5.63 s (`test_browser_research`, `test_ocr_extract`, `test_media_convert`, `test_cancel_media`, `test_inventory`) |
| Live egress / private registry / dynamic install | **Open** | P1 pending_env | No specialist permissions granted; default-deny egress confirmed locally |

No new local defect; specialist grants remain disabled pending real-server qualification.

## Independent retest · 2026-12-29 (round 3)

Image offline suite re-passed 12/12 in 6.64 s; QA offline 30 passed; no specialist permissions enabled. Server-side live egress/private registry/dynamic-install fixtures remain `pending_env` (**P1**), and the 120 reverse path to 129 listeners remains blocked.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The 120 to 129 gateway path now works. Specialist tools remain disabled and unqualified.

## Independent QA verification · 2026-12-29 22:25

Image offline suite re-passed 12/12 (6.27 s); QA offline 30 passed; 129 observability shows 0 tool calls in 24 h and worker probe `configuration_required`. No specialist grants enabled; live research egress, OCR/media remote cancellation and private registry fixture remain **P1 pending_env**.

## Independent live business acceptance · 2026-12-30

Live business Runs on `sbv2-live-1230-07` used only scoped office/source tools (`export_workbook`, `inspect_project_directory`, `save_source`, `read_source`, `list_attachments`, `read_attachment_table`). Specialist tools (browser/research, OCR, media, dynamic install) remain disabled and unqualified; no P1 acceptance claim is made.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace Runs on `sbv2-live-1230-08` used only the same scoped office/source tools; local image offline suite 12 passed and QA offline 35 passed. **Decision unchanged: specialist grants stay disabled; P1 real-server qualification still pending.**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** all eight enabled areas passed using scoped office/source tools only; specialist capabilities remain disabled. **Decision unchanged: P1 real-server qualification still pending.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** all five focused areas exercised only scoped office/source tools; specialist capabilities remain disabled. **Decision unchanged: P1 real-server qualification still pending.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** focused flows used only scoped office/source tools and the `pwd` inspection approval; specialist capabilities remain disabled. **Decision unchanged: P1 real-server qualification still pending.**
