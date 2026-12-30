# Line F · Local test report

2026-12-27 · Working tree on `codex/opensandbox-execution-and-simulation` · Server acceptance pending

## Results

| Check | Observation |
| --- | --- |
| F-UT1 | Empty local target registry even with legacy CLI environment variables. Legacy worker status cannot satisfy admission. A missing remote configuration disables both protocols. |
| F-UT2 | OpenSandbox rejected a 64-character metadata value. The client now stores each digest in two labels and preserves all bits. The real SDK returned matching ownership metadata. A targeted dequeue test left the other queued execution untouched. |
| F-IT1 | Retained Quickstart app image `nexusdesk-quickstart:qa-f-20261227225330`. No Codex executable, bundled CLI directory or unconfined seccomp override. PostgreSQL and mock-business container IDs, named volumes and ports were preserved. Database revision `0124_codex_artifacts`. |
| F-IT2 | Disposable Docker Desktop OpenSandbox and local image ID `sha256:c41a9956c3ccee81aa9e3e8a1d7c7ee89eb455682902d7947c319d9e16680e6d`. The SDK connected through HTTPS, sent initialization and EOF frames, received App Server identity and observed exit 0. Command interrupt stopped a sleep command while the sandbox remained running. A subsequent lookup confirmed destruction. The local image ID is not a registry digest. |
| F-IT3 | Isolated CLI fixture produced the expected synthetic response. Local PostgreSQL and mocked provider tests exercised grants and publication. No tenant data or provider key was sent to the unqualified Desktop sandbox. The SDK resource check rejected its shared filesystem. |

## Retained deployment

The health, readiness, workspace, configuration schema and execution adapter endpoints returned 200. React was available. Both Codex protocols were unavailable. The schema returned `codex_adapter_unavailable`, an empty version list and no persistent sessions. The only live worker reported `configuration_required`. No production switch was changed.

## Remaining evidence

- Qualify a Linux host with enforced workspace storage limits. Desktop exposed about 58 GiB instead of a bounded 2 GiB filesystem. Validate a trusted input stager capable of writing root-owned read-only files. The current unprivileged workload cannot provision those files itself.
- Test the two TLS listeners with the released workload digest, mandatory egress enforcement, actual model profile and MCP grants. Current listener wiring limits tools to attachment reads. Persistent sessions and skill packages are rejected.
- Exercise approval, turn interruption, disconnects, cross-instance file reuse, loss of create/destroy receipts, drain, rollback and timing distributions on the target deployment. SDK initialization alone does not establish these properties.
- Keep production routing and untrusted multi-tenant execution closed until the remaining checks and independent review pass.

## Regression suite

The selected backend and OpenSandbox QA tests ran against a disposable, fully migrated PostgreSQL database. 310 passed and three legacy local-host integration cases skipped because they require a pinned Linux CLI. The console type check, four-locale consistency check, console build and workspace build passed. The release still requires the server evidence above.
