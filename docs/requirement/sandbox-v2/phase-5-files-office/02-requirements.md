# Sandbox v2 · Phase 5 · Deliver private files and office outputs — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 4.1 · [Roadmap](../README.md)

**用户资料、S3 与办公成果交付** · Generate a verified editable workbook and reuse its exact version after instance destruction.

## User stories

- **US-1** · As a document owner, I want to share only the files selected for this task. (G-1)
- **US-2** · As a document owner, I need an editable, recalculated workbook with an accurate total and readable labels. (G-2)
- **US-3** · As a document owner, I want to add a chart later without overwriting the original workbook or widening access. (G-3)

## Functional requirements

### FR-1 · Scoped inputs

只加载本次授权的附件，默认不挂载 S3，保留现有文件限制。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Run DB and S3 fixtures with selected and unrelated files, then revoke during transfer |
| Behavior | Recheck ownership, readiness, ID set, digest, disk and type limits. Enforce 10 files and 100 MiB total. Transfer with bounded concurrency to read-only /workspace/input after binding. Prefer authorized queries for summaries. |
| Result | Only selected verified files appear. No bucket mount or inherited access. Revocation stops transfer |
| Failure | Reject excess, deleted or changed files before execution. Stop and destroy on revocation. |

### FR-2 · Output quality

本地编辑和校验真实文件，未通过检查的产物不得下载。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Produce XLSX from CSV, exercise Word, slides and PDF with CJK text, submit a malformed variant |
| Behavior | Work in /workspace/project and /workspace/tmp. Extract only declared regular files from /workspace/output. Recalculate formulas and verify rendering, format, digest and size. |
| Result | Workbook total equals 25, other files render legibly and invalid output has no public reference |
| Failure | Reject links, traversal, malformed or excessive output. Keep partial files private. |

### FR-3 · Versioned delivery

产物按版本私有保存，下载、复用及删除后都重新检查权限。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Destroy original instance, add a chart in a fresh one, then request V1 as another user |
| Behavior | Return authorized artifact IDs through Run results. Reauthorize preview, download and reuse. Persist a new version on edits and expire content under retention policy. |
| Result | V1 hash unchanged, V2 contains the chart, cross-user read denied and retry publishes once |
| Failure | Deny foreign, expired or late publish requests. Clean orphan objects on failure. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_ARTIFACTS_ENABLED = false, use existing attachment storage configuration |

Migrate both fresh and existing fixtures. Verify no bucket credentials, foreign attachment or deleted version in the workload or download response. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Run DB and S3 fixtures with selected and unrelated files, then revoke during transfer | Only selected verified files appear. No bucket mount or inherited access. Revocation stops transfer | FR-1 |
| AC-2 | Produce XLSX from CSV, exercise Word, slides and PDF with CJK text, submit a malformed variant | Workbook total equals 25, other files render legibly and invalid output has no public reference | FR-2 |
| AC-3 | Destroy original instance, add a chart in a fresh one, then request V1 as another user | V1 hash unchanged, V2 contains the chart, cross-user read denied and retry publishes once | FR-3 |
