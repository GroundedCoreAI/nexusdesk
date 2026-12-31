# Phase 7 · Line D acceptance record

> Local image scope passed · Full phase pending · 2026-12-27 · Based on 05 and [06](06-test-report.md)

## 1. Scope and responsibility

Developer verification of image content and Skill compatibility only. No remote service qualification or independent user acceptance.

## 2. Environment

Linux ARM64 workload 1554d0104e27, isolated Docker fixtures and retained Quickstart on HTTPS port 46437.

## 3. Functional checks

| ID | Decision and evidence from 06 §4 |
|---|---|
| A1 / AC-1 | Pending full integration. Offline page, URL, screenshot hash and denied navigation passed. Live egress pending |
| A2 / AC-2 | Pending full integration. test_ocr_extract, test_media_convert and test_cancel_media passed locally. Remote cancellation pending |
| A3 / AC-3 | Pending full integration. Private registry fixture pending |

Visual review of the fixture renders confirmed the Chinese report, workbook values 10, 15 and 25, both Chinese slide titles and the browser result 25. The browser test pairs its PNG with the synthetic page URL and digest.

## 4. Hard gates

| Gate | Decision |
|---|---|
| C1 | pending_env · P7-CM-01 covers only local isolation |
| C2 | pending_env · P7-CM-02 requires a qualified environment |

## 5. Outstanding work

L1 · Line C and runtime integrator to verify destination enforcement, cancellation and private dependency policies before phase sign-off.

## 6. Decision and record

| Owner and executor | Date | Revision | Conclusion |
|---|---|---|---|
| Codex developer self-check | 2026-12-27 | 64e507ad plus working tree | Line D offline checks passed. Phase 7 remains pending per L1. |

Keep remote grants disabled. Production routing and untrusted execution require separate approval.

## 6. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | Pass (offline) / `pending_env` (live) | Offline browser research, screenshot digest and denied redirect passed; live authorized egress pending |
| A2 | Pass (offline) / `pending_env` (remote) | OCR, media conversion and cancellation passed (12/12 offline); remote cancellation pending |
| A3 | `pending_env` | Private registry / pinned install fixture pending |
| C1 | Pass (local) / `pending_env` (DNS receipts) | Default-deny egress confirmed by SDK probe; no management key or docker.sock in workload |
| C2 | `pending_env` | Disable/drain/rollback belongs to Phase 9 |

**Associated blocking issues:** ISS-01 **P0-BLOCKER** (Phase 0 trial path) and ISS-03 **P0-BLOCKER** (Phase 3 live proxy/sidecar). **Decision: local image scope passed, full P1 phase pending; remote grants stay disabled.**

## Local retest addendum · 2026-12-27

ISS-01 fixed in the shared Codex fixture. No additional specialist tool permissions were enabled. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-01 closed locally**; image offline specialist suite 12/12 passed.
- **No local blocker remains for P1 image checks**; live egress, private registry fixture and remote cancellation remain `pending_env` and grants stay disabled.
- **Decision: unchanged — local image scope passed, full Phase 7 P1 pending real-server qualification.**

**2026-12-29 round 3:** image offline 12/12 re-passed; no local blocker; specialist grants remain disabled.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — The 120 to 129 gateway path now works. Specialist tools remain disabled and unqualified.

**Independent QA verification · 2026-12-29 22:25:** local image checks 12/12 re-passed; 129 tool calls = 0 and dispatch closed. **Decision unchanged: P1 specialist grants stay disabled pending real-server qualification.**

**Independent live business acceptance · 2026-12-30:** scoped business tools passed; specialist capabilities remain disabled and unqualified. **No change to P1 decision.**

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` runs used only scoped office/source tools; local image offline 12 passed. **Decision unchanged: P1 specialist grants stay disabled pending real-server qualification.**

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** all eight enabled areas passed with scoped office/source tools only; specialist grants remain disabled. **Decision unchanged: P1 specialist qualification pending.**

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** focused flows used scoped tools only; specialist grants remain disabled. **Decision unchanged: P1 specialist qualification pending.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** focused flows used scoped tools only; specialist grants remain disabled. **Decision unchanged: P1 specialist qualification pending.**
