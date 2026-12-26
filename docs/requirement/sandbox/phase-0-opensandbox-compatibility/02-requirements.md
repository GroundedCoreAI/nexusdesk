# Phase 0 · OpenSandbox compatibility requirements

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [G1–G3](01-business-goals.md), [architecture §8](../../../architecture/sandbox/sandbox-architecture.en.md#8-delivery-and-acceptance)
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## User stories

| ID | Need | Goal |
|---|---|---|
| US-1 | As the integrator I need to know which exact SDK and server configuration can run a reviewed package safely. | G1 |
| US-2 | As an operator I need proof that an ambiguous request cannot cause a duplicate execution or deletion of another job. | G2 |
| US-3 | As the tool owner I need the tested configuration, exclusions and timing observations before proposing a synchronous budget. | G3 |

## Functional requirements

### FR-1 · Private fixture execution (US-1)

| Item | Contract |
|---|---|
| Trigger | Qualify a candidate build on dedicated Linux. |
| Input | Version and digest inventory, private authenticated endpoints, reviewed standard-library fixture and two items at 1250 cents. |
| Execution | Use one fresh instance, write verified files and bounded JSON, run the fixed entrypoint, validate output, destroy and inspect. |
| Output | 2500 cents, component manifest and evidence of effective identity, limits, network and filesystem policy. |
| Failure | Stop qualification on missing controls or unexpected access. Always account for created instances. |

### FR-2 · Recovery under uncertainty (US-2)

| Item | Contract |
|---|---|
| Trigger | Interrupt a successful create, execution, client or teardown. |
| Input | Fresh opaque correlation ID, original deployment, acceptance time bound, TTL and controlled foreign sentinel. |
| Execution | Count mutations. Exercise paginated metadata inspection and independent inventory with filtering disabled. Check cancellation, deadline and expiry. |
| Output | Per-case ownership, observed state, proof of absence and outstanding uncertainty. |
| Failure | Never reissue create or run. Retain the reservation in the test scenario until absence is verified. Escalate unresolved inventory. |

### FR-3 · Qualification record (US-3)

| Item | Contract |
|---|---|
| Trigger | Finish a candidate run or encounter a blocker. |
| Input | Sanitized control results, failed cases and lifecycle timestamps. |
| Execution | Link evidence to the tested combination. Separate image pulls, cache hits, failures and timeouts. |
| Output | Eligible fixture scope, recovery method, provisional deadline advice and reasons to repeat qualification. |
| Failure | Mark unproven controls explicitly. Unavailable timing stays unmeasured. |

### FR-4 · Configuration and withdrawal (US-1, US-2)

| Control | Scope | Initial value | Rule |
|---|---|---|---|
| Endpoint and credential | Isolated test client | Unset | Require private TLS and secret injection. Remove access after testing. |
| Workload | Per create | No implicit image | Pin `python-offline-v1` by digest and explicitly deny all egress. |
| Limits | Test deployment | One slot, 0.5 CPU, 256 MiB, 30 s command, 90 s TTL, 15 s margin, 64 KiB per stream | Verify OS limits and bounded capture. No weaker retry. |
| Application grants | NexusDesk | None added | Keep production, Quickstart and trusted execution unchanged. |

## Nonfunctional requirements

Use synthetic inputs only. Store redacted assertions and opaque test references. Keep API keys, raw payloads, host details and upstream handles out of published evidence. Require reproducible functional controls on Linux. There is no latency, throughput, sample-size or CI gate.

## Acceptance criteria

| ID | Scenario | Expected |
|---|---|---|
| AC-1 | Run the fixed calculation and attempt prohibited access. | Correct result, authenticated endpoints, effective CPU, memory and PID limits, DNS and raw IP denial, no cross-job files or credentials. |
| AC-2 | Lose an acknowledgement, stop a client and cancel work. | Prove single creation, no duplicate execution, safe handling of ambiguity and eventual verified absence. |
| AC-3 | Hand the candidate to Phase 1 and withdraw test access. | Reproducible scope and restrictions, complete control evidence, no unexplained residual instances or application changes. |
