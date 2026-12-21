# Phase 1 · Isolated execution design

> Status · Local execution and replay paths implemented. Linux qualification, integrated tests and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-6](02-requirements.md), checkout `618862e`, Alembic head `0112_roles_service_merge`<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align recovery and verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Resolve migration ownership, recovery claims and scoped step endpoints. See the [task breakdown](08-implementation-breakdown.md).
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

> Revised · 2026-12-20 · Docker compatibility for OpenSandbox 1.3.1

> Revised · 2026-12-21 · Server integration review

Human run lists, detail, steps and trace require the same owner and workspace. Do not infer ownership for service-token or historical runs. Machine callers retain their existing scoped access to ownerless runs.

## Docker execution boundary

Use the fixed `docker-server-proxy-v1` access profile. Docker rejects per-instance
`secure_access=True`. Request `False` explicitly and use the SDK server proxy for
execd and egress through the configured HTTPS origin. Reject foreign destinations.
Keep default-deny egress, image pins, single admission and recovery checks.
The profile changes the candidate fingerprint. Repeat qualification and include
`"access_profile": "docker-server-proxy-v1"` in each existing approval record
after review. No new environment variable or migration is needed.
See [Docker isolation checks](../../../../qa/opensandbox/README.md#docker-isolation-checks)
before enabling execution. Withdraw approvals to disable dispatch.

## Change map

The only sandbox product is [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox). Use the official [asynchronous Python SDK](https://open-sandbox.ai/sdks/python). Evaluate [release 1.3.1](https://github.com/opensandbox-group/OpenSandbox/releases/tag/release-1.3.1) as a candidate and pin tested compatible server, SDK, execd, egress and workload image versions. Do not build a NexusDesk runner, Docker controller, process registry, scheduler, cleanup daemon or second sandbox provider.

Backend paths below are relative to `backend/src/agent_platform/`.

| Layer | File | Integration only |
|---|---|---|
| Dependency | `backend/pyproject.toml`, `backend/uv.lock` | Pin the official opensandbox client after the pilot. |
| Settings | `core_platform/platform_services/platform_settings/settings.py`, `applications/platform_runtime/runtime_composition.py` | Inject private SDK configuration, approved image and existing application permissions. |
| Integration | Proposed `core_platform/platform_services/integrations/sandbox/{contracts,opensandbox_client,jobs,recovery}.py` and existing `applications/platform_runtime/platform_services.py` | Bind the OpenSandbox adapter once and inject the same execution interface into SkillLibraryService and the approved calculation tool. |
| Skill | `business_capabilities/skill_library/{routes,service,importing,models}.py` | Resolve scoped package, validate version, input and output, request execution and record evidence. |
| Tool | `applications/platform_runtime/runtime_factory.py`, `core_platform/platform_services/integrations/business_tools/platform_tools.py` | Route an approved pure calculation through existing handler and policy interfaces. |
| Private diagnostics | Proposed `core_platform/agent_runtime/execution_steps.py`, `backend/migrations/versions/0113_execution_steps.py` | Shared scoped stream storage and pagination for Run, Skill test and simulation origins. |
| Audit | Proposed `backend/migrations/versions/0114_sandbox_jobs.py` | Application request deduplication and scoped evidence only. Recheck head before implementation. |
| UI | `frontend/src/features/skills/{TestWorkbench,SkillPackageCard}.tsx`, `api.ts`, `contracts.ts`, `frontend/src/i18n/` | Separate script evidence from definition testing. Show cancel, outcome and cleanup state. |
| Operations | Upstream [server settings](https://github.com/opensandbox-group/OpenSandbox/blob/main/server/configuration.md) | Host the upstream service privately. Keep `deploy/quickstart/compose.yaml` and the trusted Host path unchanged. |

## Application interface

Keep the application interface small. The existing `core_platform/agent_execution/host/sandbox_provider.py` prepares reservations and process hooks for locally supervised processes. A remote SDK owns its instances and must not be routed through a second local spawn. Keep `execution_sandbox_provider` unchanged for existing trusted processes.

| Operation | Inputs | Output |
|---|---|---|
| `execute` | Internal request ID, approved logical profile, verified files, typed input, deadline and internal callback to persist the handle immediately after creation | Validated bounded result or stable failure category and cleanup state |
| `cancel` | Server-resolved handle from an authorized request | Termination outcome or explicitly unknown state |
| `inspect` | Original deployment and scoped handle or precommitted correlation ID | Active, absent or unknown. Correlation lookup stays private to the adapter |

The client cannot set a backend, URL, raw command or vendor sandbox ID. Map upstream errors into application categories such as unavailable, denied, deadline, output limit and cleanup unknown. Keep raw SDK exceptions private. A cancellation before the creation callback sets a cancellation intent. Check it again after saving the handle and before dispatching any code.

| Capability | OpenSandbox now | CubeSandbox later, unverified |
|---|---|---|
| `python-offline-v1` | Pinned image and policy via [OpenSandbox Python SDK](https://open-sandbox.ai/sdks/python) | Approved template and network restrictions via [Cube Python SDK](https://github.com/TencentCloud/CubeSandbox/blob/master/sdk/python/README.md) |
| Execution | SDK files and command operations with explicit deadline | Map template paths, file operations, command result and timeout units separately |
| End of life | Explicit destroy, finite TTL, inspect remote state | Verify termination, explicit positive TTL and actual absence on Cube infrastructure |
| Optional features | No persisted session, snapshot or clone requirement | No assumption of snapshot, credential or workspace portability |

For a future switch, qualify the new adapter on a compatible host, freeze new work, drain or verify removal of all old instances and then change the deployment selection. Never send an old instance ID to a new server. Recheck isolation and run the same synthetic package with matching business results before enabling traffic. Rollback follows the same drain procedure. Never install a second SDK or enable dual routing during the OpenSandbox pilot.

## Data model

No migration for the compatibility pilot. For product integration, keep a small application record keyed by tenant, business, workspace, actor and request UUID. Use proposed revision `0114_sandbox_jobs` after `0113_execution_steps`. Save origin, optional parent run, pinned Skill revision, definition and package digests, logical profile, resolved artifact identity (image digest initially), backend, deployment identifier, request fingerprint, nullable private instance ID, unique random correlation ID, create deadline, execution outcome, cancellation intent, cleanup status, next check, failed rounds and timestamps. Store only an allowlisted redacted result summary for polls. A unique constraint on tenant, business, workspace, actor, origin and request UUID prevents duplicate dispatch. Reject a changed payload with the same key. Never store raw files, input, output, tokens or command text.

This is a link to an upstream execution, with no work queue or host state. Migration `0059_execution_runtime_host.py` ties local processes to real runtime runs. Migration `0076_skill_library.py` ties definition tests to release evidence. Do not insert artificial rows in either path.

## Durable observation path (FR-6)

Phase 1 owns both migrations. Add `backend/migrations/versions/0113_execution_steps.py` after `0112_roles_service_merge`. Ship it with the writer and reader separately from the job migration. Phase 2 reuses these tables unchanged. Recheck the head and renumber both if necessary.

- `execution_step_streams` stores tenant, business, workspace, origin kind and UUID, resource, actor, schema version, last sequence, retention floor and coverage. Enforce scoped origin uniqueness. Bind test request IDs to the original actor and resource.
- `execution_steps` stores stream FK, sequence, stable delivery ID, step and parent IDs, kind, phase, attempt, optional round, order, event sequence, safe linkage, timestamps, monotonic duration and bounded typed facts. Use a primary key on stream and sequence, unique stream and delivery ID, and index stream, round and sequence. Reuse IDs on redelivery. Do not copy raw event payloads.
- Lock the owning run or job before the stream. Check owner and epoch, deduplicate and allocate sequence transactionally. Save event pointers in the original event transaction including lifecycle writes in `core_platform/agent_runtime/repository.py`. Save job transitions and steps atomically. No publication through Outbox. Delete with the origin, enforce scoped event retention and advance the floor on pruning. Keep records during app rollback.
- In `core_platform/agent_runtime/engine.py`, capture requested branches before task creation, route, dispatch, completion, insertion and actual next-round input references. Distinguish requested, denied, interrupted, delivered and consumed. Scope by run, lease epoch, round and tool index. Pass branch identity to PlatformTools and SandboxService. Link operation IDs at allocation including failures. Never match on name or time.
- Keep transient deltas unchanged. No private reasoning or token text in diagnostics. Suppress sandbox argument capture before event emission. Optional script progress uses a bounded allowlisted result envelope stripped before business output validation. Never trust guest events as platform facts. Reject new controlled calls if intent cannot be persisted. Preserve cleanup after lease loss only through the original job. Mark open steps incomplete on recovery.
- Extend `applications/platform_runtime/api/routes.py` with the steps route using the same ObservabilityRead, scope and owner checks as detail. Project safe fields via `core_platform/platform_services/observability/service.py`. Pin the initial watermark, reauthorize each page, mark gaps and expired or legacy coverage. Preserve detail, trace and SSE contracts.
- Extend `frontend/src/shared/components/RunOverview.tsx` and `frontend/src/shared/components/ui.tsx` with localized round groups and linked jobs. Match event pointers to avoid duplicate rows. Catch up on reconnect, refetch on termination and allow later cleanup refresh. Standalone test status links to a scoped steps resource without creating a Run.

## API contracts

Paths are relative to the platform API prefix. Resolve scope and actor from authenticated context. Keep upstream instance IDs, correlation IDs and SDK payloads private.

| Method and resource | Behavior |
|---|---|
| `POST /skills/{skill_key}/sandbox-runs` | Require `skill.test`, resource access and approval. Accept request ID, expected revision, package digest and typed input. Return 202 with the request ID and status Location after the reservation commits. |
| `GET /skills/{skill_key}/sandbox-runs/{request_id}` | Reauthorize current access and original actor. Return redacted status, cleanup state and step link. May claim one due recovery check as described below. Prevent response caching. |
| `DELETE /skills/{skill_key}/sandbox-runs/{request_id}` | Authorize as for status. Persist cancellation intent idempotently. Preserve evidence and unresolved reservations. |
| `GET /skills/{skill_key}/sandbox-runs/{request_id}/steps?after=0&limit=100` | Reauthorize against the original test and Skill on every page. Return only `skill_test` stages with no synthetic model rounds. |
| `GET /observability/runs/{rid}/steps?after=0&limit=100` | Require ObservabilityRead and the same scope and owner checks as Run detail. Read only `live_run` steps. |

All three step resources, including [simulation](../phase-2-business-simulation/03-technical-design.md#simulation-step-api), share the same envelope. Return `items`, `next_after`, `has_more`, `watermark`, `coverage` and gap reasons. Order by increasing `step_seq`. The first page pins the upper bound. Subsequent pages supply `after=next_after` and the same `watermark` within the authorized origin. Start a new series after the last observed sequence to catch up. Mark expired, legacy and incomplete coverage explicitly. A step read never schedules work, calls the provider, advances recovery or increments usage.

## Core flows

    Skill test or approved ReAct tool
      → NexusDesk scope, package and authorization checks
      → application execution interface → official OpenSandbox SDK → private OpenSandbox Server and execution endpoints
      → one expiring sandbox → bounded JSON → verification and audit

### 1. Qualify the deployment before SDK integration

Use the [Phase 0 evidence](../phase-0-opensandbox-compatibility/05-acceptance-plan.md) for the same candidate. The shared steps migration and reader may proceed independently.

Use the upstream CLI or SDK with a synthetic two-item order and a fixed image, outside the retained Quickstart project. Verify component architecture, server and execution endpoint reachability, access isolation, non-root identity, effective resource limits, DNS and direct-IP denial, output bounds, cancellation and expiry after client death. Check Docker Desktop routing separately from a dedicated Linux deployment. Use the upstream proxy configuration when bridge IPs are unreachable. Do not expose workload or management ports publicly.

Failure of an essential control blocks the pilot. Report the upstream limitation. Do not compensate with a custom runtime. macOS Docker Desktop proves SDK wiring and reachability only. Dedicated Linux acceptance must exercise effective dns+nft, domain and raw IP denial against controlled reachable targets, endpoint isolation, file and resource limits, termination and expiry. Capture configuration and network evidence. No DNS-only fallback. Before any Kata rollout repeat this suite on the actual guest and sidecar combination. No untrusted execution approval follows from Docker results.

Run fresh instances and record per-job monotonic timestamps from create through write, run, destroy and final inspection. Compute P95 on total elapsed values, never by adding stage percentiles. Include sample count, versions, cache-hit versus image-pull batches, failures and timeout counts separately. Use the distribution to adjust the command limit, TTL and tool budget. No performance pass threshold. No shared warm pool, fork or snapshot reuse across tenants.

### 2. Resolve exactly one authorized workload

For the proposed `POST /skills/{skill_key}/sandbox-runs`, require `skill.test`, current resource access and explicit scoped approval for the expected draft revision and digest. Scope status and cancellation by the same request UUID and current access. Use the existing Skill S3 profile, recomputed key, expected bucket, size, digest and `inspect_package_files`. Reject changed bytes, links, ambiguous paths, expansion beyond limits and unapproved entrypoints. Only a reviewed Python package with `scripts/main.py` and a bounded JSON schema is eligible initially.

For ReAct, expose a named calculation through an existing tool contribution. Bind a specific agent version to one published Skill version and digest. Recheck the run owner, grants and pin at dispatch and handoff. The model supplies typed business parameters only. Reject write and proposal handlers. Keep native ReAct package restrictions. Exclude unverified Codex package execution from the pilot. Existing trusted sessions stay separate. Never fall back to the local Host or Docker provider.

### 3. Caller deadlines and image lifecycle

- Draft tests reserve capacity and commit a scoped request before returning HTTP 202 with a Location ending in `/sandbox-runs/{request_id}`. GET polls and DELETE records cancellation, both with fresh access checks. A matching duplicate observes the original request even if capacity is exhausted. A mismatched fingerprint conflicts. Reject excess new work with 429 before remote creation.
- A bounded application task owns the in-memory input independently of the browser. No durable queue or automatic replay. A conditional transition from accepted to creating commits identity and deadline before network I/O. On process loss, expire an unclaimed intent without a launch. Treat a stale creating intent as unknown. Fence late callbacks against cancellation, expiry and terminal state. A late handle is cleanup-only.
- ReAct awaits the handler within `core_platform/tool_gateway/harness.py` and the enclosing `core_platform/agent_runtime/engine.py` deadline. Propagate the earlier absolute deadline. Before creation allow for setup and cleanup. Recompute the command allowance after file transfer as the minimum of 30 seconds, Skill limit and remaining budget minus cleanup reserve. Reject nonpositive allowance, never pass zero as an unlimited timeout. Bound SDK readiness, transport, command and rechecks by remaining time. Persist intent before any interruptible I/O so cancellation still permits later reconciliation.
- If measured cold overhead leaves no safe synchronous budget, keep draft tests available and review tool limits before granting agent access. Reuse would require a separate review of workspace confinement, state reset and revocation.
- `python-offline-v1` promises only the Python standard library. Record exact Python patch, OS and dependency inventory with the image digest. No pip installs. Check reviewed entrypoint dependencies against the manifest. Missing imports fail explicitly. Pin the digest per invocation. Promote patch digests only after fixture regression and retain rollback pins. Add dependencies or breaking changes only under a newly approved logical version.

### 4. Use the upstream lifecycle

1. Create one sandbox via `Sandbox.create` using server-controlled image digest, limits, short finite TTL, unique opaque correlation metadata and explicit deny-by-default policy. Stop if a required control cannot be confirmed.
2. Use the SDK files API for verified package files and a bounded input JSON document in a fresh workspace. No host paths, volumes, S3 URLs, model keys or business credentials. Never install user dependencies at runtime.
3. Use `sandbox.commands.run` with a fixed command and tighter of the Skill, parent and pilot deadlines. Do not interpolate user text. Validate the bounded result against the output schema. Discard stderr content. Treat returned text as untrusted data.
4. Call `sandbox.destroy()` in the cleanup path on every outcome, including cancellation. The [SDK documentation](https://open-sandbox.ai/sdks/python) distinguishes terminating the remote sandbox from merely closing the client. Use upstream TTL for client crashes. Never retry an ambiguous create automatically.
5. Verify absence and apply the following recovery policy. Only verified cleanup with a valid, still-authorized result can complete successfully.

### 5. Ambiguous outcomes and bounded recovery

P0-1. Use a fresh opaque correlation ID distinct from the public request ID. OpenSandbox 1.3.1 declares [metadata queries](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/specs/sandbox-lifecycle.yml) via [SandboxFilter](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/sdks/sandbox/python/src/opensandbox/models/sandboxes.py) and [SandboxManager](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.3.1/sdks/sandbox/python/src/opensandbox/manager.py). Test the actual release, account and endpoint. Disable mutating retries at client and proxy. Verify one upstream create on dropped response.

| Observation | Action |
|---|---|
| Missing create response or lost handle write | Record `create_unknown`, suppress success and keep the reservation. Search all pages and states on the original deployment with `list_sandbox_infos(SandboxFilter(metadata={"correlation_id": token}))`. |
| One exact match, verified ownership | Persist handle conditionally. Abort workload dispatch, destroy and verify absence. |
| Multiple matches, ownership mismatch or incomplete list | Alert, never guess or delete foreign instances. Retain reservation pending proof. |
| Early empty result, unavailable lookup or unsupported filter | Recheck after latest possible upstream acceptance plus finite TTL plus margin (90 + 15 seconds initially). Require authoritative complete inventory or independently verified zero active instances in an exclusive deployment. If acceptance time is unbounded, expiry is unverified or visibility is insufficient, require operator evidence. Never treat elapsed time alone as absence. |

P0-2. Persist cleanup separately from the single execution decision. On uncertain destruction, mark `cleanup_unknown`, alert and retry inspection at most three times after 1, 2 and 4 seconds within the remaining budget. Authentication, routing, stale or partial responses are unknown. An interrupted round stays pending. Never retry execution. New work always needs a fresh request ID.

Use conditional database updates to serialize capacity reservation and recovery per deployment. Every uncertain instance retains its slot. Poll, cancel and admission paths check due records for that deployment, including after process restart. Only one caller claims each due check with a short expiring claim. No network call holds a database lock. Count at most one exhausted round per tenant/business/workspace/Skill/deployment every 10 seconds. Verified recovery resets the failure count once all related unknowns clear. Three consecutive failed rounds pause just this key. Other keys can use free slots. A single-slot pilot can still return capacity exhausted without a scope pause.

**First status poll after process loss.** Authorize before looking up the scoped job. For a due job, claim by conditional update on the expected state, next-check time and expired or absent claim. Commit the claim before external I/O. One poll owns one bounded round. Other polls serve committed status without inspecting the provider. An expired claim may be reclaimed. Fence the result update by claim identity so a late observer cannot overwrite newer evidence. An expired unclaimed submission can terminate without a create. A lost creating process follows P0-1. For a known handle use only the original deployment for cleanup and verification. Never reconstruct input or relaunch. Without a poll, cancellation or new admission, rely on the remote TTL and retain unresolved local state until a due check.

Release each slot on verified absence. For a paused key, automatically reopen on the first due check after all affected expiry bounds plus margin and verified absence for every affected job. Use upstream expiry when known, otherwise apply P0-1. If evidence remains ambiguous, preserve isolation and escalate. A later cleanup update cannot change a terminal failure into success. No cleanup daemon.

## Configuration

| Control | Proposed setting or policy |
|---|---|
| App | FR-5 has no initial grants, private TLS endpoint and API key from the secret store. Exclude access tokens from logs and public settings. |
| Server | Isolated deployment with authenticated control and protected execution endpoints. No Docker socket in the application or workload. Validate both paths independently. |
| Network | Every creation supplies `network_policy` with `defaultAction="deny"` and zero allow rules. Require upstream `dns+nft` enforcement. The [network guide](https://open-sandbox.ai/guides/network-security) explains why DNS alone is insufficient and why the policy must be supplied. |
| Workload | Use [upstream hardening](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/guides/privilege-reduction.md), non-root execution and bounded writable space. Verify effective PID and storage limits on the host. No claim that all are SDK options. |
| Pilot limits | Start with one active job, half a CPU, 256 MiB memory, 30-second command budget, 90-second remote TTL and 64 KiB per stream. Verify hard limits and bounded capture, including upstream logs. Reject unsupported settings. |
| Isolation scope | Standard Docker shares a kernel. Restrict to reviewed fixtures. Check the [runtime compatibility matrix](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/guides/secure-container.md) before any stronger isolation rollout. gVisor conflicts with the built-in egress sidecar. |

## Model path

No model runs inside the sandbox. Parent calls use existing Model Gateway policy. No tool output authorizes a business action. Phase 2 reuses MockTools and needs no other sandbox product.

## Test summary

| Layer | Coverage |
|---|---|
| Unit | Scope, digest, fixed SDK arguments, status and cleanup decisions |
| Integration | Official server and SDK, egress, resource controls, cancellation, TTL and tenant isolation |
| Regression | Existing Skill release, Codex staging, preview and trusted host behavior |

## Rollout and rollback

Pilot with synthetic data first. Apply the additive job migration locally with execution disabled. Require qualification before any live dispatch. The shared steps migration has no provider dependency. Grant access to the test path then the pinned agent tool for reviewed fixtures. Keep untrusted execution disabled pending independent security and operations approval. To roll back, revoke new execution grants, destroy active sandboxes via upstream tooling, inspect remaining IDs and wait for verified expiry. Keep scoped audit and status available. Preserve both additive migrations on app rollback. Refuse destructive downgrade with retained evidence.

## Development sequence revision · 2026-12-20

Implement against controlled doubles before joint testing under the [updated sequence](../README.md#development-sequence-update--2026-12-20). The Phase 0 gate applies before live SDK execution. No fixture or local test authorizes real workloads.
