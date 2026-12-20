# Phase 0 · SDK qualification procedure

> Status · Phase 0 offline probes implemented. Linux qualification pending.<br>
> Created · 2026-12-19<br>
> Basis · [FR-1–FR-4](02-requirements.md), [Phase 1 adapter and recovery](../phase-1-execution-isolation/03-technical-design.md#5-ambiguous-outcomes-and-bounded-recovery)
>
> Revised · 2026-12-20 · [Local verification and remaining checks](../local-verification.md)

> Revised · 2026-12-20 · Docker compatibility for OpenSandbox 1.3.1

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

Use an isolated test environment and the [official SDK](https://open-sandbox.ai/sdks/python). Evaluate release `1.3.1` as a candidate. Record the resolved client, server, execd, egress sidecar, workload image digests, OS, CPU architecture and runtime. Keep the application lockfile, Quickstart, production and trusted Host untouched. macOS Docker Desktop can check SDK routing only.

## Data model

No migration, application credentials or job table. Use an external test record per attempt containing case ID, candidate ID, opaque reference, control results, request counts, stage timings, cleanup proof and redacted evidence location. Retain operational handles only in the restricted test environment through cleanup.

## Core flows

1. Confirm authenticated control and execution paths separately. Reject invalid TLS or credentials. Prove the controlled domain and IP can be reached from a permitted reference client. Keep both endpoints private.
2. Create with fresh opaque metadata, fixed digest, resource limits, finite TTL and explicit `network_policy` with `defaultAction="deny"` and no allow rules. Verify `dns+nft` enforcement on Linux. Exercise only controlled destinations. Check non-root identity, bounded writable space, PID, CPU and memory limits, no host mounts, socket or business secrets.
3. Write the reviewed `scripts/main.py` and bounded JSON with SDK files operations. Run a fixed command without interpolation or package installation. Validate the sum. Bound both streams, including upstream capture. Check that a subsequent clean instance cannot read the previous marker.
4. Destroy known owned instances on every exit. Verify removal independently. Closing a client alone provides no removal proof. Exercise a client crash with an independent observer to check TTL expiry.
5. Drop a successful create acknowledgement with a controlled test proxy. Disable automatic mutation retries. Count upstream requests. Query the original deployment with `SandboxManager.list_sandbox_infos(SandboxFilter(metadata={"correlation_id": token}))` across pages and states. Confirm actual filtering using a distinct sentinel. Only one verified owned match permits cleanup. Never dispatch a script after a lost acknowledgement.
6. Repeat with filtering unavailable. For uncertain identity, wait through the latest possible acceptance time plus TTL and margin. Require authoritative complete inventory or independent proof of zero active instances on an exclusive deployment. A partial list, unbounded acceptance time, early empty result or elapsed time alone leaves the outcome unknown. Collect operator evidence before releasing capacity. Preserve the sentinel until independently checked by its owner.
7. Record monotonic create, write, run, destroy and inspect spans. For completed fresh jobs compute nearest-rank P95 on total elapsed durations from create start through verified absence. Report cache hits and image pulls separately with counts, failures and timeouts. A short parent deadline may rule out a synchronous call even when asynchronous testing is viable.

## Configuration

Apply [FR-4](02-requirements.md#fr-4--configuration-and-withdrawal-us-1-us-2) per attempt. Record actual PID and storage ceilings and Python patch inventory. Stop on unsupported controls. No fallback to DNS-only protection, local execution or another provider. Repeat qualification when the tested image, network policy, runtime or service combination changes. Kata requires its own guest and sidecar evidence.

## Model path

No model, agent, Tool Gateway, customer integration or business credential participates.

## Test summary

| Layer | Evidence |
|---|---|
| Unit | Manifest validation and synthetic inventory outcomes |
| Integration | Fresh Linux instances, positive controls, interruption, TTL and dropped acknowledgements |
| Common | Unchanged application state and complete redacted handoff |

## Rollout and rollback

Pass the exact candidate manifest and evidence to the [Phase 1 tasks](../phase-1-execution-isolation/08-implementation-breakdown.md). On failure halt new probes, reconcile the original deployment, remove test-only access after verified cleanup and retain redacted evidence. No production release follows this procedure.
