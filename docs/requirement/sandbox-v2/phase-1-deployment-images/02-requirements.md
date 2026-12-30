# Sandbox v2 · Phase 1 · Deploy the service and pin the images — Requirements

> Proposed · 2026-12-27 · P0 · [Goals](01-business-goals.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 2.1, 3 · [Roadmap](../README.md)

**独立部署与通用镜像** · Provision the same verified service for Quickstart and production without coupling its lifecycle to app upgrades.

## User stories

- **US-1** · As a deployment operator, I want one installation command that I can repeat without losing the running service. (G-1)
- **US-2** · As a deployment operator, I need to connect a dedicated host without giving the application control of its upgrades. (G-2)
- **US-3** · As a deployment operator, I need to know whether the execution nodes have all required images before users submit work. (G-3)

## Functional requirements

### FR-1 · Bundled

Quickstart 与单机生产自动部署独立服务，应用重复升级不重建它。

| Item | Contract |
| --- | --- |
| Source | US-1 / G-1 |
| Trigger and example | Run both launchers twice and perform an app-only update |
| Behavior | Launch a separate per-installation Compose project before app readiness. Preserve migration order and ports. |
| Result | Each installation keeps its own server identity, keys and state across reruns |
| Failure | Fail sandbox readiness with an explicit reason. Never disable authentication. |

### FR-2 · External

外部模式仅连接指定 HTTPS 端点，检查失败不自动另起服务。

| Item | Contract |
| --- | --- |
| Source | US-2 / G-2 |
| Trigger and example | Select an external endpoint and repeat with a wrong key |
| Behavior | Check TLS, authentication and compatibility read-only. Require authorization for a live probe. |
| Result | Successful verification changes no resources and bad credentials block only sandbox readiness |
| Failure | Reject bad certificates, wrong keys and unavailable endpoints without local substitution. |

### FR-3 · Release images

在执行节点预拉固定摘要镜像，分开报告服务、环境和授权状态。

| Item | Contract |
| --- | --- |
| Source | US-3 / G-3 |
| Trigger and example | Start with a missing helper, then prepare the complete set and run an authorized probe |
| Behavior | Build base, tool and pinned Codex layers. Publish final digest, SBOM and tool manifest after scans. Pre-pull on execution nodes, with external operators owning external caches. |
| Result | Preparing changes to ready only after validation. Health alone grants no execution |
| Failure | Missing or unqualified digests prevent admission. Never pull silently on the first user request. |

## Configuration and nonfunctional constraints

| Scope | Proposed control or default |
| --- | --- |
| Deployment | NEXUSDESK_OPENSANDBOX_MODE = bundled for Quickstart and single-host installs, external by explicit selection |

Compare networks, volumes, service IDs and credentials across projects. No management socket in app, Worker or task containers. Bound remote I/O by the execution deadline. Avoid sensitive payloads in diagnostics. No local execution fallback.

## Acceptance criteria

| ID | Scenario | Required outcome | Trace |
| --- | --- | --- | --- |
| AC-1 | Run both launchers twice and perform an app-only update | Each installation keeps its own server identity, keys and state across reruns | FR-1 |
| AC-2 | Select an external endpoint and repeat with a wrong key | Successful verification changes no resources and bad credentials block only sandbox readiness | FR-2 |
| AC-3 | Start with a missing helper, then prepare the complete set and run an authorized probe | Preparing changes to ready only after validation. Health alone grants no execution | FR-3 |
