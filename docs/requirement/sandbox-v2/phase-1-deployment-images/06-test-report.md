# Phase 1 · Line D test report

> Local image checks complete · 2026-12-27 · Based on 04 and 08 · Codex developer self-check

## 1. Scope and environment

Docker Linux ARM64, Ubuntu 24.04, 2 CPUs, 3 GiB, no network, non-root task user. Target 64e507ad plus working tree. Local workload ID `1554d0104e274907d513fd4e16a685d6742fe300539e6f1030adaf6f7cd5be56`. All test names below refer to [test_tools.py](../../../../sandbox/tests/test_tools.py). Pending and out-of-scope items have no pass claim.

## 2. Summary

12 offline tests passed. All eight Skill ZIPs passed inspection locally and in the retained Quickstart app with identical digests. The inventory has 32 tool entries and 586 CycloneDX components.

## 3. Unit checks

| ID | Result and scope |
|---|---|
| P1-UT-01 | Installation naming belongs to Line A |
| P1-UT-02 | Endpoint validation belongs to Line A |
| P1-UT-03 | test_inventory compares local versions and SBOM. Node cache admission remains separate |

## 4. Integration checks

| ID | Result and scope |
|---|---|
| P1-IT-01 | Retained app only. Fresh launcher pair pending |
| P1-IT-02 | External TLS fixture outside image scope |
| P1-IT-03 | Local build and probe passed. Remote cache and authorized probe pending |

## 5. Common checks

| ID | Result and scope |
|---|---|
| P1-CM-01 | Partial. No Docker socket, read-only inputs and Skill mounts, offline synthetic data. Remote boundaries unverified. |
| P1-CM-02 | Pending. No workload release or remote rollback exercised. |

## 6. Regression

Ruff format and lint passed. Python, npm, javac, C++, Git, DuckDB and chart generation passed. Quickstart app tag `qa-sbv2d-1798351070-5544f3` passed its authenticated readiness check. Anonymous readiness returned 401 as expected. PostgreSQL and mock IDs remained ddfb497cc10e and 57cd7eb3e90e. Environment and port comparison found no drift. Database and Alembic head both reported 0123a_codex_gateway. No Line D migration.

## 7. Defects and recovery

The package mirror timed out during the first build. The retry reused the apt cache, completed installation and passed build-time checks. No open local fixture failure.

## 8. Remaining risks

Line A to scan and publish a verified registry digest, qualify both deployment modes and exercise rollback before full phase acceptance. Only the ARM64 candidate was tested. No live model call, release scan or production authorization.

## 9. Evidence

Local execution only. See [reproduction commands](../../../../sandbox/README.md).

## Appendix A · Local output

```text
python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local
12 passed in 4.45s
```

## 6. Local Docker verification (2026-12-27, independent run)

Environment: Docker Desktop 4.96.3 / Engine 29.9.2 (arm64), Compose v5.6.1; project `nexusdesk-opensandbox-dev` (server `2e529fba…`, execd `773e18fd…`, egress `848590c0…`, workload `nexusdesk-tools:d-local` = `1554d0104e27`), HTTPS gateway `https://127.0.0.1:18443` with private CA.

| Check | Result | Evidence |
|---|---|---|
| P1-UT-01 / P1-UT-02 | Pass (offline) | `qa/opensandbox/test_line_a.py` (25 unittest / 25 pytest passed) |
| P1-UT-03 | Pass (offline) | `qa/opensandbox` + `manage.py pins()` digest validation |
| P1-IT-01 | Partial | Bundled `manage.py check` PASS; retained Quickstart healthy at `https://127.0.0.1:46437` (DB `0124_codex_artifacts`); fresh launcher pair / app-only update pending |
| P1-IT-02 | Pass (local) | External `manage.py prepare` good key PASS (no resource change); wrong key FAIL exit 1; gateway health 200, anonymous list 401, authenticated list 200 |
| P1-IT-03 | Partial | All four pinned digests cached and real SDK authorized probe succeeded after path fix; missing-helper admission sequence pending |
| P1-CM-01 | Pass (local) | Workload container: uid 1000, non-privileged, no docker.sock, no management key in env, pids 128, mem 1Gi, cpu 1, only `/opt/opensandbox` volume |
| P1-CM-02 | `pending_env` | Drain/rollback rehearsal belongs to Phase 9 |

Image checks: `python3 sandbox/benchmarks/offline.py nexusdesk-tools:d-local` → **12 passed in 5.43s**; all 8 Skill ZIP digests match `sandbox/dist/1554d0104e27/skills/index.json`; Codex CLI 0.177.0 confirmed.

### Issues and blocking levels

| # | Level | Issue | Impact / action |
|---|---|---|---|
| ISS-01 | **P0-BLOCKER** | `qa/opensandbox/codex_trial.py` stages `/workspace/trial.py` but `/workspace` is `root:root 755` in image `1554d0104e27` while execd runs as uid 1000; real SDK upload returned HTTP 500 `permission denied`. Staging under `/workspace/project/trial.py` succeeded (12/12 checks). `qa/opensandbox/README.md` L2 (writable `/workspace`, `/workspace/scripts`) contradicts the image contract in `sandbox/README.md` | Blocks the authorized probe / dedicated Linux trial. Fix the trial path and docs; do not relax `/workspace` ownership |
| ISS-02 | **P1-BLOCKER (local Docker only)** | Local-built `nexusdesk-tools:d-local` has `<none>` digest; bundled `manage.py prepare` requires `docker image inspect <repo>@sha256:<digest>` and `pins()` requires a `/` in the repo name. `check` passed with a syntactically valid digest pin | Blocks local bundled `prepare`; resolved on a real server by pulling the workload image from a registry by digest. Not a production blocker when registry digest pull is used |

## Local retest addendum · 2026-12-27

ISS-01 fixed. ISS-02 has a local-only cache check for unpublished builds. Bundled releases still require registry pins. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux qualification only | `desktop_trial.py --samples 1` passed 3/3 profiles; `codex_trial.py` stages under `/workspace/project`; `qa/opensandbox/README.md` L2 corrected to distinguish legacy calculation image |
| ISS-02 | **Locally mitigated** | P1-BLOCKER local → closed for local testing; production requires registry digest | `python3 deploy/opensandbox/manage.py desktop-check` exit 0: verifies loopback TLS, auth, 3 infrastructure pins and exact local image ID `sha256:1554d0104e27…` without pulling; bundled `prepare` still requires a published manifest by design |
| A1 fresh launcher pair | Open | P0-BLOCKER for full acceptance | No second fresh installation performed in this local Docker environment |

Retained app healthy at `https://127.0.0.1:46437`, DB `0124_codex_artifacts`; gateway health 200, anonymous 401, authenticated 200.

## Independent retest · 2026-12-29 (round 3)

`manage.py desktop-check` exit 0 (all 3 infra pins + exact local image ID, auth verified); retained app `sbvf-qianfan-20261229-0053` healthy, `/api/v1/health` 200, DB `0124_codex_artifacts`; `desktop_trial.py` 3/3 profiles passed. Server-side `line-f-integration/09-consolidated-process-report.md` reports cgroup v1 CPU file and `overlay2 on ext4` 2 GiB disk quota still failing on 120 → **P0-BLOCKER (server admission, pending_env locally)**. ISS-02 local mitigation unchanged; fresh launcher pair on real server still **P0-BLOCKER**. ISS-12 (P1) notes full backend suite regressions from deployment/runtime-composition edits (`test_platform_settings`, `test_core_boundaries`, etc.), not sandbox-service failures.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The earlier v1 CPU probe succeeded. Docker writable-layer quota on ext4 still blocks admission. Fresh deployment qualification remains pending.

## Independent QA verification · 2026-12-29 22:25

- Local Docker (`sbv2-iss12-20261229-2006`): `desktop-check` 0, 3/3 desktop trials, 3 infrastructure pins cached, app healthy `/api/v1/health` 200, DB `0124_codex_artifacts`, gateway 200/401/200, zero leftovers.
- 129: admin/runner/approver login 200, workspace `sandbox-test` scoped; worker probe `configuration_required` (no dispatch); private 120→129 TLS path accepted from `09-consolidated-process-report.md`.
- ISS-12 targeted regressions fixed (dev 427+123+6; our re-run: 169 passed on previously failing modules, 6 macOS-only host/cgroup cases `pending_env`); full CI **P1**.
- **120 disk quota remains paused by instruction (P0-BLOCKER for untrusted execution)**; fresh deployment qualification and remote cache admission remain **P0-BLOCKER**. Relay bridge addresses must be rechecked after restart; certificates expire 2027-03-29.

## Independent live business acceptance · 2026-12-30 (`sbv2-live-1230-07`)

Live deployment on 129/120 is verified with `opensandbox_verified` worker probe (Codex 0.177.0) and completed real business Runs (CSV → Excel V1/V2, approval/deny/cancel, source continuity). Local retained Quickstart `sbv2-business-1230-07-1798564601` healthy, DB `0124_codex_artifacts`, no app-side Codex binary. **120 ext4 writable-layer quota remains paused (P0-BLOCKER for untrusted execution)**; production deployment sign-off and full CI (local 3778 passed / 20 failed / 17 skipped) remain open.

**Independent QA verification · 2026-12-30 11:00 (round 6):** 129 `default` workspace business V1/V2 and approval flows passed on `sbv2-live-1230-08` with online worker `opensandbox_verified` (Codex 0.177.0); 129 `/api/v1/health` 200. Local Quickstart rebuilt as `sbv2-controls-1230-1798598171`, healthy at `/api/v1/health` and `/health`, DB `0124_codex_artifacts`, no Codex binary at PATH or `/opt/nexusdesk/codex/bin/codex`; `desktop-check` 0. **Blocking levels unchanged:** 120 ext4 writable-layer quota paused (**P0-BLOCKER** for untrusted execution), production admission / independent release review and full CI green (**P1**).

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** all eight enabled business areas passed via real API on `sbv2-live-1230-08`; local Quickstart `sbv2-controls-1230-1798598171` healthy, image offline 12 passed, QA offline 35 passed, zero non-terminal runs. **Blocking levels unchanged:** 120 ext4 quota paused (**P0-BLOCKER** for untrusted execution), production admission / independent release review and full CI (**P1**).

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** five focused areas re-verified through the public API and deployed console: nested restore `7d5274bf…`, 409 `conversation_busy` single-run guard, 409 `control_turn_closed` cross-run approval refusal, revoke→`IAM_DENY`, Run Inspector rendering 7 timing values from the deployed console bundle. No new deployment defect. **Blocking levels unchanged:** 120 ext4 quota (**P0-BLOCKER** for untrusted execution), production admission / independent release review and full CI (**P1**).

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** deployed 129 stack (console `index-BakqaH9C.js`, workspace `index-DZFiieQm.js`) verified for `sandbox.audit` tab, phase labels and `X-Sandbox-Phase` opt-in; health 200. No new deployment defect; two-host isolated transport check not independently repeatable (no SSH). **Blocking levels unchanged:** 120 ext4 quota (**P0-BLOCKER** for untrusted execution), production admission / independent release review and full CI (**P1**).
