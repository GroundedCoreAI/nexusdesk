# Phase 6 · Line E file tests

> Partial · 2026-12-27 · Based on 04 and 08 · 64e507ad plus working tree

## Scope and summary

Private project source manifests only. Reuse the [Phase 5 test environment and run](../phase-5-files-office/06-test-report.md). References below are in backend/tests/test_sandbox_artifacts.py.

| ID | Result | Evidence |
|---|---|---|
| P6-UT-01 | Outside Line E | Interactive approval routing pending |
| P6-UT-02 | Pass for path filtering | test_probe rejects hidden, traversal and dependency paths |
| P6-UT-03 | Pass | test_publication refuses a different checksum before returning bytes |
| P6-IT-01 | Outside Line E | Duplex turn handling pending |
| P6-IT-02 | Partial | test_edit_and_retry retains source V1 during edit. Remote builds pending |
| P6-IT-03 | Partial | test_publication reopens pinned Python content and denies another owner. New instance pending |
| P6-CM-01 | Partial | Source references checked. No session rollout stored or tested |
| P6-CM-02 | Partial | test_migration protects retained versions. No interactive drain |

## Residual risks

No protocol or remote build claim. Source path filtering cannot establish that arbitrary source text contains no secrets. Restrict export to approved files. Remote restore needs a fresh isolated writable tree.

## 3. Local Docker verification (2026-12-27, independent run)

Backend suites on fresh PostgreSQL 17 DB `nexusdesk_sandbox_v2_check`: **266 passed, 1 skipped** including `test_sandbox_artifacts.py` (path filtering, checksum-bound publication, owner denial) and all Codex App Server/controls/contract regressions.

Real SDK local Docker probe of `codex_fixture.py`: `codex app-server --listen stdio://` returned `{"stdio":"initialized","remote_duplex":"untested"}` and `codex exec --json --sandbox read-only --ephemeral` returned `{"cli":"synthetic_turn"}` against a synthetic loopback Responses API; `commands.interrupt(execution_id)` terminated a `sleep 45` process in 229 ms with exit_code -1 and verified destroy 404.

| Check | Result |
|---|---|
| P6-UT-01 | Pass (offline App Server regression) — stale response handling |
| P6-UT-02 / P6-UT-03 | Pass (`test_probe`, `test_publication`) — hidden/traversal path filtering and checksum-bound restore |
| P6-IT-01 | `pending_env` — remote duplex approval/interrupt/disconnect across two concurrent turns not available locally |
| P6-IT-02 | Partial (image offline) | `test_project_check` passed Python/Node/Java/C++ builds and tests inside the workload image; remote edit/build pending |
| P6-IT-03 | `pending_env` | Fresh-instance restore with session/file separation not exercised |
| P6-CM-01 / P6-CM-02 | Partial / `pending_env` | No upstream key in workload env; session state and interactive drain pending |

### Issues and blocking levels

| # | Level | Issue | Impact / action |
|---|---|---|---|
| ISS-03 | **P0-BLOCKER** | Authenticated remote duplex relay for approval/interrupt/disconnect and cross-instance project restore are not implemented/qualified; no session rollout stored or tested | Blocks Phase 6 acceptance and interactive production use; must not silently fall back to CLI |
| ISS-01 | P0-BLOCKER (associated) | Trial staging path permission error blocks synthetic CLI evidence chain | See Phase 0 ISS-01 |

## Local retest addendum · 2026-12-27

ISS-01 fixed. ISS-03 synthetic approval, rejection, interruption, control disconnect and project transfer passed. Production relay and session restore remain pending. [Evidence and limits](../line-f-integration/09-consolidated-process-report.md). Formal acceptance unchanged.

## Independent retest verification · 2026-12-27 19:20

| ID | Status | Blocking level | Evidence |
|---|---|---|---|
| ISS-03 (synthetic controls) | **Locally passed** | P0-BLOCKER retained for production | `qa/opensandbox/interaction_trial.py` exit 0, 6/6 scenarios: `accept` (`resolved=true`, `command=completed`, `marker=true`), `decline` (`command=declined`, `marker=false`), `interrupt` (`state=interrupted`, `marker=false`), `disconnect` (`channel_closed`, `marker=false`), `create` (workbook 25) and `revise` (parent digest + source restore + 26), all cleanup 404 |
| ISS-01 | **Locally closed** | P0-BLOCKER → dedicated Linux only | Shared fixture uses `/workspace/project/trial.py` |
| Remote relay / session restore / concurrent turns | **Open** | **P0-BLOCKER** | No public relay or reusable session state; transport loss beyond the control peer and workspace route unqualified |

The synthetic control path uses a sandbox-private Unix socket and one fresh App Server process per decision; it does not qualify production interactive approval or session restoration.

## Independent retest · 2026-12-29 (round 3)

`interaction_trial.py` re-passed 6/6 scenarios (accept marker true; decline/interrupt/disconnect marker false; create/revise workbook 25 → +26); no production relay or reusable session state. Server `09-consolidated-process-report.md` confirms no end-to-end workbench approval or live business interaction was authorized. **ISS-03 P0-BLOCKER remains open** for production relay, concurrent turns, transport loss beyond control peer and session restoration.


**[Engineering follow-up after round 3](../line-f-integration/09-consolidated-process-report.md) · 2026-12-29** — All four server control fixtures passed. Live workbench interaction and session recovery remain pending.

## Independent QA verification · 2026-12-29 22:25

Local `interaction_trial.py` re-passed 6/6 (only `accept` marker true; decline/interrupt/disconnect false; create/revise workbook 25 → +26); 278 targeted tests passed. 129 account roles `Sandbox QA Approval` (`approval.read`, `approval.process`) and `sandbox-limited` intact; worker probe `configuration_required`. Server duplex evidence accepted from `09-consolidated-process-report.md`. **ISS-03 P0-BLOCKER** remains for live workbench approval, concurrent turns, transport loss beyond control peer and session restoration.

## Independent live business acceptance · 2026-12-30

Live one-time `pwd` approval verified over real workspace API: reload preserved the single pending `command` (`a25b9f9b…`), `approve_once` → completed with `/workspace/project` (run `71ccad53…`); `deny` → failed with no project; `cancel` while awaiting approval → cancelled with no project. Two-turn source continuity verified across separate sandbox instances (`1d37c53e…` → `61d93753…`, `main.py` and `helper.py` with marker `SBVF-QA-1230-f5f86dd8`, identical SHA `23052375…`). **Remaining ISS-03 P0-BLOCKER**: native persistent App Server threads, concurrent turns, transport loss beyond control peer, arbitrary project trees and independent browser UI acceptance.

**Independent QA verification · 2026-12-30 11:00 (round 6):** `default` workspace API confirmed all three control paths on `sbv2-live-1230-08` with `reload_same=true`: `approve_once` → `completed` + `/workspace/project`; `deny` → `completed` + no project + no `engine_unavailable`; `cancel` → `cancelled` + no project. Engineering Chromium evidence in `09-consolidated-process-report.md` additionally verified approval after reload, aborted event-stream recovery and stop-while-pending with zero outstanding cleanup. Local `interaction_trial` re-passed 6/6. **ISS-03 residual P0-BLOCKER unchanged** for concurrent turns, native persistent App Server threads, arbitrary project trees, transport loss beyond control peer and untrusted-tenant approval.

**Independent QA verification · 2026-12-30 11:40 (round 7 · 8 enabled feature areas · `default`):** approve/deny/cancel and reload recovery passed (`reload_same=true`; approve `completed` with `/workspace/project`, deny `completed` without project or `engine_unavailable`, cancel `cancelled`); two-turn source continuity `34b5b22e…`→`61dd381d…` with marker `SBVF-QA-R7-853e9016`; cross-conversation concurrent queue `fbbadd86…`/`764138ca…` both completed. **ISS-03 residual P0-BLOCKER unchanged** for same-conversation concurrent turns (409 serialization), native persistent App Server threads, arbitrary project trees and untrusted-tenant approval.

**Independent QA verification · 2026-12-30 16:50 (round 8 · 5 focused areas · `default`):** concurrent submit protection 409 `conversation_busy` (pending approval and simultaneous double submit, single run each); cross-session approval isolation 409 `control_turn_closed` for all four cross-run variants, distinct interaction ids/turns, approve→completed with `/workspace/project`, deny→completed without, replay 409; mid-approval session revoke 401 `invalid_local_session` and disable→`failed`/`IAM_DENY`; two-directory restore. **ISS-03 residual P0-BLOCKER unchanged** for two simultaneous pending approvals, native persistent App Server threads, arbitrary project trees and untrusted-tenant approval.

**Independent QA verification · 2026-12-30 17:55 (round 9 · 4 focused areas · `default`):** workbench `PendingControls` rendered 等待沙箱资源 during real `waiting` phase (8 polls `X-Sandbox-Phase: waiting`), opt-in header contract unchanged (no header without `1`, JSON array with 7 keys, `private, no-store`, cross-owner 403), approve/deny after early SSE closure both completed with `cleanup=verified`; approval expiry `38c9afd4…` → 409 `control_turn_closed`, `failed`/`run_timeout`, cleanup verified. **ISS-03 residual P0-BLOCKER unchanged** for two simultaneous pending approvals, native persistent App Server threads and untrusted-tenant approval.
