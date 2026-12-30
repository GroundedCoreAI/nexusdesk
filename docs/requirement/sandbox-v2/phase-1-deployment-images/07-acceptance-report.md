# Phase 1 · Line D acceptance record

> Local image scope passed · Full phase pending · 2026-12-27 · Based on 05 and [06](06-test-report.md)

## 1. Scope and responsibility

Developer verification of image content and Skill compatibility only. No remote service qualification or independent user acceptance.

## 2. Environment

Linux ARM64 workload 1554d0104e27, isolated Docker fixtures and retained Quickstart on HTTPS port 46437.

## 3. Functional checks

| ID | Decision and evidence from 06 §4 |
|---|---|
| A1 / AC-1 | Pending full integration. Retained app only. Fresh launcher pair pending |
| A2 / AC-2 | Pending full integration. External TLS fixture outside image scope |
| A3 / AC-3 | Pending full integration. Local build and probe passed. Remote cache and authorized probe pending |

Visual review of the fixture renders confirmed the Chinese report, workbook values 10, 15 and 25, both Chinese slide titles and the browser result 25. The browser test pairs its PNG with the synthetic page URL and digest.

## 4. Hard gates

| Gate | Decision |
|---|---|
| C1 | pending_env · P1-CM-01 covers only local isolation |
| C2 | pending_env · P1-CM-02 requires a qualified environment |

## 5. Outstanding work

L1 · Line A to scan and publish a verified registry digest, qualify both deployment modes and exercise rollback before phase sign-off.

## 6. Decision and record

| Owner and executor | Date | Revision | Conclusion |
|---|---|---|---|
| Codex developer self-check | 2026-12-27 | 64e507ad plus working tree | Line D offline checks passed. Phase 1 remains pending per L1. |

Keep remote grants disabled. Production routing and untrusted execution require separate approval.

## 6. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | Partial | Bundled check PASS; retained app healthy, DB at `0124_codex_artifacts`; fresh launcher pair and app-only update still `pending_env` |
| A2 | **Pass (local)** | External `manage.py prepare` good key PASS with zero resource changes; wrong key rejected (exit 1); gateway auth checks 200/401/200 |
| A3 | Blocked by ISS-01 | Real SDK lifecycle probe passed 12/12 only after staging to `/workspace/project/trial.py`; exact `codex_trial.py` path fails with HTTP 500 permission denied |

| Gate | Decision | Evidence |
|---|---|---|
| C1 | **Pass (local)** | No management socket/key in workload or app containers; pinned server/execd/egress/workload digests cached; resource limits applied |
| C2 | `pending_env` | Server version drain/rollback belongs to Phase 9 |

**Blocking issues in this phase:** ISS-01 **P0-BLOCKER** (authorized probe path/permission), ISS-02 **P1-BLOCKER (local Docker only)** (bundled `prepare` digest cache). **Decision: not passed** until ISS-01 is fixed; ISS-02 is resolved by registry digest pull on the real server.

## Local retest addendum · 2026-12-27

ISS-01 fixed. ISS-02 has a local-only cache check for unpublished builds. Bundled releases still require registry pins. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-01 closed locally** (P0-BLOCKER removed for local Docker): 3/3 `desktop_trial` profiles and 60/60 benchmark samples passed with destroy 404.
- **ISS-02 locally mitigated**: `manage.py desktop-check` exit 0; no local P1 blocker remains for testing unpublished builds. Bundled release still requires a registry digest pin (intentional boundary, not a defect).
- **Remaining P0-BLOCKER**: fresh launcher pair / app-only upgrade / remote cache admission on real server.
- **Decision: local blockers cleared; full Phase 1 acceptance pending real deployment.**

**2026-12-29 round 3:** local `desktop-check` 3/3 + auth passed again. Real-server 120 cgroup v1 CPU verification and ext4 disk quota remain **P0-BLOCKER** per `09-consolidated-process-report.md`; XFS project quota or an approved equivalent is required before admission. ISS-12 P1 full-suite regressions should be fixed before release CI.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The earlier v1 CPU probe succeeded. Docker writable-layer quota on ext4 still blocks admission. Fresh deployment qualification remains pending.

**Independent QA verification · 2026-12-29 22:25:** local `desktop-check` and 129 account/workspace checks passed; ISS-12 targeted fix confirmed. **120 disk quota (paused), fresh deployment qualification and full CI remain blocking** (P0 / P1 respectively); production admission stays closed.

**Independent live business acceptance · 2026-12-30:** `sbv2-live-1230-07` supports real QA business Runs with `opensandbox_verified` worker; QA deployment scope passed. **Production admission / untrusted execution still blocked** by paused 120 disk quota, full CI and independent release review.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `sbv2-ui-1230-1033` + `sbv2-live-1230-08` passed `default` workspace QA flows; local Quickstart `sbv2-controls-1230-1798598171` healthy with no app-side Codex binary. **Decision: QA deployment scope passed; 120 ext4 quota paused (P0-BLOCKER), fresh production admission / independent release review (P0) and full CI (P1) remain blocking.**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** all 8 enabled business areas passed on `sbv2-live-1230-08`; local Quickstart healthy. **Decision: QA deployment scope passed; 120 ext4 quota paused (P0-BLOCKER), production admission / independent release review and full CI remain blocking.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** all five focused areas passed against the deployed 129 stack. **Decision: QA deployment scope passed; 120 ext4 quota paused (P0-BLOCKER), production admission / independent release review and full CI remain blocking.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** all four focused areas passed against the deployed 129 console and workbench bundles. **Decision: QA deployment scope passed; 120 ext4 quota paused (P0-BLOCKER), production admission / independent release review and full CI remain blocking.**
