# Sandbox v2 · Full Business-Process Server Integration Test Plan

Use `/api/v1/health` for liveness. The root path `/health` serves SPA HTML. Check the model, worker and a real Run separately before business acceptance.

> Proposed · 2026-12-28 · [中文版](server-e2e-integration-test-plan.zh-CN.md) · [Architecture](../../architecture/sandbox/codex-opensandbox.en.md) · [Roadmap](README.md) · [Two-Host Smoke](line-f-integration/09-consolidated-process-report.md)

This document defines the end-to-end, full business-process integration test plan for the deployed two-host environment (**129 Application Server + 120 Sandbox Server**). It bridges the completed synthetic smoke tests in [09-consolidated-process-report.md](line-f-integration/09-consolidated-process-report.md) to real business-route qualification across Sandbox v2 Phases 0–9.

## 1. Server Baseline & Pre-Test Gates

### 1.1 Deployed Topology

| Component | 129 Application Server | 120 Sandbox Server |
| :--- | :--- | :--- |
| NexusDesk | Latest version running (API, 4 Workers, Web, Workspace) | Legacy version stopped |
| PostgreSQL | Running (`0124_codex_artifacts` head, existing data retained) | Stopped and backed up |
| OpenSandbox | Private SSH/TLS tunnel connected (preserving `Host` & HTTPS) | Service healthy (loopback + gateway relay) |
| Codex Tool Image | Remote invocation (`external` mode) | Pinned manifest deployed (`sha256:134c0e48b37ad026aff4ecb063d109837929d073e8c5d763583c6569509e82a5`) |
| Auto-Deploy | Unchanged | Legacy deploy target paused (`paused-compose.yaml`) |
| Existing Data | Retained (MinIO, DB, CI) | Retained (volumes, backups, rollback image) |

### 1.2 Mandatory Pre-Conditions & Known Blockers

Before opening any business route for testing, verify or resolve the following blockers identified in [09-consolidated-process-report.md](line-f-integration/09-consolidated-process-report.md) and [06-test-report.md](line-f-integration/06-test-report.md):

1. **Host Resource & Disk Quota Verification**: The 120 server must pass CPU/memory/PID checks (resolve the cgroup v1 vs `/sys/fs/cgroup/cpu.max` check) and enforce the 2 GiB writable-layer quota (requires XFS with project quotas rather than `overlay2` on `ext4`, or an explicitly approved equivalent).
2. **Trusted Input Staging**: Confirm `/workspace` is root-owned (`0755`) and `/workspace/input/` is read-only to the unprivileged execution user, so the workload cannot modify or forge staged inputs.
3. **Synthetic Test Isolation**: Use dedicated synthetic test tenants, accounts, and fixtures only. Never send production credentials or retained customer data into the sandbox. Keep one unrelated **Sentinel** container/instance running on 120 throughout the test run to verify cleanup isolation.

---

## 2. End-to-End Business-Process Test Matrix

### Stage A · Deployment Connectivity, Image Admission & Isolation (Phase 1 / Phase 9)

| Case ID | Scenario | Procedure | Expected Result | Trace |
| :--- | :--- | :--- | :--- | :--- |
| **IT-A1** | `external` mode auth & lifecycle decoupling | 1. Verify 129 connects to 120 private HTTPS endpoint with valid key.<br>2. Repeat with missing key, wrong key, and plaintext HTTP.<br>3. Restart/upgrade 129 app containers and inspect 120. | 1. Valid check passes without mutating 120 state.<br>2. Invalid/plaintext configs fail before admission and only block sandbox readiness.<br>3. 129 restarts never recreate, stop, or mutate 120 OpenSandbox services or volumes. | Phase 1 FR-1, FR-2 |
| **IT-A2** | Pinned digest & three-state separation | 1. Verify 120 pre-pulled image digest matches platform pin.<br>2. Simulate a mismatched/missing helper digest and submit a task. | 1. Service health, environment capability, and user authorization are reported separately.<br>2. Mismatched digest is denied before execution; **no image pull occurs in the user request path**. | Phase 1 FR-3 |
| **IT-A3** | Zero local fallback & legacy block | 1. Inspect 129 app/worker images for Codex binaries, Docker socket, or unconfined seccomp.<br>2. Sever 129→120 tunnel and submit a Codex run. | 1. No local Codex binary, Docker socket, or privileged override exists.<br>2. Run fails explicitly as remote-unavailable; **never falls back to 129 host or local Docker**; paused legacy stack on 120 remains unreachable. | Phase 4 FR-1, Phase 9 FR-1 |

### Stage B · Scoped Inference Proxy, MCP Gateway & Runtime Authority (Phase 3)

| Case ID | Scenario | Procedure | Expected Result | Trace |
| :--- | :--- | :--- | :--- | :--- |
| **IT-B1** | Scoped inference proxy end-to-end | 1. Run a real streaming model turn from 129 through 120.<br>2. Inspect sandbox env vars, process env, and `CODEX_HOME`.<br>3. Attempt requests from inside the sandbox with a forged tenant ID, unapproved model, or exceeded budget. | 1. Streaming response succeeds; token usage is attributed to the exact Run.<br>2. Only short-lived run identity exists in the sandbox; **no long-lived provider keys appear**.<br>3. Forged tenant, unapproved model, and over-budget calls are rejected by the proxy. | Phase 3 FR-1 |
| **IT-B2** | MCP tool gateway, approval & idempotency | 1. Scope a run to read-only tools plus one approval-gated write tool.<br>2. Trigger the write, approve it, then replay the same `operation_id`.<br>3. Mutate target/parameters after approval and resubmit. | 1. Only scoped MCP tools are exposed.<br>2. Write executes once with an audit receipt; replay causes no duplicate side effect.<br>3. Parameter mutation invalidates the prior approval and blocks execution. | Phase 3 FR-2 |
| **IT-B3** | Default-deny egress & mid-turn revocation | 1. Probe from inside the sandbox: 129 internal admin routes, 129 PostgreSQL/MinIO, 120 Docker socket, peer sandboxes, and unauthorized public URLs.<br>2. Revoke run/user authority mid-turn. | 1. All unauthorized probes are blocked by egress rules.<br>2. Revocation immediately blocks subsequent inference/MCP calls, aborts the turn, and **prevents late artifact publication**. | Phase 3 FR-3 |

### Stage C · Attachment Transfer, Office Delivery & Cross-Instance Continuity (Phase 4 / Phase 5)

| Case ID | Scenario | Procedure | Expected Result | Trace |
| :--- | :--- | :--- | :--- | :--- |
| **IT-C1** | On-demand DB & MinIO/S3 input staging | 1. Stage files in both DB and MinIO/S3 for Tenant A (plus 1 unselected file in the same library).<br>2. Run with 2 selected files; test boundaries of **11 files** and **>100 MiB**.<br>3. Revoke authority mid-transfer. | 1. `/workspace/input/` contains only the 2 selected files (read-only), **no bucket mount or storage credentials**.<br>2. Over-limit requests are rejected pre-admission.<br>3. Mid-transfer revocation halts staging and destroys the instance. | Phase 5 FR-1 |
| **IT-C2** | Office deliverable (CSV → editable Excel) | 1. Upload a sales CSV (values `10`, `15`) and instruct Codex to produce a `.xlsx` with sum formula.<br>2. Test CJK Word/PPT/PDF generation.<br>3. Place a path-traversal file, symlink, and malformed binary in `/workspace/output/`. | 1. Valid `.xlsx` delivered with recalculated total `25`; CJK documents render legibly via LibreOffice.<br>2. Traversal, symlink, and malformed outputs are rejected before publishing a download reference.<br>3. Valid artifact is stored privately and published as **V1**. | Phase 5 FR-2 |
| **IT-C3** | Cross-instance reuse (V1 → V2) & ACL | 1. Confirm V1 instance destruction returns `404` on 120.<br>2. Start a follow-up turn requesting a chart added to V1, producing **V2**.<br>3. Request V1/V2 as Tenant B; delete V1 and request again as Tenant A. | 1. Fresh instance receives only authorized V1 (no home/directory bundle restore) and produces V2 with chart.<br>2. V1 digest remains immutable.<br>3. Cross-tenant and post-deletion reads return `403/404`. | Phase 5 FR-3 |

### Stage D · Interactive Development, Specialist Tools & Fault Recovery (Phase 2 / Phase 6 / Phase 7)

| Case ID | Scenario | Procedure | Expected Result | Trace |
| :--- | :--- | :--- | :--- | :--- |
| **IT-D1** | App Server duplex controls (Workbench UI) | 1. Start an interactive dev run requiring command approval in Workbench.<br>2. Exercise **Approve → Decline → Mid-turn Interrupt → Channel Disconnect/Reconnect**. | Control signals route to the exact turn without cross-talk; interrupt stops child processes; disconnect follows protocol state and **never silently falls back to CLI**. | Phase 6 FR-1 |
| **IT-D2** | Software dev & project snapshot continuity | 1. Stage a small Python/Node repo; edit code and run a failing then fixed unit test.<br>2. Export project snapshot; destroy instance and resume in a new instance. | 1. Failing and passing test output stream accurately.<br>2. Export filters out `.env` and dependency caches (`node_modules`/`.venv`).<br>3. New instance restores by verified digest with edits intact. | Phase 6 FR-2, FR-3 |
| **IT-D3** | Specialist tools & dynamic install (Phase 7, if enabled) | 1. If browser/search enabled: visit authorized page, capture screenshot with source, trigger denied redirect.<br>2. If OCR/FFmpeg enabled: convert media and cancel a second job.<br>3. Test dynamic install with flag off, then with locked deps. | 1. Denied redirect is blocked prior to connection.<br>2. Cancelled media job leaves no partial artifact.<br>3. Dynamic install is off by default; when scoped, locked deps vanish with the instance. | Phase 7 FR-1–3 |
| **IT-D4** | Multi-worker ownership & dropped receipts | 1. Race 4 Workers on one execution intent; queue and cancel an entry at capacity.<br>2. Inject **dropped Create ack, dropped Command ack, dropped Destroy ack, and Owner Worker restart**. | 1. Exactly 1 Worker wins creation; cancelled queue entry creates no instance.<br>2. Dropped acks reconcile via correlation ID on 120 without blind retries; stale epochs cannot finalize.<br>3. Unconfirmed destroys retain quota hold until verified absent; **120 Sentinel survives all faults**. | Phase 2 FR-1–3 |

### Stage E · Startup Telemetry, Cutover Drill & Legacy Regression (Phase 4 / Phase 8 / Phase 9)

| Case ID | Scenario | Procedure | Expected Result | Trace |
| :--- | :--- | :--- | :--- | :--- |
| **IT-E1** | Phased startup timing & P50/P95 baseline | 1. Run cached-image, ≤1 MiB input series end-to-end (following [qa/opensandbox/desktop_trial.py](../../../qa/opensandbox/desktop_trial.py) span model).<br>2. Compare large input and delayed model.<br>3. If Phase 8 blank standby pool is enabled, race claim & verify destroy. | 1. Run Inspector separates **queue, alloc-to-healthy, input staging, Codex ready, first model response** without raw prompts in events.<br>2. Model delay does not inflate readiness.<br>3. P50/P95 recorded for tuning; standby instances hold zero user data and are never reused. | Phase 4 FR-3, Phase 8 FR-1–3 |
| **IT-E2** | In-flight drain & rollback rehearsal | 1. With an active run and an unconfirmed destroy, **freeze new admissions → drain in-flight → roll back app**.<br>2. Test rollback against an incompatible 120 image manifest. | 1. In-flight work drains cleanly with no duplicate side effects; cleanup & history remain intact.<br>2. Incompatible rollback keeps Codex route disabled; **DB migrations are never auto-reversed**. | Phase 9 FR-2 |
| **IT-E3** | Unrelated paths regression (zero interference) | 1. Run **offline Python calculation**.<br>2. Run **business simulation** and **historical replay**.<br>3. Run standard **ReAct / knowledge retrieval** chat. | 1. Offline calculation stays air-gapped with separate permissions.<br>2. Simulation and replay produce **0 OpenSandbox creations** on 120.<br>3. Standard ReAct and other engines remain unaffected. | Phase 9 FR-1, FR-3 |

---

## 3. Execution Order, Exit Gates & Evidence

1. **Recommended Execution Order**:
   - **Step 1 (Infrastructure Lock)**: Resolve/verify 120 cgroup/disk quota & trusted input staging → Execute `IT-A1`–`IT-A3`.
   - **Step 2 (Security & Core Office Flow)**: Execute `IT-B1`–`IT-B3` → Execute `IT-C1`–`IT-C3` (proving the primary "CSV → Excel V1 → destroy → Excel V2" user outcome).
   - **Step 3 (Interactive, Faults & Cutover)**: Execute `IT-D1`–`IT-D4` → Execute `IT-E1`–`IT-E3`.
2. **Exit Criteria & Evidence**:
   - **P0 Blockers**: Any isolation breach (cross-tenant read, key leak, egress bypass), data loss, duplicate side effect, or local execution fallback blocks acceptance.
   - **Evidence Package**: Record tested Git SHA, redacted config, pinned image digest, correlation IDs, 129 `codex_sandbox_runs` / artifact DB rows, and 120 `docker ps` + OpenSandbox inventory checks (confirming zero leaked task instances and Sentinel survival).
   - **Release Gate**: Keep production routing and untrusted multi-tenant execution disabled until all P0 cases pass and receive independent security and operations sign-off.
