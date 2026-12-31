# NexusDesk sandbox architecture

[简体中文](sandbox-architecture.md) · **English**

> Status · Proposed design, no implementation, deployment or acceptance  
> Created · 2026-12-19  
> Basis · [Modules](../overview.en.md), [agent execution](../agent-execution-platform-v2.en.md), [authorization](../authorization/authorization-architecture.en.md) and [phased requirements](../../requirement/sandbox/README.md)  
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.  
> Revised · 2026-12-19 · Make database-only ReAct replay a mandatory acceptance condition.

> Revised · 2026-12-19 · Addressed the [team review](sandbox-architecture-review.md) on lifecycle recovery, deadlines, environment evidence and simulation tripwires. Thresholds below are pilot proposals.

[Jump to section 9 · Run details and durable ReAct replay](#9-run-details-and-durable-react-replay)

## 1. Decisions

NexusDesk will use **OpenSandbox** as the sole initial backend. Each reviewed Python Skill runs in a fresh, short-lived instance through the official asynchronous Python SDK. NexusDesk decides who may run each version, what data it receives and whether to deliver the result. OpenSandbox owns isolation, file transfer, command execution and destruction.

Business rehearsals reuse evaluation's `MockTools`. For example, a script can compute 2500 cents for two items priced at 1250 cents each. A simulated refund displays a proposed payment of 2500 cents without contacting a payment system. Script output never grants refund authority.

| Decision | Rationale and boundary |
|---|---|
| One backend per deployment | Build on Docker operations. No custom runner, scheduler, container manager or cleanup service. |
| Test the Skill before authorizing a named agent tool | Verify execution of a specific package, then grant an agent access to its published version. Declarative Skills retain their current behavior. |
| Preserve a future CubeSandbox integration | Isolate SDK differences behind an application interface. No Cube SDK, duplicate dispatch or automatic failover in the pilot. |
| Separate simulation from live preview | Preview uses real sessions, queues and ledgers. Simulation uses synthetic data, memory-only context and mock tools. |

The pilot excludes arbitrary shell access, model-generated code, dynamic dependency installation, persistent cross-job workspaces and untrusted multi-tenant execution. Existing read-only Codex CLI sessions and package staging remain separate. A future migration needs its own credential, network and session recovery design.

## 2. Components and trust boundaries

```mermaid
flowchart TB
    subgraph ND["NexusDesk"]
        A["Skill test"] --> P["Identity, resource grants and version checks"]
        B["Authorized ReAct tool"] --> P
        P --> S["SandboxService"]
        S --> I["SandboxBackend"]
        I --> O["OpenSandboxAdapter"]
        S --> R["Execution records, private steps and audit"]
        T["Application simulation"] --> M["Scoped ReAct context"]
        M --> F["MockTools and synthetic data"]
        M -.-> G["Explicitly authorized Model Gateway"]
        M --> R
    end
    subgraph OS["Isolated OpenSandbox deployment"]
        C["Lifecycle service"] --> W["Single-use instance"]
        D["Protected execution endpoint"] --> W
        N["Egress and resource controls"] --> W
    end
    O --> C
    O --> D
```

The browser and model see business parameters and NexusDesk request IDs. Only the backend adapter holds SDK connection details. Restrict access to both management and execution endpoints. Keep them private. Never pass the Docker socket, host directories, database connections, object store credentials, model keys or SDK management tokens into a workload.

| Module | Responsibility |
|---|---|
| [Skill library](../../../backend/src/agent_platform/business_capabilities/skill_library/) | Resolve a draft or release and validate inputs, outputs, digest, entrypoint and ownership. Preserve definition testing and release evidence. |
| [Composition](../../../backend/src/agent_platform/applications/platform_runtime/platform_services.py) | Inject the same execution interface into the library and agent tool. Keep tool registration and authorization in [PlatformTools](../../../backend/src/agent_platform/core_platform/platform_services/integrations/business_tools/platform_tools.py). |
| Proposed SandboxService | Own application idempotency, authorization checks, deadlines, delivery and audit. Delegate container operations. |
| Proposed `core_platform/platform_services/integrations/sandbox/` | Define the `SandboxBackend` contract and OpenSandbox adapter. Normalize timeouts, errors, results and cleanup state. |
| [Existing RuntimeHost](../../../backend/src/agent_platform/core_platform/agent_execution/host/) | Continue supervising existing trusted processes. Remote tasks have no local child. Never duplicate a launch or fall back to local execution. |

## 3. Interface and execution flow

Add `POST /skills/{skill_key}/sandbox-runs` with status and cancellation keyed by request ID under the same resource. Resolve tenant, business, workspace and actor from authenticated context. Accept only a request ID, expected draft revision, package digest and business input. Authorize every read and cancellation. Reject caller-supplied upstream IDs.

### Two callers, one execution contract (P1-2)

- **Asynchronous Skill test.** After authorization, deduplication and capacity reservation, return `202 Accepted` with a request ID and status URL. Poll `GET /skills/{skill_key}/sandbox-runs/{request_id}` and request cancellation with `DELETE` on that resource. Keep audit records. Run asynchronously within the application process independently of the browser connection. After process loss, reconcile and clean up without replay. Polls expose only a redacted summary and cleanup state.
- **Synchronous ReAct tool.** Bound validation, creation, transfer, execution, destruction and verification together by the shorter of the tool policy limit and remaining parent run budget. Reserve cleanup time. Refuse to start when insufficient time remains. The 30-second command cap never renews the budget for each step. Drop late results and handle unresolved cleanup under section 4.
- **Image contract.** The initial `python-offline-v1` supports only the Python standard library, with no third-party application packages. Maintain the exact interpreter version, dependency manifest and image digest. Patches get new digests, fixture regression and a rollback pin. New dependencies or breaking changes require a new logical version and fresh grants. Pin the resolved digest per job. Forbid runtime installs.

| Internal operation | Input | Result |
|---|---|---|
| `execute` | Request ID, logical profile, verified files and input, deadline and handle persistence callback | Bounded result, stable error category and cleanup state |
| `cancel` | Authorized server-resolved reference | Terminated or unknown |
| `inspect` | Original deployment with instance reference or precommitted correlation ID | Active, absent or unknown |

```mermaid
sequenceDiagram
    participant U as Skill test or authorized tool
    participant S as SandboxService
    participant A as OpenSandboxAdapter
    participant O as OpenSandbox
    U->>S: Request ID, expected version and input
    S->>S: Check grants, duplicates, package and policy
    opt Skill test accepted
        S-->>U: 202 and status URL
    end
    S->>A: execute
    A->>O: Create with limits, network policy and TTL
    O-->>A: Instance reference
    A->>S: Store reference and recheck cancellation
    alt Still authorized and active
        A->>O: Write files and run fixed command
        O-->>A: Bounded result or error
    else Revoked or cancelled
        A->>A: Skip execution
    end
    A->>O: Destroy and verify absence
    A-->>S: Outcome and cleanup state
    S->>S: Validate, reauthorize and finalize
    alt Skill test
        U->>S: Poll status
        S-->>U: Redacted summary and cleanup state
    else ReAct tool
        S-->>U: Result or error within remaining budget
    end
```

1. **Determine eligibility.** A draft test requires `skill.test`, resource access and a reviewed digest. An agent needs current run identity, tool permission and pinned agent and Skill versions. Intersect permissions. Derive executability from files. Risk labels never waive isolation.
2. **Verify the package.** Fetch from the scoped Skill store. Check bucket, key, size and digest. Reuse [import checks](../../../backend/src/agent_platform/business_capabilities/skill_library/importing.py) to reject links, traversal, excessive expansion and unapproved entrypoints. Allow only `scripts/main.py` initially.
3. **Run a fixed task.** Resolve `python-offline-v1` to a pinned image digest. Use file APIs for code and JSON input. Never interpolate user text into a command. Recheck policy, authorization, version and cancellation before execution. If any prerequisite fails, stop and clean up any created instance.
4. **Deliver the result.** Verify the JSON schema, size and current authorization. Discard late results after parent cancellation, ownership changes or revocation. Separate package evidence from `skill_test_runs`. Publication still requires definition tests.

## 4. State, idempotency and recovery

The compatibility pilot needs no schema change. Product integration proposes an Alembic migration for `sandbox_jobs`. Select its revision against the actual head during implementation. Preserve scope, actor, origin, request ID, input fingerprint, versions and digests, logical profile, backend, deployment, private reference, optional parent run, timing, result category and cleanup status. Exclude raw inputs, outputs, files, keys and SDK exception text.

Enforce uniqueness by scope, actor, origin and request ID. Return the existing status for identical requests and conflict for changed content under the same key. Release database transactions before remote operations. Use conditional updates and allow a single terminal decision.

| Event | Handling |
|---|---|
| Invalid input or unavailable backend | Reject or report an explicit error. Never run locally or select another backend. |
| Cancellation during creation | Persist intent first. Skip execution and destroy once the handle arrives. |
| Deadline, stream overflow or parent cancellation | Request termination and destruction, ignoring late results. Finite TTL covers client loss. |

### Unknown creation outcome (P0-1)

Commit intent, a unique random `correlation_id`, deployment, deadline and capacity reservation together before dispatch. Include the ID in upstream metadata. Prevent SDK, proxy and application retries of creation. Handle a lost response as `create_unknown`, outside the normal sequence. The same request ID returns its existing status only.

The OpenSandbox 1.3.1 [lifecycle specification](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/specs/sandbox-lifecycle.yml) and [Python filter model](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/sdks/sandbox/python/src/opensandbox/models/sandboxes.py) declare metadata filtering. Use `SandboxManager.list_sandbox_infos` with `SandboxFilter(metadata=...)` on the original deployment across all pages and states. Bind and clean up only one exact, ownership-verified match. Never replay code. Alert on ambiguous matches and never delete by guesswork.

If filtering is unavailable, lookup fails or an early query is empty, retain the slot until the latest possible creation time plus TTL and margin (initially 90 + 15 seconds). Then verify through authoritative inventory or proof that an exclusive deployment has no active instances. Escalate if the upper bound or absence cannot be established. Time alone never proves cleanup. New work after recovery needs a new request ID.

### Uncertain cleanup and automatic recovery (P0-2)

- On unconfirmed destruction, mark only the job `cleanup_unknown` and alert. Retry read-only verification at most three times after 1, 2 and 4 seconds within the remaining deadline. Terminate only a verified owned instance. Count one failure per exhausted round.
- Count consecutive failed rounds by tenant, business, workspace, Skill and deployment. Pause new calls to that Skill only after three failed rounds at least 10 seconds apart. Other scopes remain subject to capacity. With one pilot slot, an unknown instance can temporarily exhaust capacity independently of the circuit breaker.
- Status, cancellation and pre-admission checks trigger one mutually exclusive due recheck without a cleanup daemon. Release a known instance's slot on verified absence. After a pause, automatically reopen when TTL plus margin has elapsed and all affected instances are confirmed absent. Escalate unresolved cases and retain isolation. Later cleanup cannot promote a failed job to success.

Execution and cleanup are separate outcomes. Success requires valid output, current authorization and verified cleanup. The [Python SDK](https://open-sandbox.ai/sdks/python) releases client connections on `close()`. Explicitly call `destroy()` in the cleanup path.

## 5. Business simulation

Add `POST /service-apps/{key}/simulations` beside [application preview](../../../backend/src/agent_platform/business_capabilities/customer_service/service_apps/service.py). Reuse read-only snapshot resolution, the dependency injection pattern in [RuntimeFactory](../../../backend/src/agent_platform/applications/platform_runtime/runtime_factory.py) and [MockTools](../../../backend/src/agent_platform/business_capabilities/evaluation/service.py) argument validation. Narrow tool schemas to the current application, agent version and actor permissions.

| Entry | Model | Data and effects |
|---|---|---|
| Offline rehearsal, default | Fixed scenario and scripted responses | Synthetic reads, proposed writes and handoffs. No external model request. |
| Gateway rehearsal | Explicitly selected, authorized Model Gateway profile | Reviewed instructions and synthetic data only. Disclose external transmission and cost before dispatch. Preserve normal usage records. |
| Existing live preview | Existing model | Real debug sessions and existing write rules. Never a simulation fallback. |

Use a single turn, empty history and isolated in-memory context. Exclude live tools, customer memory, knowledge retrieval, queues, notifications and ticket writes. Missing fixtures block the operation. Describe proposed writes without issuing confirmation credentials. Retain only redacted audit metadata, isolated simulation steps and permitted usage and discard stale responses after mode or scope changes. Mock calculations initially. Any future real calculation must use the same OpenSandbox interface with synthetic data.

### Mandatory zero-effect tripwires (P1-3)

Instrument from before snapshot resolution through completion of asynchronous tasks. Fail on any live session, tool or built-in handler, HTTP connector, memory, retrieval, queue, EventBus, persistent checkpoint or OpenSandbox call. Require zero write attempts and zero committed changes to business tables, session history, operation ledgers, queues, outbox and checkpoints. Allow necessary read-only configuration and authorization lookups, redacted audit, redacted step writes for this simulation only, and explicit gateway-mode model calls and accounting. Require evidence for success, denial, error and timeout.

## 6. Deployment, security and operations

Start with an [OpenSandbox Docker pilot](https://open-sandbox.ai/getting-started/) in an isolated environment. Preserve the retained Quickstart project, ports and volumes. Prefer a dedicated Linux execution host in production. Restrict application access to management and execution endpoints. The current shared production host has limited headroom and no exposed KVM device. Keep untrusted workloads off it.

| Pilot parameter | Proposed initial value |
|---|---|
| Concurrency and compute | One active job, 0.5 CPU and 256 MiB memory |
| Deadlines | Earliest of 30 seconds, Skill limit and remaining parent budget. Remote TTL of 90 seconds. |
| Data and processes | Up to 64 KiB per output stream, subject to tighter Skill limits. Verify bounds on scratch space, process count and upstream logs. |
| Network | Explicit default deny and empty allowlist on every creation with `dns+nft`. Verify DNS and direct-IP denial independently. |
| Workload | Non-root user, reduced privileges, pinned image, isolated scratch space, no dynamic downloads or cross-job reuse. |

Verify all controls on a real instance. Refuse execution if required controls are missing. See [network security](https://open-sandbox.ai/guides/network-security) and the [runtime compatibility matrix](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/guides/secure-container.md). Standard Docker shares a host kernel. Evaluate Kata for guest kernel isolation. The built-in egress sidecar currently excludes gVisor.

**Acceptance environment (P1-1).** Use macOS Docker Desktop for SDK, file and endpoint checks only. Require a dedicated Linux Docker node to prove active `dns+nft`, domain and direct-IP denial, endpoint protection, limits and destruction. Never downgrade to DNS only. Upstream lists Kata sidecar support. Repeat those checks on the target Kata runtime before adopting it. Keep untrusted multi-tenant execution disabled without verification and separate approval.

Settings describe provider choice, endpoint, credential references, scope and limits. Use environment files or a secret service for keys. Follow the [platform settings rules](../overview.en.md). Never add a switch that disables a baseline capability. Deny requests lacking explicit authorization. Preserve `execution_sandbox_provider` for its existing purpose and keep untrusted execution disabled.

## 7. CubeSandbox compatibility

Preserve Skill, agent and frontend contracts. OpenSandbox and the [CubeSandbox Python SDK](https://github.com/TencentCloud/CubeSandbox/blob/master/sdk/python/README.md) have different lifecycle, network and cleanup semantics. Changing a URL alone cannot migrate the service.

| Contract | OpenSandbox initially | Future CubeSandbox |
|---|---|---|
| Profile | Logical name resolves to pinned image | Same name resolves to approved template |
| Execution and cleanup | Official SDK files, commands, destruction and TTL | Adapt paths, timeout units, termination and expiry. Verify equivalent outcomes. |
| Data portability | No retained state across instances | No assumed portability of snapshots, live sessions or credentials |

Qualify on a compatible host with identical file, result, isolation, cancellation, cleanup and tenant tests. Stop new dispatches, verify removal on the old deployment, then release the new adapter and select the backend. Apply the same drain procedure on rollback. Resolve an old ID only against its original deployment.

## 8. Delivery and acceptance

1. **Compatibility.** On dedicated Linux, drop a successful creation response and use the official SDK to verify correlation lookup, TTL and independent inspection without filtering, and no cross-tenant deletion. Verify section 6 controls. Measure end-to-end P95 per fresh instance from creation through write, run, destruction and verified absence. Separate image cache hits, pulls, failures and timeouts. Calibrate the 30-second command cap, 90-second TTL and ReAct budget without a fixed performance threshold. If time is insufficient, retain asynchronous tests and assess tool budget adjustments first. Any future workspace reuse needs separate state reset and isolation review. No reuse in the pilot.

2. **Execution isolation.** Test packages before exposing a pinned agent tool. After integration inject creation and destruction failures to validate deduplication, capacity reservation, automatic reopening and both caller deadlines. See the [design](../../requirement/sandbox/phase-1-execution-isolation/03-technical-design.md) and [acceptance plan](../../requirement/sandbox/phase-1-execution-isolation/05-acceptance-plan.md).
3. **Business simulation.** Verify mock tools, model accounting and zero production business writes. See the [design](../../requirement/sandbox/phase-2-business-simulation/03-technical-design.md) and [acceptance plan](../../requirement/sandbox/phase-2-business-simulation/05-acceptance-plan.md).
4. **Production and rollback.** Fixture acceptance applies only to the tested scope. Untrusted multi-tenant execution requires independent security and operations approval bound to version, tenants, batch, evidence and revocation criteria. Revoke grants, drain instances, retain audit and roll back the application release. Never use local execution to mask failure.

## 9. Run details and durable ReAct replay

### 9.1 Coverage and existing surfaces

Opening a Run live, reconnecting and reopening it later must answer the same questions. How many model rounds ran, which tools were requested and authorized, where did the sandbox spend time or fail, which results reached the next round, and why did the run end? **Replay reads the database without invoking a model, tool or sandbox.**

ReAct stays in NexusDesk during the pilot. The sandbox performs only the tool computation. The platform observes calls at their boundaries. Workloads need no database, telemetry service or network credentials. Preserve the [Run Inspector contract](../../requirement/run-inspector/phase-1-detail/02-requirements.md) and [platform observability boundaries](../ai-assistant/platform-observability-v2.en.md).

| Evidence | Current behavior | Compatibility requirement |
|---|---|---|
| [RuntimeEngine](../../../backend/src/agent_platform/core_platform/agent_runtime/engine.py) and [Worker](../../../backend/src/agent_platform/core_platform/agent_runtime/worker.py) | Emit model and tool boundaries. Tools can run concurrently. Streaming deltas reach connected clients only. | Preserve event names, payload contracts, cursors and terminal states. Record routing, feedback and exceptional exits durably. |
| [Repository](../../../backend/src/agent_platform/core_platform/agent_runtime/repository.py) | Database-owned event sequences and owner and lease checks. | Preserve deduplication and fencing. Private diagnostics must never add public SSE, business Outbox or notification messages. |
| [Detail query](../../../backend/src/agent_platform/core_platform/platform_services/observability/service.py) and [RunOverview](../../../frontend/src/shared/components/RunOverview.tsx) | The timeline returns the latest 200 metadata records. Separate queries load model calls, tools and usage. | Retain the detail contract and three tabs. Add cursor-based access to full steps. |
| [Trace and useRunStream](../../../frontend/src/shared/components/ui.tsx) | Live deltas and durable round boundaries both drive the display. | Load persistent steps first. Use live events to signal refresh or show transient text. Historical replay requires no browser memory. |

### 9.2 Recorded boundaries

Record each timed action's start and completion, failure, denial, cancellation, timeout or uncertain outcome. Record routing and causal links when they occur. Reference existing facts by sequence without double counting.

| Level | Required evidence | Correlation |
|---|---|---|
| Run | Queue, start, terminal outcome, cancellation, round or tool limit, error code | `run_id`, `trace_id`, `lease_epoch` |
| Model round | `model.started`, `model.completed` or failure, first token, usage, requested count, tool or final-answer route | `round`, `gateway_call_id`, `model_seq` |
| Tool branch | Requested order, authorization, validation, actual invocation, status, result length and version | `call_id`, `operation_id`, `tool_index` |
| Sandbox job | Admission, package checks, capacity, creation, file write, execution, output validation, destruction, verification, lookup and recovery | `job_id`, logical profile, reviewed revision, elapsed time, byte counts, limits and available measured usage |
| Observation and next round | Results included in tool messages, insertion order, references actually received by the next model round and omission or interruption reason | `observation_id`, `parent_step_id`, `consumed_by_round` |

Assign a platform step ID before starting each parallel task and pass it explicitly to that branch. Scope the model's `call_id` to its round and keep it distinct from the platform ledger's `operation_id`. Insert results in request order even when identical tools complete in reverse order. Mark an observation consumed only when its message reaches the next model request. Show denied, unstarted, failed and cancelled branches. A request alone proves no execution.

**Illustrative two-round fixture with two parallel tools in round one.** Timings and outcomes below are synthetic.

```text
Run R1  Completed · 2 rounds · 2 tool calls · 1 sandbox
├─ Round 1  Model requests two tools
│  ├─ #1  Order lookup → allowed → success → observation O1 (finishes last)
│  ├─ #2  Calculation → allowed → Skill v3 → job J1
│  │  ├─ Verify package → create 320 ms → write 25 ms → run 80 ms
│  │  └─ Validate output → destroy 40 ms → confirm absence → O2 (finishes first)
│  └─ Insert O1, O2 in order
└─ Round 2  Receive O1, O2 → no tool request → final reply → Run completed
```

Function calls inside the sandbox process are opaque. A reviewed script may include bounded, preregistered progress codes and relative durations in a fixed JSON result envelope. Validate count, order and types. Label these records as script-reported, separate from platform observations. They cannot establish authorization, success or cleanup. Mark missing internal records unknown after a crash. Moving an entire agent into a sandbox requires verified native event export, sequence deduplication, reconnect recovery and gap indicators before claiming equivalent coverage.

### 9.3 Persistence and consistency

- **Sources of truth.** `runtime_events` owns lifecycle, model and tool events. Use `runtime_usage_ledger` for usage, `gateway_calls` and `tool_calls` for call records and `sandbox_jobs` for current job state. A shared Alembic migration proposes private `execution_steps` for structured steps, event pointers and missing causal links. No new middleware.
- **Origins.** `live_run` uses the Run ID, `skill_test` the standalone request ID and `simulation` the simulation ID. Share a read model while isolating origin, tenant, business, workspace, resource and actor. Simulations write only redacted diagnostics, audit and authorized usage. They create no live session, runtime run, job or tool ledger. Standalone tests without a model show job stages without synthetic rounds.
- **Writes.** Allocate increasing `step_seq` per origin object. Redeliveries reuse stable IDs. Actual retries increment `attempt`. Commit existing events and their private pointers together. Commit job state and stage records together. Persist intent before each external call and completion afterwards. Never hold a lock across network I/O. Never sample steps or depend on browser reporting.
- **Failures.** Refuse new controlled calls if their start cannot be recorded. A failed result write must not replay an external action. Prioritize cleanup and report incomplete coverage. Mark open steps interrupted or unknown after crashes. Reject stale run leases. After termination only the original job may append attributed cleanup evidence without changing the Run outcome, duration or SSE cursor.
- **Privacy.** Allowlist structured fields, safe outcome categories, lengths and error codes. Exclude private model reasoning, raw prompts, token deltas, raw tool arguments, files, output streams, secrets and upstream handles. Suppress sandbox arguments before the engine emits `tool.started`. Truncating text cannot redact it. Cap retention at the scoped execution-event window. Mark missing or expired evidence explicitly.

### 9.4 Enhance the existing Run Inspector

Keep `GET /observability/runs/{rid}/detail` and add read-only `GET /observability/runs/{rid}/steps?after=0&limit=100`. Return `items`, `next_after`, `has_more`, `watermark`, `coverage` and gap reasons. Pin a high-water mark for the initial page series, then catch up incrementally. Check observability permission, scope and run ownership on every page. Authorize tests and simulations through their respective resources. Do not accept arbitrary origin IDs.

1. **Timeline.** Keep total, queue, execution, first-token and token metrics. Expand model, parallel tools, sandbox stages and feedback by round. Jump from a failure to its round. Load beyond 200 rows. Merge refreshes, reconnects and duplicates by step sequence.
2. **Models and tools.** Link gateway, operation and sandbox records. Distinguish calls from stages and elapsed wall time from cumulative parallel work. Tool duration already includes sandbox time. Prefer terminal usage. Sum rounds only with complete coverage. Show unknown for missing measurements.
3. **Configuration.** Separate configured Skills from observed versions, profiles and limits. Keep legacy and Codex timelines when step coverage is absent or expired. Label coverage honestly and never infer missing history. Reuse the component with prominent origin labels for tests and simulations.

### 9.5 Acceptance

**Mandatory acceptance condition (AC-6 / C5). After closing the browser, reconstruct the entire observable ReAct loop from PostgreSQL alone.** This applies to complete runs produced by the new version within retention. Missing required steps or causal links fail the check even when the UI opens and discloses the gap.

1. **Isolate replay.** Record the expected calls and outcomes for the section 9.2 fixture. Close the original browser. In a fresh, cache-free session with a new reader process, open Run Inspector as an authorized user with only the Run ID. Disable SSE and external execution dependencies. Keep expected records exclusively in the test harness for comparison.
2. **Verify the path.** Recover two model rounds, two parallel tool calls, all stages and cleanup of one sandbox. Tools finish O2 then O1. Feedback is inserted O1 then O2. Round two consumes both observations. Terminal state, durations and token usage match the original execution.
3. **Prove zero re-execution.** Retain a redacted step comparison, database assertions and call counters. Replay adds zero model, tool or sandbox calls and zero billable usage. Attach evidence to [P1-IT-09 through P1-IT-11](../../requirement/sandbox/phase-1-execution-isolation/04-test-plan.md) and [C5](../../requirement/sandbox/phase-1-execution-isolation/05-acceptance-plan.md).

Verify exceptional and legacy cases separately. Disclose coverage for legacy, expired or interrupted records without inventing steps. Cover reverse completion, repeated call IDs across rounds, denial, timeout, lease turnover, post-cancel cleanup, client death, storage failure, duplicate delivery, more than 200 steps, retention gaps and unauthorized access. Verify existing API behavior, SSE ordering, usage, invocation counts and business effects. Full compatibility remains a design target pending evidence.
