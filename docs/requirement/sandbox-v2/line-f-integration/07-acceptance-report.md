# Sandbox v2 · Line F Integration & Closing Acceptance Report

> Accepted (Scoped Stabilization) · 2026-12-30 · [中文版](07-acceptance-report.zh-CN.md) · [Acceptance Plan](05-acceptance-plan.md) · [Consolidated Test Process](09-consolidated-process-report.md)

## 1. Acceptance Decision

| Item | Detail |
| :--- | :--- |
| **Decision** | **Passed (Scoped Functional & Business Acceptance — Feature Expansion Frozen)** |
| **Acceptance Owner** | **JackChow** |
| **Date** | 2026-12-30 |
| **Environment** | 129 Application Server (`sbv2-live-1230-12`, Web/Workspace `1230-11`, PostgreSQL `0125_codex_phase_metrics`) + 120 Sandbox Server (OpenSandbox `external` mode, pinned image `sha256:134c0e48b37ad026aff4ecb063d109837929d073e8c5d763583c6569509e82a5`, capacity `1`) |
| **Baseline Reference** | Remote feature HEAD `64e507ad` + verified server deployment `sbv2-live-1230-12` |

## 2. Verified Scope & Evidence Summary

All core Sandbox v2 business flows in the trusted/controlled scope have been verified without remaining functional or business blockers:

1. **External OpenSandbox Connectivity & Pinning**: 129 connects to 120 via private SSH/TLS relay (`external` mode) with pinned workload digest; no local Codex fallback or Docker socket exposure on 129.
2. **Scoped Model & MCP Gateway Authority**: Real streaming inference through the scoped proxy without exposing long-lived provider keys; MCP approval gating, parameter binding, idempotency, and mid-turn session/account revocation (`401 invalid_local_session` → `IAM_DENY`) verified in [the consolidated process report](09-consolidated-process-report.md).
3. **Attachments, Office Outputs & Multi-Directory Project Restore**: DB and MinIO/S3 attachment staging, CSV-to-Excel office deliverables, cross-instance artifact reuse, and nested project save/restore (`src/main.py`, `tests/main.py`) verified.
4. **Interactive Controls, Concurrency & Cleanup Receipts**: Approve/deny/interrupt, concurrent submit protection (`409 conversation_busy`), cross-session approval isolation (`409 control_turn_closed` / `403`), workbench phase headers (`X-Sandbox-Phase: 1`), queue hint (`等待沙箱资源`), and early SSE disconnect cleanup (`39/39` runs `cleanup=verified`, `phase=finished`, zero leaked reservations) verified in [the consolidated process report](09-consolidated-process-report.md).
5. **Observability & Transport Recovery**: 7-metric Run Inspector timings, redacted `sandbox.audit` summary endpoint (`GET /observability/sandbox/{rid}`), and isolated transport disconnect cleanup (`qa/server_recovery.sh transport`) verified in [the consolidated process report](09-consolidated-process-report.md).

## 3. Agreed Closing Follow-Ups (Tracked Separately)

No additional functional or business blockers remain for the frozen scope. The following closing operational items are tracked separately by the owner:

1. **Non-blocking observability polish**: Clarify `revoked=true` terminal grant-fencing label vs `IAM_DENY`, and expose a safe timeout code instead of `other` where appropriate.
2. **Code merge & full CI**: Finalize local/branch merge to `integration` and pass full CI via push/PR.
3. **Independent browser E2E sign-off**: Complete final independent tester browser E2E sign-off on the deployed 129 console and workspace.
4. **Current-version deploy & rollback drill**: Pin candidate/fallback digests and rehearse drain + rollback for `sbv2-live-1230-12` (`0125_codex_phase_metrics`) without auto-reversing DB migrations.
5. **Retained security & resource guardrails**: Keep 120 node capacity at `1`, CPU/RAM/PID limits, default-deny egress, and `cleanup=verified` anomaly cleanup active. Keep untrusted multi-tenant execution, Phase 7 specialist tools, Phase 8 standby prewarm pool, native persistent Codex threads, and simultaneous multi-sandbox approvals **disabled** unless separately qualified for future business needs.
