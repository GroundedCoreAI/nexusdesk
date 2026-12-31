# OpenSandbox Phase 0 retest

> The temporary B and C windows closed after [acceptance](../../docs/requirement/sandbox/README.md). Their SSH launchers were removed.
>
> Created · 2026-12-20
>
> Basis · [Test report](../../docs/requirement/sandbox/phase-0-opensandbox-compatibility/06-test-report.md) and [acceptance leftovers L1–L4](../../docs/requirement/sandbox/phase-0-opensandbox-compatibility/07-acceptance-report.md#5-leftover-items)
>
> Revised · 2026-12-20 · Add a single-attempt SDK probe, deployment checks and private evidence index.

> Revised · 2026-12-24 · [Business retest](../../docs/requirement/sandbox/server-integration-retest.md) · [中文复测手册](../../docs/requirement/sandbox/server-integration-retest.zh-CN.md) · Isolated application checks available. Remote execution and dedicated qualification pending.

## Codex workload (sandbox v2)

Use the [task image contract](../../sandbox/README.md) and [deployment instructions](../../deploy/opensandbox/README.md).
The unprivileged execd user stages and runs `/workspace/project/trial.py` from
`/workspace/project`. Keep `/workspace` root-owned (0755) and inputs read-only.
Do not run the legacy calculation fixture against this image.

## Docker isolation checks

Use a fresh candidate and evidence directory for `docker-server-proxy-v1`.
The pinned SDK requests `secure_access=False` and `use_server_proxy=True`.
This proxy is in maintenance mode. Recheck support before changing SDK or server.
Keep the management-only gateway locked until a dedicated execution trial is approved.

- Configure Docker `publish_host` on a restricted interface reachable by the server.
  Never accept the wildcard default. Block direct access to mapped ports and container
  addresses from other workloads, peers and external networks. Verify from each scope.
- Preserve the approved HTTPS authority and query parameters through the gateway.
  If setting `server.eip`, include the external authority and `/v1` prefix.
  Require authentication for lifecycle and `/v1/sandboxes/{id}/proxy/{port}/...`.
  Allow only required execd and egress routes. Confirm the proxy strips management
  credentials before forwarding. Never forward credentials to the workload.
- Record failed anonymous and wrong-key calls, blocked direct access and a successful
  authenticated fixture in P0-IT-01. Verify filtering and pagination with the sentinel.
  A read-only inventory probe cannot qualify execution. Do not grant execution if
  isolation, API-key handling or the authenticated data path is unverified.

## Offline checks

Run from this directory. No service or application dependency is needed. The official SDK is isolated from the application lockfile.

```sh
uv run --no-project --with opensandbox==1.3.1 python -m unittest -v
(cd fixture && python3 scripts/main.py)
uv run --no-project --with ruff ruff check .
uv run --no-project --with opensandbox==1.3.1 python qualification.py candidate.json
```

The SDK logs two expected synthetic timeouts in the wire test. The host fixture returns 2500 cents. The checked-in manifest deliberately fails preflight with exit 2. It must remain free of endpoint, credentials and deployment pins.

## L1 · Dedicated Linux and private candidate

1. Use a dedicated, empty test deployment with a private HTTPS control endpoint, authenticated execution ingress, verified TLS chain, CPU, memory and PID limits, a non-root workload, one admission slot and effective `dns+nft`. Verify actual host and network isolation separately. The OS check can reject a Mac and LinuxKit but cannot attest host exclusivity.
2. Keep a new private directory outside the checkout for each deployment and trial. Set `TRIAL` to that directory, restrict access to its owner, copy `candidate.json` there and fill the endpoint and four SHA-256 digests from inspected artifacts. Keep the exact approved limits. Pin the matching workload repository separately in `WORKLOAD_REPOSITORY` without a tag or digest. Only the legacy `python-offline-v1` calculation image used by `qualification.py` must provide Python 3 and writable staging directories `/workspace` and `/workspace/scripts`. Have the deployment enforce CPU, memory and PID limits and protect both endpoints before any create.
3. Supply `OPEN_SANDBOX_API_KEY` via the isolated test environment only. Keep secrets out of command arguments, manifests, receipts and logs. Prepare the SDK environment before injecting credentials. In the examples below `PYTHON` is the absolute path of the isolated Python executable with `opensandbox==1.3.1`. Use Python 3.11 or newer.
4. Run preflight. Exit 0 means the manifest and local prerequisites are present. It makes no network call. Verify that the independently inspected server, execd and sidecar match the private pins. Record the source revision, actual platform, Python patch, image inventory and grants before the trial.

```sh
"$PYTHON" qualification.py "$TRIAL/candidate.json"
"$PYTHON" evidence.py "$TRIAL/candidate.json" "$TRIAL/index.json" --init
```

The second command creates an empty index and returns 2 while evidence is missing. Do not overwrite the candidate after indexing. A changed candidate requires a fresh directory.

## L2 · Controlled SDK attempt

Prepare the observer, isolated fault proxy, separately owned sentinel and reachable test targets first. Use a normal baseline before fault injection. Only the following explicit opt-in can create an instance. Use one operator and one outstanding attempt on the deployment. Verify the exact fixture files and trusted image before execution.

```sh
"$PYTHON" qualification.py "$TRIAL/candidate.json" \
  --run-on-dedicated-linux --repository "$WORKLOAD_REPOSITORY" \
  --record "$TRIAL/attempt.jsonl"
```

The tool reserves an exclusive local file and syncs an intent before calling the SDK. It makes one create request with SDK retries disabled, compares the returned handle with the original deployment, metadata, exact image and expiry, and checks paginated lookup. Only the fixed fixture is staged. Destruction targets only the known owned handle. Handles obtained from search never trigger deletion. An ambiguous create may issue a read-only lookup. There is no second create or script replay.

Exit 3 means independent review is required, even after the expected calculation and a subsequent 404. A lone intent, `hold` or uncertain cleanup requires reconciliation using the original deployment and saved opaque correlation ID. Do not rerun with a new file until all slots are accounted for. Preserve original evidence. Use a separate attempt file for each later, independently cleared scenario. Never rely on the SDK timeout or on a 404 alone. For a filter-incompatible server, record the failed lookup and follow the manual fallback in the [retest matrix](../../docs/requirement/sandbox/phase-0-opensandbox-compatibility/retest.md).

## L3 · Evidence inventory

Store original artifacts privately. For each case and check printed by the index, attach a nonempty, reviewed local evidence file. The tool records a SHA-256 digest and a candidate-bound receipt. It never copies the artifact or its path into the index. Use one writer. Existing receipts cannot be overwritten. For example, after a real endpoint check:

```sh
"$PYTHON" evidence.py "$TRIAL/candidate.json" "$TRIAL/index.json" \
  --attach P0-IT-01 endpoint_auth "$TRIAL/restricted/endpoint-check.json"
"$PYTHON" evidence.py "$TRIAL/candidate.json" "$TRIAL/index.json"
```

Exit 2 identifies missing, invalid or mismatched evidence. Exit 0 means the receipt inventory is complete and ready for manual review. A receipt records an observation, including a failure. It does not prove the artifact's truth, signature, continued availability or passing outcome. The owner must compare the original artifacts against the receipts, evaluate every gate and record the decision. Do not publish the private directory. No command grants Phase 1B access.

## L4 · Timing

The SDK record contains cumulative elapsed milliseconds at create, write, run, destroy and inspect boundaries. The write interval includes metadata verification. Record observer-confirmed absence separately. A local fixture or synthetic timeout has no lifecycle performance result. Keep P95 as `not_measured` until a qualified series exists. See the matrix for calibration rules.

### Reviewed fixture verification

From this directory verify `shasum -a 256 -c fixture.sha256` and run `python3 -m unittest test_fixture_limits` on Unix as a nonprivileged user. The launcher runs one fixed computation. It redirects both file descriptors to separate temporary files before exec, applies a 1024-byte hard file-size limit to the child, and only accepts the expected result with empty stderr. The tests use independent OS writes to each descriptor and attempt to raise the inherited limit. The gateway also caps response bytes. Never accept a caller-supplied command or expose the internal proxy directly.

## Local v2 regression runs

Only use the dedicated test service with synthetic inputs. Supply a private
`AGENT_OPENSANDBOX_API_KEY`, `AGENT_OPENSANDBOX_ENDPOINT=https://127.0.0.1:18443`,
`NEXUSDESK_OPENSANDBOX_MODE=external` and the gateway's trusted certificate
in both `NEXUSDESK_OPENSANDBOX_CA` and `SSL_CERT_FILE`. Set `TRIAL` to a new
private directory outside the checkout. Use a reviewed local build. From the root:

```sh
umask 077
export NEXUSDESK_LOCAL_IMAGE_ID="$(docker image inspect --format '{{.Id}}' nexusdesk-tools:d-local)"
python3 deploy/opensandbox/manage.py desktop-check
backend/.venv/bin/python qa/opensandbox/desktop_trial.py --samples 20 --record "$TRIAL/timing.jsonl"
backend/.venv/bin/python qa/opensandbox/receipt_trial.py --record "$TRIAL/receipts.jsonl"
backend/.venv/bin/python qa/opensandbox/interaction_trial.py --record "$TRIAL/interaction.jsonl"
```

Run these independently. A nonzero exit or incomplete record requires reconciliation
by the recorded correlation IDs before retry. Never repeat a lost creation request.
The timing run creates three new instances per sample. Its default of one sample
checks functionality only. The receipt trial intentionally drops successful SDK
responses and requires capacity for two concurrent instances. It uses
`commands.interrupt(execution_id)` for a running command. Sandbox kill/destroy
is terminal cleanup only. The separate sentinel must survive interruption and
reconciliation before its own cleanup.

The interaction trial creates six sequential instances. It uses a fixed workbook
and source fixture followed by one fresh App Server process per decision.
Approving only the exact touch command grants that single write inside the disposable
instance. The SDK carries control messages to a sandbox-private Unix socket.
Disconnect closes the synthetic control peer. No model credentials, customer files,
public relay, live gateway or reusable session state are used. All three probes
produce local observations only. The release trial still requires a dedicated Linux
deployment and a registry digest.

## Private relay and recovery checks on the two-host QA deployment

On the 129 gateway host, use the existing restricted operator account.
Run one mode at a time. Each creates one disposable sandbox on 120.

```sh
cd ~/.local/share/sbvf-20261228083556
sh qa/server_recovery.sh loss
sh qa/server_recovery.sh crash
sh qa/server_recovery.sh transport
sh qa/server_recovery.sh drain
```

The launcher reads the installed worker and database image IDs. It migrates an
empty, networkless PostgreSQL instance on tmpfs, using a Unix socket in a
private directory. The exit trap stops only that temporary container. Each
invocation prints its evidence directory. Retain result.jsonl, which has an
intent and a final observation. A lone intent or nonzero exit requires checking
the original correlation and TTL cleanup before retrying. Never send the env
file or grant general Docker access just to retrieve evidence.

Expect 204 with matching deployment identity and anonymous 403 from both
gateways inside the sandbox. The loss case stops renewal and waits one lease.
In the loss case four workers with independent database pools compete for
cleanup. In the crash case a spawned owner runs a bounded guest command.
After its stdout marker and a heartbeat, the parent kills only that owner
with SIGKILL. Two new processes each create a client and database pool and
compete for cleanup after lease expiry. Both must exit successfully. Expect
a single uncertain outcome.

In transport mode the owner stays alive. A fixed guest command prints a marker
and sleeps for at most 20 seconds. The marker handler closes only the fixture
SDK connection, leaving the management path available. The running worker
must fence the attempt, issue one uncertain receipt, and confirm cleanup
without replay. This covers client stream loss. It does not simulate a host
network partition or resume a native Codex thread.

The executable inventory only checks PATH and
does not qualify specialist tools or detect Playwright-managed Chromium. The drain case expects two
cancelled outcomes. All four require a fenced stale owner, zero reservations,
404 and empty lookup. These fixed probes send no business grant or user data.
The checks exclude disk qualification, production process loss, authorized inference,
MCP dispatch and rollback to another release.

## Opt-in workspace business trial

Use the approved QA environment with execution enabled. This test consumes real
model quota and keeps the sandbox_runner conversation and two private files.
Set QA_API_URL to the trusted HTTPS API root ending in /api/v1/, QA_CODEX_AGENT
to the published sandbox-test Codex employee UUID, and QA_RUNNER_PASSWORD via
the private credential manager. Configure SSL_CERT_FILE for the test CA if needed.
Run from the repository root with the backend dependencies.

```sh
cd backend
uv run python ../qa/opensandbox/business_trial.py
```

The test uploads a synthetic CSV, adds V1 to the same conversation and resolves
each download by assistant run ID. It checks both hashes, both worksheets, a
cached total of 25, a SUM formula, zero then one chart and immutable V1.
Keep dispatch disabled inside the isolated recovery fixture. Never connect it to the business database.
