# Sandbox v2 · Phase 6 · Support App Server and project continuity — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 5, 6 · [Roadmap](../README.md)

**交互式开发与跨实例恢复** · Continue a software project in a fresh sandbox while preserving interactive approval and interruption.

## User stories

- **US-1** · As a developer, I want to approve or interrupt only the turn I am viewing. (G-1)
- **US-2** · As a developer, I need a reproducible change set and the real build and test results. (G-2)
- **US-3** · As a developer, I want to resume an authorized project in a new sandbox without carrying over credentials. (G-3)

## Functional requirements

### FR-1 · Duplex turns

双向通道支持审批、打断和断线，不能静默改用 CLI。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Initialize, start, approve, interrupt and disconnect two concurrent turns |
| Behavior | Authenticate the private relay to sandbox-local stdio. Correlate thread, turn, request and approval IDs before sending controls. |
| Result | Correct turn receives the control exactly once, no silent protocol switch |
| Failure | Reject stale or reordered approvals and close a lost channel with an explicit outcome. |

### FR-2 · Project execution

在实例内修改、构建、测试 Python 和 Node 项目并交付变更。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Edit sample Python and Node projects and run one failing then corrected test |
| Behavior | Restore authorized sources to the writable project directory and run builds, tests and Git diff locally inside the instance. |
| Result | Failure is visible, corrected tests pass and the exported changes reproduce the edit |
| Failure | Report failed tests accurately and exclude build caches and dependencies from exports. |

### FR-3 · Resume

会话与文件分开保存，新实例只恢复获准的指定版本。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Destroy the original sandbox and resume the approved project in a different instance |
| Behavior | Verify session owner, snapshot version and digest before restoring filtered state to a fresh private home and project tree. |
| Result | Previous edits persist, unauthorized sessions fail and runtime secrets are absent |
| Failure | Fail closed on version mismatch or lost authorization and preserve prior versions. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_APP_SERVER_ENABLED = false, requires positive duplex evidence from phase 0 |

Check tenant and version binding on every restore. Neither approval messages nor session snapshots contain upstream keys or reusable tokens. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Initialize, start, approve, interrupt and disconnect two concurrent turns | Correct turn receives the control exactly once, no silent protocol switch | FR-1 |
| AC-2 | Edit sample Python and Node projects and run one failing then corrected test | Failure is visible, corrected tests pass and the exported changes reproduce the edit | FR-2 |
| AC-3 | Destroy the original sandbox and resume the approved project in a different instance | Previous edits persist, unauthorized sessions fail and runtime secrets are absent | FR-3 |
