# Phase 1 · Execution isolation requirements

> Status · Phase 1A implemented locally. Phase 1B onward and acceptance pending.<br>
> Created · 2026-12-19<br>
> Basis · [G1–G4](01-business-goals.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../../architecture/sandbox/sandbox-architecture-review.md) and align recovery and verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Make database-only ReAct replay a mandatory acceptance condition.<br>
> Revised · 2026-12-19 · Separate recovery-triggering status polls from read-only step pages. See the [task breakdown](08-implementation-breakdown.md).
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

## User stories

- US-1 (G1) A Skill author wants to run a specific approved draft with synthetic data and see what was actually tested.
- US-2 (G2) An operator needs hard limits, cancellation and cleanup evidence after a restart.
- US-3 (G3) An agent owner wants to grant one published calculation to one agent version.
- US-4 (G4) An operator wants to see which results reached each model round and where execution stopped.

## Functional requirements

### FR-1 · Scope and package identity (US-1, US-3)

| Item | Contract |
|---|---|
| Trigger | Explicit package test or a permitted pinned tool call |
| Input | Authenticated scope, expected revision, approved digest, bounded parameters |
| Output | Server-resolved immutable job specification |
| Execution | Authorize before fetching. Verify object identity, bytes and entrypoint again before launch. |
| Failure | Deny stale, missing, disallowed or cross-scope bindings. No execution by filename or risk label alone. |

### FR-2 · Containment (US-2)

| Item | Contract |
|---|---|
| Trigger | Job admission |
| Input | Server-owned profile, fixed command, verified package and validated JSON |
| Output | Schema-validated result or stable reason code |
| Execution | One fresh instance, pinned standard-library-only profile, Linux-verified DNS and IP denial, enforced limits and no business credentials |
| Failure | Reject missing controls. Stop on deadline, stream overflow or cancellation. Never retry create or script execution. Permit bounded read-only reconciliation. |

### FR-3 · Lifecycle and author experience (US-1, US-2)

| Item | Contract |
|---|---|
| Trigger | Submission, status read, cancellation, terminal transition or restart |
| Input | Scoped request ID, durable correlation ID and optional server-held instance ID |
| Output | 202 with status URL, authorized polling for a redacted result summary and cleanup state, explicit cancellation |
| Execution | Persist intent before async dispatch, deduplicate, never replay, destroy explicitly and verify absence. After process loss, an authorized status poll can claim one due check. Concurrent readers return the last committed state. Show a separate package-test action. |
| Failure | Unknown creation or cleanup blocks success and holds capacity. Bound verification retries, pause only the affected workspace Skill on repeated failures and reopen on verified recovery. Preserve existing release-test semantics. |

### FR-4 · Controlled agent access (US-3)

| Item | Contract |
|---|---|
| Trigger | Explicitly configured ReAct tool call |
| Input | Authorized run binding and server-owned version mapping |
| Output | Validated data only |
| Execution | Await synchronously inside both tool and parent deadlines, reserving cleanup time. Recheck grants and ownership at dispatch and handoff. |
| Failure | Reject unknown, revoked or incompatible targets. No direct package binding for ReAct, shell or live tool fallback. |

### FR-5 · Configuration (US-2)

| Setting | Level | Default | Effect |
|---|---|---|---|
| `skill_sandbox_backend` | Deployment | opensandbox | Sole supported implementation. Unknown values disable launch with a configuration error. No automatic failover. |
| `skill_sandbox_approvals` | Deployment | empty | Scoped digest and actor or agent-version allowlist |
| `opensandbox_endpoint`, `OPEN_SANDBOX_API_KEY` | Private SDK configuration | unset | No execution until explicitly configured. Keep the SDK key in the secret store. |
| `execution_sandbox_required`, `execution_untrusted_tenants_enabled` | Existing runtime | true, false | Preserve current restrictions. Pilot uses only reviewed fixtures. Untrusted execution remains disabled. |

### FR-6 · Durable execution steps (US-4)

| Item | Contract |
|---|---|
| Trigger | Every observable model, route, tool, sandbox and feedback boundary including exceptional exits |
| Input | Scope, run or test reference, round, parent, stable event identity and safe measurements |
| Output | Paginated Run and standalone Skill test steps, coverage markers and causal links in Run Inspector |
| Execution | Persist server-side without sampling. Authorize each page against its own resource. Step reads cannot trigger reconciliation. Preserve SSE, events, metrics, grants and legacy views. |
| Failure | Disclose missing evidence. Never replay external operations to rebuild history. |

## Nonfunctional requirements

Keep upstream SDK types, image references, template IDs and lifecycle handles inside the integration. Expose only logical execution profiles and application request IDs to business callers. Absent grants deny new execution. Preserve ordinary APIs and Quickstart. Enforce per-scope admission bounds. Treat stdout as untrusted. Do not persist inputs, raw logs, secrets or package contents in job records. Use i18n for all UI strings.

## Acceptance criteria

| ID | Scenario | Expected |
|---|---|---|
| AC-1 | Run an approved draft then change the revision, bytes or scope | One asynchronous execution with correct redacted summary. Refuse altered requests before spawn. |
| AC-2 | Exercise the real container and remove a required control | Only pinned standard-library image files, reviewed inputs and bounded temporary files are accessible. Require dedicated Linux proof of controls. |
| AC-3 | Duplicate, cancel, time out, overflow, race status polls after restart or lose a creation response | One decision, no replay or stale result, verified cleanup or tracked uncertainty. Recover automatically only on evidence. |
| AC-4 | Invoke a pinned tool and revoke its grant | Authorized synchronous calculation respects the full budget. Reject insufficient budgets, revoked calls and late results. |
| AC-5 | Revoke execution grants and roll back | Existing tests, preview, Codex and release behavior remain intact. An unavailable backend is refused. No launch via local provider. No SDK-specific fields in a Skill or public response. |
| AC-6 | Close the browser and reopen a retained multi-round Run by ID from PostgreSQL alone. Reopen standalone test steps by Skill and request ID. Also test interrupted paths. | All required steps and causal links must match. Mark genuine historical gaps. No sensitive data, duplicate usage or new execution. |
