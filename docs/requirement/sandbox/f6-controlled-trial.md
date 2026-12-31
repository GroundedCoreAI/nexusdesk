# F6 controlled execution trial

2026-12-22 · Shared-host engineering evidence. Dedicated Linux qualification and production activation remain pending.

## Boundary

The client ran on host 129 in a disposable instance of the NexusDesk backend with the changed modules, a private PostgreSQL 17 database migrated to 0114, synthetic tenant and human account, the in-memory skill archive from the test suite, and scripted model responses. The application used its ASGI routes, enforcement policy, worker, durable jobs and OpenSandbox SDK. Production workspaces and grants were outside this test.

Host 120 ran a second rootful Docker daemon and separate containerd inside an offline network namespace. The trial used an SSH relay and TLS with a temporary certificate. The existing read-only gateway stayed separate. The execution filesystem was bounded at 2 GiB. The guest ran as UID 10001 with no effective capabilities, no new privileges, CPU quota 50000/100000, 268435456 bytes of memory and a 64 PID limit. The egress sidecar shared the guest network namespace. DNS redirection and nftables were present. The outer namespace had no default route and blocked forwarding. These observations do not establish the result of live negative probes against reachable reference targets.

## Reproduction and expected evidence

1. Isolate a test database, archive and tenant. Use the pinned OpenSandbox 1.3.1 SDK and the Docker server proxy. Allow the SDK to resolve both endpoint descriptors (44772 and 18080). Keep command and upload traffic on the authenticated TLS proxy. Provide no direct guest endpoints.
2. Package only the reviewed [script](../../../qa/opensandbox/fixture/scripts/main.py) with a SKILL.md declaring scripts/main.py as its entry point. Pin the archive digest, revision, actor, scope, candidate fingerprint and image. Submit the [fixture](../../../qa/opensandbox/fixture/input.json) through the skill sandbox API. A changed digest must return 403. Replay the same request ID before and after completion. A different request while busy must return 429. Expect one job, 2500 cents and verified cleanup.
3. Publish the skill and a ReAct agent with the exact pinned version. Supply a live-run approval for this actor and agent version. Use a short-lived USER grant for tool:skill.calculate v1 via the grants API. The packaged manifest has no default roles for this resource. The knowledge directory scope must confer no calculation access.
4. Submit a synthetic human conversation. Have the first model invocation request sandbox_calculate with the same input. Return the answer only after receiving the tool result. Check the run steps API and sandbox_jobs. Revoke the grant, repeat and verify that the denied call created no job. Fetch the original replay again and compare it with the first response.
5. Cancel during the created callback before the first ownership check. Verify the matching sandbox is removed and a foreign correlation is never destroyed. Inspect the isolated daemon independently for residual workloads, sidecars and volumes. Shut down the temporary relay and remove test credentials.

## Observations

- Standalone request `1588a80c-0bc8-421c-ae00-bec2ac4ca358` succeeded with 2500 cents. The changed digest, repeat and capacity checks passed.
- Run `febf539c-37da-4ce5-80ae-87fc162b783a` produced 24 ordered steps over two rounds. Job `06035566-d8b9-4b23-a133-faa2ff9dbc70` succeeded in round 1, tool 1, with verified cleanup. Nine sandbox events covered acceptance through success.
- Run `fd23cd57-256f-4a5c-9e74-16c6c95d4915` returned GRANT_DENY after revocation. The two jobs in the trial tenant remained unchanged in count. The original replay was identical.
- The first early cancellation required explicit reconciliation. After the fix, sandbox `c7065e47-6628-4a09-aa50-151e6a776a90` returned DELETE 204 and GET 404. No guest or managed volume remained.

These identifiers refer to the disposable database. They cannot be looked up in production. No production qualification, live customer execution or default grant follows from this trial. Run the [dedicated qualification plan](phase-0-opensandbox-compatibility/05-acceptance-plan.md) before enabling execution.
