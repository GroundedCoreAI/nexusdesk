# Phase 0 · OpenSandbox compatibility goals

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [Architecture §§4, 6, 8](../../../architecture/sandbox/sandbox-architecture.en.md#8-delivery-and-acceptance), [signed review](../../../architecture/sandbox/sandbox-architecture-review.md) P0-1, P1-1 and P1-2
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## Problems

A successful SDK command proves little about enforceable limits, blocked egress or the fate of a container whose creation response was lost. The existing trusted Host cannot supply those guarantees. Resolve these questions before binding an external execution service to a Skill.

## Business goals

| ID | Outcome | Consumer |
|---|---|---|
| G1 | Identify one repeatable, private Linux configuration for a reviewed offline Python calculation. | Skill integration |
| G2 | Establish what the platform can prove after timeout, cancellation, lost response and client death. | Admission and recovery |
| G3 | Hand off a reproducible decision with safe defaults and a deadline recommendation. | ReAct tool and release owners |

## Success indicators

| Goal | Baseline | Target |
|---|---|---|
| G1 | Candidate versions, no measured enforcement | Pinned combination, correct synthetic result and Linux evidence for each required control |
| G2 | Metadata filter declared, deployment behavior unknown | One create, no replay or foreign deletion, authoritative reconciliation even when lookup is unavailable |
| G3 | Provisional limits | A documented decision for each control and explicit restrictions on reuse of evidence |

## Scope

Use only the official SDK or CLI and controlled test fixtures. Cover the service and execution endpoints, resource and network enforcement, cleanup and configuration rollback. Exclude application changes, schema changes, live agents, customer data, real business tools, production routing and a CubeSandbox installation.

## Risks and constraints

A shared kernel limits the decision to reviewed fixtures. An unreachable control target can look like successful egress denial. A filtered empty list can hide a late create. Preserve uncertainty in both cases. Timing observations guide capacity planning and carry no pass threshold.
