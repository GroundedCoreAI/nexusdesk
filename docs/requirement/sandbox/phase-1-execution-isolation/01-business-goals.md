# Phase 1 · Execution isolation goals

> Status · Phase 1A implemented locally. Phase 1B onward and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [Roadmap](../README.md), Skill object storage and an isolated OpenSandbox deployment<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align recovery and verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Define the shared store and the order of admission. See the [task breakdown](08-implementation-breakdown.md).
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## Problems

### Executable packages have no general offline test

The importer knows about scripts and entrypoints. SkillTestExecutor evaluates definitions. Authors need explicit evidence for the package digest they tested. An incidental script in a native package must never become an implicit permission to run it.

### Agent execution and business authority can be confused

An agent computing a refund needs a number. Giving the calculation access to the model key, order API or a shared workspace would grant unnecessary authority. The trusted local process provider cannot supply this isolation.

## Business goals

| ID | Outcome |
|---|---|
| G1 | Authors can verify a reviewed script and identify its exact inputs contract, version and outcome. |
| G2 | Operators can constrain a job, stop it and account for every residual resource. |
| G3 | An authorized ReAct agent can use a pinned calculation without gaining an arbitrary execution tool. |
| G4 | Operators can reconstruct every observable round and its sandbox work after disconnect. |

## Success measures

| Measure | Baseline | Target |
|---|---|---|
| Evidence for executed code | Definition tests and native staging are separate mechanisms | Every successful job identifies both package and workload image digests. |
| Unavailable isolation or revoked access | New route absent | Zero local starts, fallback calls or accepted stale results in denial tests. |
| Job residue | Unmeasured | Verified removal or a tracked unknown outcome. One transient failure must not suspend a workspace. |
| Historical reconstruction | Recent event metadata and live deltas | A fresh reader reconstructs every controlled round, branch, feedback link and cleanup from PostgreSQL alone without new usage. |

## Scope

Phase 1 delivers the shared diagnostic store first. [Phase 0](../phase-0-opensandbox-compatibility/05-acceptance-plan.md) qualifies the deployment before the Skill adapter and job migration. Prove a standalone test before granting a pinned ReAct tool.

Track cold lifecycle P95 for tool deadline calibration without a performance threshold.

Include asynchronous draft testing, synchronous agent calls, one standard-library Python entrypoint, structured input/output, read-only package files, bounded scratch space and server-owned audit metadata. Exclude arbitrary generated code, external downloads, persistent files, native extensions, shell commands and direct business tools.

## Risks and constraints

The standard Docker backend shares its host kernel. Use a dedicated host and reviewed fixtures for the pilot. A leaked control credential or unsupported hard limit closes admission. Keep existing definition testing, releases and trusted engine sessions compatible. Keep provider-specific resource names out of Skill versions so a future backend change needs no republishing.
