# Sandbox v2 · Phase 3 · Mediate inference and external actions — Goals

> Proposed · 2026-12-27 · P0 · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Problem

ModelGateway resolves an outbound provider for the CLI and WorkspaceBridge listens on loopback. A remote sandbox cannot inherit either trust relationship.

## Business goals

| ID | Outcome |
| --- | --- |
| G-1 | Inference — Only the allowed request reaches the provider and usage is attributed to the correct Run |
| G-2 | Tool decisions — One effect, one durable receipt and a fresh approval required for changed parameters |
| G-3 | Revocation — No subsequent authorized call, direct management access or late publication |

## Success measure

| Measure | Starting point | Target |
| --- | --- | --- |
| Scoped provider usage and independently authorized MCP receipts | No v2 evidence for this scope | Keep durable secrets off the workload and retain control over every external effect. Use AC-1 through AC-3. |

## Scope and constraints

- Entry: [Phase 2](../phase-2-ownership-recovery/05-acceptance-plan.md).
- Deliverable: Scoped provider usage and independently authorized MCP receipts.
- Outside this phase: Arbitrary upstream forwarding, public management endpoints and unrestricted browsing.
- Main risk control: Inspect requests, logs, artifacts and child environments. No upstream or management key appears. Simulation and replay issue zero live operations.
- Schedule after dependency review. No timing estimate is a release condition.
