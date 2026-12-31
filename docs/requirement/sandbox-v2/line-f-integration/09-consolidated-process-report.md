# Sandbox v2 · Consolidated Test Process Report

> 2026-12-30 · Consolidates and supersedes the 14 intermediate process reports listed in §9.
> Formal decision remains [07-acceptance-report.md](07-acceptance-report.md) (中文版: [07-acceptance-report.zh-CN.md](07-acceptance-report.zh-CN.md)).
> Baseline plan: [04-test-plan.md](04-test-plan.md) · [05-acceptance-plan.md](05-acceptance-plan.md) · [server-e2e-integration-test-plan.md](../server-e2e-integration-test-plan.md).

## 1. Retention assessment

The round-by-round reports were working evidence for nine independent QA rounds and the corresponding engineering fixes. Once the scoped acceptance decision was signed, their standalone value is low: they are highly redundant, mutually referencing, and 85 links across the phase reports pointed at them. Their information value is high, however — they are the only record of the issue ledger (ISS-01…ISS-12), the numeric evidence, the fix/retest chronology and the retained P0/P1/P2 gates.

Conclusion: **condense into this single report, then remove the 14 originals.** The phase-level `06-test-report.md` / `07-acceptance-report.md` files, the line-F `01`–`08` documents and the acceptance report are formal deliverables and are retained. All inbound links to removed files were redirected here; anchors `#phase-8-server-samples` and `#actual-rollback-on-129` are preserved below.

## 2. Baseline and environment

| Item | Value |
| :--- | :--- |
| Scope | Sandbox v2 (OpenSandbox SDK 1.3.1, real Codex 0.177.0 + App Server) across phases 0–9 |
| Local | Docker Desktop ARM64, local Docker ID `sha256:1554d0104e274907d513fd4e16a685d6742fe300539e6f1030adaf6f7cd5be56`, private CA gateway `127.0.0.1:18443` |
| 129 application | `https://129.204.22.146/`, `https://129.204.22.146/workspace/`, API `/api/v1/`; tenant `local`, business `customer-service`, workspaces `default` and `sandbox-test` |
| 120 execution | OpenSandbox `external` mode, private SSH/TLS relay; capacity **1** active sandbox, 2 CPUs, 2 GiB RAM, 128 PIDs, UID 1000, overlay2 on ext4 |
| Final deployed versions | API/worker/gateways `sbv2-live-1230-12`, console `sbv2-console-1230-11`, workspace `sbv2-workspace-1230-11`; DB head `0125_codex_phase_metrics` |
| Final pinned digest | `sha256:134c0e48b37ad026aff4ecb063d109837929d073e8c5d763583c6569509e82a5` (earlier QA digest `sha256:d43b991697f8082e9b1dbaf8e278b0fb680e6ea54fb16b0dc809e59c59d011ce`) |
| QA accounts | `sandbox_admin` (admin, 84 permissions incl. `sandbox.audit`), `sandbox_runner`, `sandbox_approver`, `sandbox_editor`; temporary operators created and disabled during rounds 7–9 |
| QA employee | 「沙箱业务验收 Codex」 V2 `2b2acb5f-12e7-4f1e-aa80-6e2e92e73de5` (default) / V3 `cc141018-4543-48c9-b745-faffa6e9b348` (sandbox-test) |
| Access constraints | QA had no SSH/DB access from the Mac (SSH password variables empty); evidence came from public/owner APIs and headless Chromium. Business Codex enabled from round 5 onward. |

Security boundary throughout: no long-lived provider key in the sandbox, default-deny egress with two allowed private 129 listeners, read-only root-owned `/workspace/input`, no local Codex fallback on 129, no Docker socket exposure, untrusted multi-tenant execution disabled.

## 3. Issue ledger

| ID | Subject | Outcome | Residual / gate |
| :--- | :--- | :--- | :--- |
| ISS-01 | Writable project path for upload/argv/cwd | Fixed; 60 local runs completed, SDK 404 after each destroy | Dedicated Linux qualification with published pin |
| ISS-02 | Local digest cache / prepare | Mitigated by `desktop-check` (loopback TLS, auth, infra pins, exact image ID) | Bundled prepare still requires published manifest |
| ISS-03 | Real model/MCP authority, live turns, revocation, concurrency, sessions | Scoped business QA passed (rounds 5–9) | **P0 residual**: native persistent Codex threads / cross-Worker resume, two simultaneous pending approvals, network-fault recovery with live owner, general shell escalation, untrusted tenants |
| ISS-04 | Moto S3 dependency | Installed in dev group; isolated migrated DB test passed | Does not certify MinIO / live bucket |
| ISS-05 | Startup timing samples | 3 cached profiles × 20 samples; 60-sample P95 ready ≈2064 ms | Remeasure on intended execution nodes |
| ISS-06 | Command interruption | `commands.interrupt` verified (276 ms round trip incl. confirmation) | Process-tree termination for all engines unverified |
| ISS-07 | Timings / Run Inspector | 7 integer phase timings exposed and rendered in deployed console (rounds 8–9) | **P2**: production P50/P95 SLO |
| ISS-08 | Standby pool | Deliberately zero; zero standby permitted by phase 8 plan | **P2**: shared-store outage / exclusivity / two-worker evidence |
| ISS-09 | Fault recovery, drain, rollback | Synthetic owner-loss/drain and QA rollback verified | **P0**: production-grade recovery, validated rollback pair, independent release review |
| ISS-10 | SDK receipt loss | Real 202/204 receipt-loss injection passed; unique owned handle recovered | Closed; process-level cross-Worker failover still P0 |
| ISS-11 | Codex binary in app image | Removed from app image; verified | Closed |
| ISS-12 | Backend CI failures | Targeted fixes; clean-DB full suite 3782 passed / 19 failed / 17 skipped; 13 order-dependent pass in isolation, 6 macOS cgroup `pending_env` | **P1**: full CI green via push/PR |
| ENV-01/02/04/05/06 | cgroup v2 / disk quota / egress / grants | cgroup v1 host; Docker rejected writable-layer quota on ext4 (requires XFS project quotas) | **P0**: 120 ext4 hard quota paused; untrusted execution closed |

Additional environment findings: F-01 (`sandbox-test` lacked bound service app / knowledge library → later published `sandbox-test-app` v1, still needs human grant), F-02 (limited-role UI 403 banners), F-03 (JSON health is `/api/v1/health`, not `/health`), login rate limit 30/15 min/IP (`local_login_rate_limited` 429), single active Run per conversation (409 `conversation_busy`).

## 4. Round chronology

| Round | Date / build | Focus | Verdict and key evidence |
| :--- | :--- | :--- | :--- |
| 1 | 12-27 local Docker | All features, phase 0–9 docs | 06/07 reports produced; ISS-01…10 raised. Focused regression 99 tests passed; 3 cached startup profiles measured |
| 2 | 12-27 | Developer fixes retested locally | ISS-01/02/04/05/06/10 local close; ISS-11/12 raised. `local-remediation.md` recorded the full issue ledger |
| 3 | 12-28 `sbvf-20261228083556` | Two-host smoke | 32 native + 8 skill checks passed; 2 rounds of create/revise/decline/interrupt/disconnect/accept, 12×404 post-delete lookups; synthetic Codex turn 2.503 s to inspection / 7.892 s to completion. Admission closed (cgroup v1, ext4 quota) |
| 4 | 12-28 `sbvf-e2e-20261228-2148` | Public UI/API E2E phase 0–6 | 0 Runs admitted; `codex_adapter_unavailable`, `model_backend=unconfigured`; RBAC boundary PASS (3 permissions / 5 of 23 menus in `sandbox-test` vs 44 permissions in `default`); F-01…F-03 recorded. No FAIL at reachable layer |
| 5 | 12-29 `sbv2-iss12-20261229-2006` | Remediation + retest | 63 targeted tests (Moto case), 427 + 123 targeted batches, 6 migration cases; attachment `dcd90e56…` 202→ready, runner download identical, approver 403; receipt-loss correlation `0f131e3f…` recovered exactly one instance; 120→129 TLS 204/403; trusted input 422/204/422, UID 0 mode 0444; cross-instance XLSX handoff |
| 6 | 12-29 | Server recovery / drain, default workspace retest | Owner-loss `12a533c4…` → 4 competing workers, exactly one uncertain receipt; drain `158ab61d…` → 2 cancelled receipts; 34 offline + 39 targeted tests; Chromium on `default`: approval after reload, dropped event stream, stop, deny `engine_unavailable` fix, upload, V1/V2 with SHA match |
| 7 | 12-30 `sbv2-live-1230-10`, migration 0125 | 8 enabled features | Revoke during approval → `98969900…` `IAM_DENY`; 409 `conversation_busy`; overlapping runs `fc573e73…`/`6da63948…`; nested project `src/main.py`/`tests/main.py` (16823 / 92173); 7 Run Inspector timings; specialist tools `test_tools.py` fixture passed in synthetic drain only |
| 8 | 12-30 16:50 | 5 focused areas | All passed. Two-directory restore `35f5fd74…`→`7d5274bf…` (24518 / 81234); 409 `conversation_busy`; cross-run approval 409 `control_turn_closed` ×4; revoke → `772c6a64…` `failed`/`IAM_DENY`; console Run Inspector 7 values (11995/4/3111/1071/153/1430/618 ms). 0 non-terminal runs |
| 9 | 12-30 17:55 | 4 focused areas | All passed. `sandbox.audit` ops summary (8 allowlisted fields, `private, no-store`, 421/403/404/422 denial matrix); `X-Sandbox-Phase: 1` opt-in; `awaiting sandbox resources` queue hint (`queue_ms` 53285); SSE early-close cleanup `3deb5785…`/`3e296496…` → `cleanup=verified`; 39/39 runs verified, 0 active. Business Codex kept enabled |
| Closing | 12-30 22:01 | Product staged acceptance | **Passed (Scoped Functional & Business Acceptance — Feature Expansion Frozen)**, owner JackChow; evidence review at 21:29 confirmed 129/120 versions, 6 default runs with verified cleanup, and no unresolved reservations |

## 5. Verified capabilities (consolidated evidence)

**Deployment / protocol.** `external` mode on 129 with pinned workload digest; private SSH key restricted to a fixed TLS relay command (no interactive shell), per-user systemd socket units; gateway/client certificate renewal due before 2027-03-28/29. SDK `ConnectionConfig`, `files.write_file/read_file`, `commands.run`, `commands.interrupt` (not `Sandbox.kill()`). Reverse proxy Host-header issue resolved by preserving Host + HTTPS scheme. First SDK attempt recorded deletion; 12 post-deletion lookups 404, zero remaining labeled instances.

**Authority / isolation.** Scoped model & MCP gateways via Qianfan Sandbox QA profile (deepseek-v4.1-flash-1214); shared gateway image `sbvf-qianfan-20261229-0053` filters private reasoning items. Default-deny egress to exactly two addresses on `172.19.0.240/241`; anonymous Responses/MCP 403, readiness 204 with deployment identity. Restricted `sandbox-limited` role in `sandbox-test` (3 permissions, `can_operate:false`, 5/23 menus) vs `operator` in `default` (44 permissions). Cross-account: approver download 403; `sandbox_approver` on admin's pending run 403 `workbench_access_pending`; admin observability owner-scoped (403 `CONVERSATION_OWNER_MISMATCH`). `sandbox.audit` is `assignable=true`, `delegable=false`, held only by `admin`; `sandbox.summary_read` audit records `found=true/false` (26 entries by round 9).

**Files / Office / project restore.** CSV→Excel V1 (`=SUM(B2:B3)`, cached 25, 0 charts)→V2 (chart, immutable V1, parent digest match), SHA-256 matched the ledger, V1 re-download unchanged. Attachment 202→ready with MinIO bucket/object key, no inline original; runner download identical, approver 403. `save_source` / `read_source` restore across fresh instances, including nested `src/main.py` and `tests/main.py` (round 8: 24518 / 81234; `input_ms` 6→1071). Limits: allowed UTF-8 files, ≤10 files, ≤12 path components, 150 ASCII chars per component, 400 overall; parent directories created with directory descriptors and no-follow opens. Arbitrary project trees and native persistent threads are not covered.

**Interactive controls.** `inspect_project_directory` triggers one-time `pwd` approval; `approve_once` / `deny` / `cancel`, reload persistence, event-stream disconnect recovery, `engine_unavailable` fix (nonempty failure message), and approve/deny after terminal all verified. Approval isolation: distinct interaction ids/turns, four cross-run attempts 409 `control_turn_closed`, 409 on replay; only the approved run's history contains `/workspace/project`. Concurrent submit: 409 `conversation_busy` for pending and simultaneous double submit (single run). Mid-approval session revoke → stale token 401 `invalid_local_session`; account disable → run `failed`/`IAM_DENY` with null output, `interactions []`, no project path; audit `member.sessions_revoked` 08:44:58 UTC. Session revocation invalidates interactive access immediately; run authorization follows the account `enabled` flag (12.225 s later in the round-8 sample).

**Observability / operations.** `GET /observability/sandbox/{rid}` returns exactly 8 allowlisted fields (`status, phase, cleanup, revoked, outcome, artifact_count, timing_ms, error_code`), `private, no-store`, no prompt/reply/principal/token/handle/trace; `error_code` allowlisted (`run_timeout` → `other`). `X-Sandbox-Phase: 1` opt-in on the owner-checked interaction poll preserves the JSON array contract (7 item keys) and adds phase headers: `waiting → allocating → preparing → executing → approval → executing → recovering → finished`. Run Inspector `sandbox_timing_ms` has 7 integer keys: `queue_ms, allocation_ms, input_ms, engine_ms, first_delta_ms, first_text_ms, run_first_text_ms`. Queue hint 「等待沙箱资源」 rendered for `waiting` (8 consecutive polls); `queue_ms` 11132 / 10490 / 53285 in contention samples. `revoked=true` on every terminal run is a normal grant-fencing marker, not an IAM denial.

**Recovery / cleanup.** Synthetic owner-loss and drain rehearsals used disposable PostgreSQL DBs, fixed 120 probes and the online 129 worker; each yielded exactly one uncertain receipt or two cancelled receipts, stale owner fenced, zero outstanding, 404 and empty correlation lookup. Isolated transport disconnect `qa/server_recovery.sh transport` (correlation `7b275987135646bbbbf11318dbaa6f48`, directory `qa-recovery.uB0gojH2`) produced one uncertain receipt with a fenced stale claim; launcher deletes the temporary DB on exit, so an independent repeat should export redacted DB results before teardown. Early SSE closure (4–5 frames, 0.06 s) left the run `running`; approve path → `completed`/`outcome=succeeded`, cancel path → `cancelled`/`outcome=cancelled`, both `phase=finished, cleanup=verified, artifact_count=0`; next run `queue_ms=5`, no leaked reservation. Final ledger: 39 runs (34 completed / 3 cancelled / 2 failed), 39/39 `cleanup=verified`, 12 artifacts total, 0 running/queued, 0 unresolved cleanups.

## Phase 8 server samples

129→120, 20 fresh instances per profile with cached image and a synthetic CLI turn; milliseconds, P50 / P95. Total ends at turn completion. Excludes business grants, real model first token, Run Inspector and trusted attachment service. The 2 MiB staging cost is the largest observed difference.

| Profile | Allocation | File staging | Elapsed to ready | Total |
| --- | --- | --- | --- | --- |
| 1 KiB | 2530 / 2673 | 76 / 79 | 3190 / 3334 | 3908 / 4058 |
| 2 MiB | 2516 / 2574 | 5233 / 5442 | 8308 / 8539 | 9050 / 9261 |
| 1 KiB with delayed fixture | 2531 / 2604 | 75 / 99 | 3202 / 3503 | 4419 / 4778 |

Local cached-startup observations: 1 KiB allocation 1888/1910, staging 19/21, ready 2036/2056, synthetic response 39/47, total 2773/2806 ms. Business mixed sample (25 completed runs): reservation→command 3142/3832, reservation→turn start 6432/9600, turn start→first agent message 4494/11700, accepted→finished 17986/27733 ms. Seven successful cleanup-verified default attempts since 09:32 UTC: allocation P50/P95 3110/3502 ms, queue 8/53285 ms (`percentile_disc`, P95 = sample max). **These mixed QA samples include deliberate contention and cannot establish production SLOs.**

## Actual rollback on 129

After verifying zero queued/running jobs and zero unverified cleanup records, API, runtime-worker, model and MCP gateway images were rolled back from `sbv2-live-1230-07` to `sbv2-iss12-20261229-2006` with the retained disabled configuration; running image names, disabled Codex/App Server/artifact flags, healthy gateways, HTTP 200 and matching downloads were checked. All four images and the enabled configuration were then restored and a two-turn trial repeated. The first publish during gateway warm-up returned 409 — wait for a fresh `opensandbox_verified` worker probe before publishing. Schema stayed at `0124_codex_artifacts`; frontend, databases, object store and 120 were retained. This verifies a drained QA rollback only. Retained images do not establish a compatible rollback for `1230-12`: pin candidate/fallback digests, freeze admission, drain or quarantine, retain cleanup and history, verify rollback without reversing migrations, and review the exact tested release independently.

## 6. Blocking levels and retained gates

| Level | Items |
| :--- | :--- |
| **P0-BLOCKER** | ISS-03 residual (native persistent Codex sessions / cross-Worker resume, two sandboxes awaiting approval, network-fault recovery with Worker alive, general shell escalation, untrusted tenants); ISS-09 production-grade fault recovery / rollback / independent release review; 120 ext4 writable-layer hard quota (untrusted execution closed) |
| **P1** | Full backend CI via push/PR (CI on a prior SHA cannot certify the current working tree); independent tester browser E2E sign-off; Phase 7 specialist tools qualification; local/branch merge to `integration` |
| **P2** | Production P50/P95 SLO; standby prewarm pool (zero standby permitted by phase 8 plan) |
| Non-blocking polish | Clarify `revoked=true` as grant invalidation vs `IAM_DENY`; expose a safe timeout code instead of `other`; operator summary should be separately authorized, audited and tenant-scoped |

**Decision at closing:** scoped functional and business acceptance passed with feature expansion frozen; production cutover is **not approved**. Guardrails to keep: 120 capacity 1, CPU/RAM/PID limits, default-deny egress, `cleanup=verified` anomaly cleanup. Keep untrusted multi-tenant execution, specialist tools, standby pool, native persistent threads and simultaneous multi-sandbox approvals disabled unless separately qualified.

## 7. Non-blocking observations and limitations

1. A Run's status becomes `running` before sandbox allocation; `queue_ms` is the authoritative wait figure. Short phases can fall between the workbench 2-second `PendingControls` polls.
2. Admin observability is owner-scoped; the `sandbox.audit` summary is the intended operator path for another user's run. Personal runs are owner-filtered before pagination.
3. `revoked=true` is a terminal grant-fencing marker (`terminal()` writes `revoked_at`), not an IAM-denial signal; read `error_code`/`outcome` for diagnosis. Model/MCP checks require a running attempt, no revocation, matching epoch and handle, and live authorization.
4. Session revocation alone does not cancel already accepted work; the 12.225 s interval before account disable in the round-8 sample cannot establish whether a gateway request would have succeeded during it, and no stale gateway credential was replayed.
5. Two simultaneously pending approvals are unreachable with node capacity 1; only the reachable overlap (A pending, B admitted/queued) was verified. Two configured sandboxes would need 4 CPUs / 4096 MiB vs 120's 2 CPUs / 3583 MiB.
6. Synthetic cleanup rehearsals qualify safe termination and cleanup, not automatic resumption. Full host partition, independent data-path disruption with a live owner, process failover with turn continuation and native thread recovery remain unqualified; test on isolated infrastructure with a separate observer.
7. The two-host isolated transport check (report 19) was accepted as engineering evidence only; QA independently verified owner-side cleanup receipts and capacity release via the ops summary and subsequent runs, not the 120-side reservation table.
8. Model instructions do not guarantee correct tool arguments; server-side authorization remains enforced (first manual CSV attempt `f6829361…` produced an artifact despite two denied table reads).
9. Local full-suite result 3782 passed / 19 failed / 17 skipped on a clean DB: 13 failures were order-dependent and passed in isolation, 6 were macOS cgroup `pending_env`. Full CI confirmation remains P1.

## 8. Reproducibility and evidence pointers

- QA harness and scripts: [`qa/opensandbox/README.md`](../../../../qa/opensandbox/README.md) (local v2 regression, private relay and recovery checks, opt-in workspace business trial), `qa/opensandbox/*.py`, `qa/opensandbox/server_recovery.sh`; deployment tool `deploy/opensandbox/manage.py` (`check`, `prepare`, `desktop-check`).
- Formal records: each phase's `06-test-report.md` / `07-acceptance-report.md` (20 files, with round 8/9 independent QA markers), line-F `01`–`08` documents, and the acceptance report.
- Desensitized QA evidence archive (outside the repository): `sandbox-v2-qa-archive/` in the WorkBuddy workspace — scripts, sanitized result JSON, key screenshots, retest `jsonl` and cleanup manifests. **Temporary QA credentials, tokens, local dev CA private key, SSH host-key entries and `/tmp` artifacts were removed during the closing cleanup; no plaintext credential remains in the archive.**
- Private server evidence directories (129/120, operator home `~/.local/share/sbvf-20261228083556`) contain snapshots with secrets and must never be distributed.

## 9. Superseded documents (removed after consolidation)

| Original | Purpose |
| :--- | :--- |
| `09-server-smoke.md` | Two-host smoke, pinned digest, SDK lifecycle, cgroup/quota admission |
| `10-server-e2e-phase0-6-report.md` | Public UI/API E2E phase 0–6, F-01…F-03, desensitized log |
| `11-server-remediation.md` | Local/E2E follow-up, F-01…F-03 fixes, provider gateway probes |
| `12-server-retest.md` | Round 3 retest, QA access, 129→120 evidence, test network maintenance |
| `13-server-recovery.md` | Owner-loss/drain rehearsals, Phase 8 server samples |
| `14-live-business.md` | Live business flows (CSV→V1→V2, approval, project restore), QA rollback |
| `15-default-workspace-retest.md` | Chromium `default` retest, browser observations, timing sample |
| `16-round-7-engineering-follow-up.md` | Round 7 deployment, ISS-03/ISS-09/ISS-07/08 evidence, phase 7 fixture |
| `17-round-8-focused-retest.md` | Round 8 five focus areas (independent QA) |
| `18-round-8-server-evidence.md` | Round 8 server-side revocation timeline and scope |
| `19-operations-and-transport.md` | `sandbox.audit` ops summary, phases, isolated transport loss |
| `20-round-9-focused-retest.md` | Round 9 four focus areas (independent QA) |
| `21-round-9-evidence-review.md` | Engineering cross-check of reports 16–20, release decision |
| `../local-remediation.md` | Local remediation issue ledger ISS-01…ISS-10, cached startup, drain procedure |

All inbound links to these files were redirected to this report. A read-only backup of the originals is kept outside the repository in `sandbox-v2-qa-archive/process-reports-backup/`; the repository copies were moved to the system Trash (recoverable until emptied).
