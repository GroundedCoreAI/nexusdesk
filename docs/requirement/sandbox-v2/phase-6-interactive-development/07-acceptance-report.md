# Phase 6 · Project file acceptance

> Partial · 2026-12-27 · Based on 05 and [06](06-test-report.md)

## Scope and environment

Codex developer self-check, 64e507ad plus working tree, Docker PostgreSQL 17, synthetic file transport and retained Quickstart image qa-sbv2e-1798365383-09312d.

| Check | Decision and evidence |
|---|---|
| A1 | Outside Line E. Interactive protocol pending |
| A2 | Source edit and immutable version tests passed locally. Remote builds pending |
| A3 | Owner and digest tests passed locally. Fresh remote restore pending |
| C1 | Manifest paths and owner filtering passed. Session state pending |
| C2 | Data preservation verified in Phase 5. Interactive drain pending |

## Decision and follow-up

Source file subset verified locally. Full Phase 6 pending. L1 belongs to the interactive integration owner before protocol enablement. Verify fresh-instance restore, secret exclusion, concurrent controls and rollback in a qualified environment. No production or untrusted execution approval.

## 3. Local Docker acceptance addendum (2026-12-27)

| # | Decision | Evidence |
|---|---|---|
| A1 | `pending_env` | Local stdio initialization only; no remote approval/interrupt/disconnect duplex route |
| A2 | Pass (image offline) / `pending_env` (remote) | `test_project_check` passed; remote project edit/test/export pending |
| A3 | `pending_env` | Cross-instance restore and unauthorized-session denial pending real server |
| C1 | Partial / `pending_env` | Path/checksum/owner backend tests passed; no session state stored or tested |
| C2 | `pending_env` | Interactive drain and rollback pending |

**Blocking issue in this phase:** ISS-03 **P0-BLOCKER** (remote duplex and cross-instance restore unavailable/unqualified). **Decision: not passed; interactive production enablement remains closed.**

## Local retest addendum · 2026-12-27

ISS-01 fixed. ISS-03 synthetic approval, rejection, interruption, control disconnect and project transfer passed. Production relay and session restore remain pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest decision · 2026-12-27 19:20

- **ISS-03 synthetic portion passed locally** (`interaction_trial.py` 6/6 scenarios, only `accept` produced the approved single-write marker); `create`/`revise` verified cross-instance project restore.
- **ISS-01 closed locally**.
- **Remaining P0-BLOCKER**: production relay, concurrent turns, session restoration, transport loss beyond control peer and workspace route.
- **Decision: local blockers cleared; full Phase 6 acceptance remains blocked for production interactive use.**

**2026-12-29 round 3:** synthetic App Server controls 6/6 re-passed locally; no live workbench approval or session restoration on server. **ISS-03 P0-BLOCKER remains open.**


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — All four server control fixtures passed. Live workbench interaction and session recovery remain pending.

**Independent QA verification · 2026-12-29 22:25:** local synthetic controls 6/6 and 129 approval-role configuration verified. **ISS-03 P0-BLOCKER unchanged**; production interactive enablement remains closed.

**Independent live business acceptance · 2026-12-30:** live approve-after-reload, deny, cancel and cross-instance source restore passed over real business APIs. **Decision: scoped interactive QA flow passed;** concurrent turns, persistent App Server threads, browser UI walkthrough and untrusted-tenant approval still require separate acceptance (ISS-03).

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` approve/deny/cancel passed with `reload_same=true`, deny finished `completed` without `engine_unavailable`; engineering Chromium confirmed reload persistence and event-stream recovery. **Decision: scoped interactive QA flow passed; ISS-03 residual P0-BLOCKER unchanged** for concurrent turns, native persistent App Server threads, arbitrary project trees and untrusted-tenant approval.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled areas):** approve/deny/cancel, reload recovery, two-turn source continuity and cross-conversation concurrent queue passed. **Decision: scoped interactive QA flow passed; ISS-03 residual P0-BLOCKER unchanged** for same-conversation concurrent turns, native persistent threads, arbitrary project trees and untrusted-tenant approval.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas):** concurrent submit guard, cross-session approval isolation, revocation fencing and two-directory restore passed. **Decision: scoped interactive QA flow passed; ISS-03 residual P0-BLOCKER unchanged.**

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas):** execution phase display, queue hint, and post-disconnect cleanup receipts passed. **Decision: scoped interactive QA flow passed; ISS-03 residual P0-BLOCKER unchanged.**
