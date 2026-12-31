# Sandbox v2 · Phase 1 · Deploy the service and pin the images — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 2.1, 3 · [Roadmap](../README.md)

## Problem

Neither launcher provisions a Codex-ready OpenSandbox service. The root Dockerfile bundles the CLI.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Bundled — Each installation keeps its own server identity, keys and state across reruns |
| G-2 | External — Successful verification changes no resources and bad credentials block only sandbox readiness |
| G-3 | Release images — Preparing changes to ready only after validation. Health alone grants no execution |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Version manifest, deployment inventory and separate health indicators | No v2 evidence for this scope | Provision the same verified service for Quickstart and production without coupling its lifecycle to app upgrades. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 0](../phase-0-protocol-qualification/05-acceptance-plan.md).
- Deliverable: Version manifest, deployment inventory and separate health indicators.
- Outside this phase: Production execution grants and prewarmed instances.
- Main risk control: Compare networks, volumes, service IDs and credentials across projects. No management socket in app, Worker or task containers.
- Schedule after dependency review. No timing estimate is a release condition.
