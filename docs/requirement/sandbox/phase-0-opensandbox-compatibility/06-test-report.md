# Phase 0 · OpenSandbox compatibility — test report

> Status · Local scope completed; Linux qualification pending.<br>
> Created · 2026-12-20<br>
> Basis · [04-test-plan.md](04-test-plan.md) (P0-UT-01–02, P0-IT-01–05, P0-CM-01–02), [02-requirements.md](02-requirements.md) (FR-1–FR-4, AC-1–AC-3)<br>
> Executor · JackChow (WorkBuddy-assisted); Date · 2026-12-20<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree; see §9)<br>
> Supplement · [2026-12-20 offline retest](06-test-report-supplement-2026-12-20.md)

## 1. Scope and environment

**Scope**: offline qualification probes in `qa/opensandbox/` only. No application integration, no production routing, no live agent, no customer data and no real business tool participated. The reviewed fixture was executed on the host, not inside an OpenSandbox instance.

| Environment | Configuration | Purpose |
|---|---|---|
| macOS ARM64 host | Darwin 27.3.0, Python 3.13.12, uv 0.11.3, isolated env with `opensandbox==1.3.1` and `httpx==0.29.0` | P0-UT-01/02, SDK wire preparation, fixture calculation, lint |
| Docker Desktop | Engine 29.9.2, `linux/aarch64` VM | Residual-instance check only; no sandbox deployment |
| Dedicated Linux node | **Absent**: no pinned server/execd/egress/workload digests, no private TLS endpoints, no fault proxy, no independent observer, no reachable control targets | P0-IT-01–05, full P0-CM-01/02 |

**`pending_env` explanation**: P0-IT-01–05 were not skipped by choice. The acceptance plan §2 defines a missing functional environment as `pending_env`; Desktop/Docker wiring cannot close Linux controls. No lifecycle timing was measured, so no P95, sample count or capacity claim is made.

## 2. Execution summary

| Item | Result | Evidence |
|---|---|---|
| `uv run --no-project --with opensandbox==1.3.1 python -m unittest -v` | 3 tests passed in 0.010 s | Appendix A-1 |
| Reviewed fixture `python3 scripts/main.py` | `{"total_cents": 2500}` | Appendix A-2 |
| `ruff check test_compatibility.py` | All checks passed | Appendix A-3 |
| Supplementary manifest assertions (TLS, embedded credentials, TTL, policy) | 6/6 matched expectations | Appendix A-4 |
| Linux integration cases | Not run — `pending_env` | §4 |
| Open P0/P1 defects | None found in local code | §7 |

> Performance, capacity and CI provenance are outside the Phase 0 exit criteria. No gate decision is based on them.

## 3. Unit cases (P0-UT) — per-case results

| ID | Case | Test location | Environment | Result |
|---|---|---|---|---|
| P0-UT-01 | Candidate manifest rejects missing pin, policy, endpoint credential or finite TTL; no secret in handoff | `qa/opensandbox/test_compatibility.py::Compatibility::test_manifest`; supplementary assertions in A-4 | macOS ARM64, isolated SDK env | **Pass** | 
| P0-UT-02 | Synthetic inventory classifies one owned, foreign, multiple, partial, late and empty results | `qa/opensandbox/test_compatibility.py::Compatibility::test_inventory` | macOS ARM64, isolated SDK env | **Pass** |

A-4 additionally confirms that a plain-HTTP endpoint, an endpoint with embedded userinfo, an absent credential, a null TTL and a null policy are all rejected. The checked-in `candidate.json` remains intentionally incomplete and contains no endpoint or credential.

## 4. Integration cases (P0-IT) — per-case results

| ID | Case | Test location | Result | Boundary |
|---|---|---|---|---|
| P0-IT-01 | Both endpoint paths with valid/invalid identities; fixture in a sandbox; fresh-instance check | None available | **pending_env** | Host fixture produced 2500 cents, but no authenticated control/execution endpoint or pinned workload exists. This does not prove sandbox execution or filesystem separation. |
| P0-IT-02 | Reachable controls, DNS/raw-IP denial, identity, CPU, memory, PID, writable storage, bounded streams | None available | **pending_env** | No dedicated Linux node, no `dns+nft` sidecar, no pinned digests and no control targets. |
| P0-IT-03 | Cancel, deadline, interrupted destroy, client death with independent observer | None available | **pending_env** | No sandbox instance and no independent observer. |
| P0-IT-04 | Lost create acknowledgement, paginated metadata, foreign sentinel, authoritative inventory | `test_compatibility.py::Compatibility::test_sdk_wire` (preparation only) | **pending_env** | Mock transport recorded exactly one `POST` with 90 s TTL, `{"defaultAction":"deny","egress":[]}` and the opaque correlation ID; a separate `GET` carried the correlation ID and `page=2`. No server accepted a create, so actual filter behavior, sentinel safety and cleanup remain unproven. SDK logs of the synthetic timeout are expected. |
| P0-IT-05 | Lookup unavailable; early empty/partial reads vs complete post-bound inventory | None available | **pending_env** | No real inventory source or exclusive deployment to observe. |

## 5. Common checks (P0-CM) — per-case results

| ID | Check | Test location / command | Environment | Result |
|---|---|---|---|---|
| P0-CM-01 | Reconcile test instances, remove test access, compare application config/grants/dependencies/schema | `git diff --name-only` on `backend/pyproject.toml`, `backend/uv.lock`, `Dockerfile`, `compose.yaml`, `deploy/`, `.env.example`, `backend/migrations/`, Host sandbox provider; `docker ps -a`; `find qa/opensandbox` | macOS ARM64 | **Pass (local scope)**. No tracked changes in the listed application paths; no sandbox container or image was created; no `.env` or credential was added. The untracked migration `0113_execution_steps.py` is pre-existing Phase 1A work, not Phase 0 drift. No upstream instance exists to reconcile. Full upstream reconciliation after Linux qualification remains `pending_env`. |
| P0-CM-02 | Handoff matches candidate, recovery evidence and scope; timings recorded separately | Review of `candidate.json`, `qa/opensandbox/README.md`, `docs/requirement/sandbox/local-verification.md` | macOS ARM64 | **pending_env**. Local evidence matches the stated offline scope, but all deployment/workload digests and the endpoint are `null`, no lifecycle timing was measured, and no recovery decision can be bound to a real candidate. |

## 6. Regression scope

Phase 0 introduced no application provider, migration, Quickstart service or production routing change; therefore no application regression suite is required for this phase. The uncommitted backend/frontend changes present in the worktree are pre-existing Phase 1A work documented in `../local-verification.md` and are not attributed to Phase 0. No repo-wide format check was rerun.

## 7. Defects found and fixed

| # | Level | Defect | Found in | Fix | Regression |
|---|---|---|---|---|---|
| — | — | No defect found in the local probe code | P0-UT-01/02, wire preparation, fixture | Not applicable | Not applicable |

No P0/P1 defect is open. The unresolved Linux gates in §8 are environment limitations, not code defects.

## 8. Residual risks

| # | Level | Description | Disposition |
|---|---|---|---|
| R1 | Gate | Dedicated Linux deployment, pinned server/execd/egress/workload combination and independent observer are absent | JackChow / integration owner to provision before Phase 1 qualification; required for A1–A2 and C1–C2 |
| R2 | Gate | `candidate.json` has no endpoint or digests, so no handoff can bind evidence to a candidate | Fill a private copy only after T1; required for A3 and C3 |
| R3 | Gate | No fault-injection proxy, reachable domain/IP targets or foreign sentinel | Required to execute P0-IT-04/05 and confirm filter behavior |
| R4 | Informational | No lifecycle timings were measured | Record as `not_measured`; no deadline advice is derived from local probes |

## 9. Optional CI evidence

None. CI provenance is outside the Phase 0 exit criteria.

## Appendix A — local execution output snapshots (2026-12-20)

### A-1 `cd qa/opensandbox && uv run --no-project --with opensandbox==1.3.1 python -m unittest -v`

```text
test_inventory (test_compatibility.Compatibility.test_inventory) ... ok
test_manifest (test_compatibility.Compatibility.test_manifest) ... ok
test_sdk_wire (test_compatibility.Compatibility.test_sdk_wire) ... Failed to create sandbox with startup source fixture.invalid/python@sha256:1111111111111111111111111111111111111111111111111111111111111111: synthetic lost acknowledgement
Failed to list sandboxes: synthetic lost acknowledgement
ok

----------------------------------------------------------------------
Ran 3 tests in 0.010s

OK
```

### A-2 `cd qa/opensandbox/fixture && python3 scripts/main.py`

```text
{"total_cents": 2500}
```

### A-3 `uv run --no-project --with opensandbox==1.3.1 --with ruff ruff check test_compatibility.py`

```text
All checks passed!
```

### A-4 Supplementary manifest assertions

```text
opensandbox=1.3.1
valid_https: ready=True expected=True OK
plain_http: ready=False expected=False OK
userinfo_in_endpoint: ready=False expected=False OK
no_credential: ready=False expected=False OK
missing_ttl: ready=False expected=False OK
missing_policy: ready=False expected=False OK
```

### A-5 Application drift check

```text
--- changed tracked files ---  (git diff --name-only; all pre-existing Phase 1A work)
backend/src/agent_platform/applications/platform_runtime/api/routes.py
backend/src/agent_platform/core_platform/agent_execution/adapters/react/adapter.py
backend/src/agent_platform/core_platform/agent_runtime/engine.py
backend/src/agent_platform/core_platform/agent_runtime/repository.py
backend/src/agent_platform/core_platform/agent_runtime/worker.py
backend/src/agent_platform/core_platform/platform_services/observability/service.py
backend/tests/test_execution_governance_observability_postgres.py
backend/tests/test_runtime_engine.py
backend/tests/test_runtime_postgres.py
docs/README.en.md
docs/README.md
frontend/src/i18n/locales/en.json
frontend/src/i18n/locales/hi.json
frontend/src/i18n/locales/zh-CN.json
frontend/src/i18n/locales/zh-TW.json
frontend/src/shared/components/RunOverview.tsx
frontend/src/shared/components/run-overview.css
--- staged ---  (empty)
--- sandbox config references in backend/deploy ---  (empty)
```

`git diff` on `backend/pyproject.toml`, `backend/uv.lock`, `.env.example`, `Dockerfile`, `compose.yaml`, `deploy/`, `backend/migrations/` and the Host sandbox provider returned no output. `git status --short` separately shows `?? backend/migrations/versions/0113_execution_steps.py`, which belongs to the pre-existing Phase 1A work and is not attributed to Phase 0.

### A-6 Residual instance check

```text
nexusdesk-qa-retain-quickstart-authz-20261212-app-1  nexusdesk-quickstart:steps-zkw8t3b4qw  Up ...  127.0.0.1:46437->8080/tcp
nexusdesk-steps-1797741957                           pgvector/pgvector:pg17            Up ...  127.0.0.1:56128->5432/tcp
nexusdesk-qa-retain-quickstart-authz-20261212-mock-business-1  nexusdesk/mock-business-api:local  Up ...  127.0.0.1:46438->8010/tcp
nexusdesk-qa-retain-quickstart-authz-20261212-postgres-1       pgvector/pgvector:pg17            Up ...  5432/tcp
```

Only the retained Quickstart, PostgreSQL and mock-business containers were present. No OpenSandbox server, sidecar or workload instance was created by this test run.
