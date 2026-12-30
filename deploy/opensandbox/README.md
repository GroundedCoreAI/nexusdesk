# OpenSandbox deployment preview

Line A infrastructure only. The launchers leave the existing application unchanged when
`NEXUSDESK_OPENSANDBOX_MODE` is unset. Setting it invokes `prepare` before app startup.
Failure warns and leaves v2 unqualified. Run the command directly for a nonzero exit.
No runtime routing, user data, pool or execution grant is enabled here.

## Operator setup

Export the names in [.env.example](.env.example) from a private environment. The launcher
does not load this file. Keep the key stable, random (at least 32 printable ASCII
characters) and unique per installation. Do not put it in the app environment file,
command arguments, support bundles or rendered Compose output. Use Python 3.10+
and Docker Compose v2 supporting inline configs for bundled deployments.

- **external** uses an operator-managed HTTPS origin without a path. The three GETs
  check health, rejection of anonymous listing and an authenticated lifecycle list.
  Set NEXUSDESK_OPENSANDBOX_CA for a private CA. Operators manage image caches separately.
- **bundled** requires a dedicated, isolated Docker host. The server has host-level
  control via the Docker socket. Keep unrelated workloads off that daemon. Restrict
  helper ports to the server with host firewall rules before provisioning. Supply the
  private Docker bridge address, unique loopback port, a TLS gateway forwarding to that
  port, and an approved Codex workload reference pinned by digest. Do not expose
  management or helper ports to task containers. The supplied server, execd and
  egress pins are release 1.3.1 candidates. The workload release is pending.

From the repository root, with the exported environment, run

```sh
python3 deploy/opensandbox/manage.py check --project nexusdesk-quickstart
python3 deploy/opensandbox/manage.py prepare --project nexusdesk-quickstart
```

For production use nexusdesk-production. COMPOSE_PROJECT_NAME takes precedence.
Bundled mode appends -opensandbox and retains the project volume. Preparation pulls
the four digests and uses --no-recreate. Resolve drift or key rotation separately in
a maintenance window. App rollback leaves the independent project intact. Unset the
mode to skip future preflight. Use standalone `pull` or `cache` only on an execution
node. Without AGENT_OPENSANDBOX_CODEX_IMAGE they cover only the three infrastructure pins.

## Qualification boundary

On an approved disposable Linux target with SDK 1.3.1, trusted system CA, an image
providing writable `/workspace/project` under root-owned `/workspace`, Python and Codex, and independent cleanup observation, run

```sh
backend/.venv/bin/python qa/opensandbox/codex_trial.py --run-on-dedicated-linux --record /private/new-trial.jsonl
```

Use a new record path for each authorized attempt. Reconcile unknown outcomes by
correlation ID before any retry. The fixture uses synthetic loopback inference.
A successful run only verifies a CLI turn and local stdio initialization. Remote
approval, interruption, egress enforcement, resource limits and independent destruction
evidence remain separate gates. No customer material is permitted in this trial.

## Local Desktop cache

An unpublished Docker build can have an empty RepoDigests list. For the independent
Desktop test service use [desktop-check and the local trials](../../qa/opensandbox/README.md#local-v2-regression-runs).
This checks the three release pins, the full local Docker image ID and the authenticated
loopback service without pulling or recreating containers. It cannot prepare a bundled
release. Do not substitute a Docker configuration ID for a registry manifest digest.

## Private attachment staging for the Docker runtime

The task user cannot create files in the root-owned input directory. Install
[input_bridge.py](input_bridge.py) on the **execution node** under the existing
Docker operator account. This process has Docker administrative access. Never
mount the socket in the application, worker or workload. Keep the bridge and
its working directory inaccessible to workload users. It requires a Linux
host with the Docker CLI at `/usr/bin/docker` and the pinned image contract.

Run `python3 -I /absolute/path/to/input_bridge.py` under a service manager from
a private directory (0700) with a private environment file (0600). Set
`ND_INPUT_IMAGE` to the exact registry reference with digest. Set
`ND_INPUT_KEY` to a dedicated random 32-byte value encoded as lowercase hex.
Provide that same value to the runtime worker as `AGENT_OPENSANDBOX_INPUT_KEY`
through its private environment. Do not use the management key for this.
The service removes both settings from the environment inherited by Docker.

The listener uses a local Unix socket. Route exactly `PUT /internal/inputs`
from the private authenticated HTTPS origin used for OpenSandbox. Use the
absolute socket path, reject other methods, disable request buffering and
retries, and limit each request to 50 MiB. Do not publish this path on the
NexusDesk web listener. The worker verifies the TLS chain, then checks the
file's digest, owner and permissions again in the sandbox. A lost receipt or
rejected upload must abort the task. Never retry a write or make the parent
directory writable. Check that a different correlation and a duplicate name
are rejected and that the worker cannot write to the staged file.

For interactive validation, configure `AGENT_OPENSANDBOX_VALIDATION_SCOPES` as
a JSON array of exact tenant, business and workspace triples. A nonempty list
also restricts CLI launches. Each tenant must be present in both Codex tenant
lists. Outside development an empty scope list keeps the normal App Server
validation route closed. Validate both private listeners, network egress,
resource limits and the provider before enabling business execution.
