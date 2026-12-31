# Sandbox v2 · Phase 7 · Extend tools under scoped policies — Requirements

> Proposed · 2026-12-27 · P1 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 3, 5 · [Roadmap](../README.md)

**浏览器、研究与多媒体工具** · Research authorized pages and transform media without widening permissions.

## User stories

- **US-1** · As an analyst, I need traceable sources and screenshots from approved sites. (G-1)
- **US-2** · As an analyst, I want to extract text and convert media within my resource allowance. (G-2)
- **US-3** · As an analyst, I need a declared dependency for one task without changing another task’s tools. (G-3)

## Functional requirements

### FR-1 · Browser and research

授权搜索发现来源，浏览器按目标策略访问、截图并保留出处。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Use a synthetic dynamic page and capture a screenshot and sources, then encounter a denied redirect |
| Behavior | Start Chromium only when required. Authorize search, navigation, each redirect, download and private site independently. |
| Result | Approved page and source are traceable, denied destination receives no request |
| Failure | Deny unauthorized hosts, metadata and private destinations even after DNS changes. |

### FR-2 · Media

OCR 和媒体处理按需启用，产物经格式和资源校验。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Extract fixture text and convert a short clip, then cancel another transformation |
| Behavior | Load verified OCR and FFmpeg tools on demand under a bounded resource policy. Record tool versions. |
| Result | Known text and playable clip delivered, no partial file after cancellation |
| Failure | Stop excess work and withhold incomplete exports. |

### FR-3 · Dependencies

动态安装默认关闭，授权后只允许锁定依赖和任务私有目录。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Attempt an install with the flag off, authorize a pinned fixture, then create a fresh instance |
| Behavior | Check the published dependency lock and approved source before any install. Keep system packages in the build pipeline. |
| Result | Only the pinned fixture installs in scope, with no persistence or extra network grant |
| Failure | Reject unlocked packages, public fallback and writes outside the task. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment settings | AGENT_OPENSANDBOX_BROWSER_ENABLED = false, AGENT_OPENSANDBOX_PACKAGE_INSTALL_ENABLED = false |

Inspect DNS and egress receipts. Denied destinations have zero application requests. Offline calculations stay offline. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Use a synthetic dynamic page and capture a screenshot and sources, then encounter a denied redirect | Approved page and source are traceable, denied destination receives no request | FR-1 |
| AC-2 | Extract fixture text and convert a short clip, then cancel another transformation | Known text and playable clip delivered, no partial file after cancellation | FR-2 |
| AC-3 | Attempt an install with the flag off, authorize a pinned fixture, then create a fresh instance | Only the pinned fixture installs in scope, with no persistence or extra network grant | FR-3 |
