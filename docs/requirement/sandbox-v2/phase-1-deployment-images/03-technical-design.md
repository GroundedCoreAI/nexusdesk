# Sandbox v2 · Phase 1 · Deploy the service and pin the images — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 2.1, 3 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`nexusdesk`](../../../../nexusdesk) | Coordinate bundled and external lifecycle |
| [`nexusdesk.ps1`](../../../../nexusdesk.ps1) | Mirror POSIX launch behavior |
| [`scripts/deploy-production.sh`](../../../../scripts/deploy-production.sh) | Keep migration and app-only stops independent |
| [`deploy/quickstart/compose.yaml`](../../../../deploy/quickstart/compose.yaml) | Wire the Quickstart client |
| [`deploy/production/compose.yaml`](../../../../deploy/production/compose.yaml) | Restrict production client settings to authorized services |
| `deploy/opensandbox/compose.yaml` (proposed) | Define independent services, state and networks |
| `sandbox/images/codex/Dockerfile` (proposed) | Build the pinned execution image |

## Data and migration

No database migration. Bind each installation to its own project name, private management network, CA trust, secret files and state volume. Pin Server, execd, egress and workload digests in one release manifest. Keep the calculation image independent.

## Control flow

Run preflight first, then reconcile the separate <project>-opensandbox stack. Use distinct TLS trust and authenticated management access, restrict mapped ports and verify workload egress denial. Never distribute management keys via shared Worker settings. Keep the app migration sequence independent. Build the Ubuntu 24.04 candidate with Git, Python and Node as layers. Add office and specialty tools with later releases. Requalify changed tuples. Run live probes only in an approved fixture.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Launch a separate per-installation Compose project before app readiness. Preserve migration order and ports. | Fail sandbox readiness with an explicit reason. Never disable authentication. |
| FR-2 | Check TLS, authentication and compatibility read-only. Require authorization for a live probe. | Reject bad certificates, wrong keys and unavailable endpoints without local substitution. |
| FR-3 | Build base, tool and pinned Codex layers. Publish final digest, SBOM and tool manifest after scans. Pre-pull on execution nodes, with external operators owning external caches. | Missing or unqualified digests prevent admission. Never pull silently on the first user request. |

## Configuration and evidence

NEXUSDESK_OPENSANDBOX_MODE = bundled for Quickstart and single-host installs, external by explicit selection. Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Bundled, External, Release images |
| Integration | Two fresh Compose projects and a separately managed HTTPS endpoint, POSIX and PowerShell launchers |
| Regression | Version manifest, deployment inventory and separate health indicators and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 0](../phase-0-protocol-qualification/05-acceptance-plan.md). Use isolated fixtures first. Drain before changing server versions. Restore the last qualified manifest and retained state. Never delete volumes or mutate an external deployment on app rollback.

### 2026-12-29 · Isolated test node on ext4

For the pinned test image and exact 2 GiB request only, use a read-only root
with individually capped tmpfs mounts under the same memory cgroup. Reject
unexpected mounts, privileges, unknown server source revisions and unbounded
writable storage. The existing server-managed runtime volume must be root-owned
and inaccessible for guest writes. The private input bridge may insert only
new root-owned 0444 inputs. Keep the ordinary disk request and default server
unchanged outside this opt-in QA deployment. Freeze admissions before reverting.
