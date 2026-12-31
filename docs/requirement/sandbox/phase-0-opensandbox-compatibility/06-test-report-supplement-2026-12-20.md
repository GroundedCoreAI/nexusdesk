# Phase 0 · 2026-12-20 retest supplement to 06

> Status · Offline retest complete; Linux qualification still pending.<br>
> Created · 2026-12-20<br>
> Basis · [06-test-report.md](06-test-report.md), [07 §5 leftovers](07-acceptance-report.md#5-leftover-items), [retest matrix](retest.md), [QA procedure](../../../../qa/opensandbox/README.md)<br>
> Executor · JackChow (WorkBuddy-assisted); Date · 2026-12-20

## 1. Scope and environment

This supplement records the re-execution of Phase 0 offline probes after the owner reported completion of staged development. No upstream service, application credential, production route or real OpenSandbox instance was used. Host: macOS ARM64, Darwin 27.3.0, Python 3.13.12, uv 0.11.3, official `opensandbox==1.3.1` in an isolated environment.

The dedicated Linux deployment, pinned server/execd/egress/workload digests, private TLS endpoints, fault proxy, independent observer and reachable control targets remain absent. L1–L3 of the [retest matrix](retest.md) are therefore still `pending_env`.

## 2. Executed checks

| Check | Command | Result |
|---|---|---|
| Offline unit + retest suite | `cd qa/opensandbox && uv run --no-project --with opensandbox==1.3.1 python -m unittest -v` | **12 tests passed** |
| Reviewed fixture | `cd qa/opensandbox/fixture && python3 scripts/main.py` | `{"total_cents": 2500}` |
| Lint | `uv run --no-project --with ruff ruff check .` | **All checks passed** |
| Candidate preflight | `uv run --no-project --with opensandbox==1.3.1 python qualification.py candidate.json` | Exit 2, `pending_env`; missing endpoint, credential, four digests and dedicated Linux |

The 12 tests comprise the three original cases (`test_manifest`, `test_inventory`, `test_sdk_wire`) and nine retest cases covering private-copy rejection, evidence receipts, known instance, ambiguous create, foreign owner, failed command, destroy timeout, inconclusive inspection and foreign second page. The SDK logs two expected synthetic timeouts; no network request left the mock transport.

## 3. Case-by-case status

| Case | Status in this supplement | Evidence and boundary |
|---|---|---|
| P0-UT-01 | **Pass** | `test_manifest`, `test_invalid_private_copy`, `test_packet`; no secret in handoff. |
| P0-UT-02 | **Pass** | `test_inventory`; ambiguous, early empty and foreign results hold correctly. |
| P0-IT-01 | `pending_env` | No authenticated endpoints, pinned workload or Linux control evidence. |
| P0-IT-02 | `pending_env` | No `dns+nft` sidecar, limits, control targets or observer. |
| P0-IT-03 | `pending_env` | No real lifecycle or independent removal proof. |
| P0-IT-04 | `pending_env` (preparation passed) | `test_sdk_wire`, `test_known_instance`, `test_ambiguous_create`, `test_foreign_owner`, `test_foreign_second_page`; mock transport only. |
| P0-IT-05 | `pending_env` | No authoritative post-expiry inventory. |
| P0-CM-01 | **Pass (local scope)** | No sandbox instance created; no credential added; application drift check remains as in 06 §5. |
| P0-CM-02 | `pending_env` | Candidate pins remain `null`; no timing measured. |

## 4. Defect found and fixed

| # | Level | Defect | Fix | Regression |
|---|---|---|---|---|
| D2 | P3 | `evidence.attach` called `mkdir(exist_ok=True)` on a case directory that already existed. The WorkBuddy path shim raised `FileExistsError` on the second attachment, so `test_packet` failed. | Guard with `if not path.parent.is_dir(): path.parent.mkdir(parents=True)` in `qa/opensandbox/evidence.py`. | Full 12-test offline suite passed after the fix; `ruff check .` passed. |

No P0/P1 defect was found. D2 is a QA-tool usability defect; it does not affect application behavior or any gate.

## 5. Residual risks and acceptance effect

R1–R4 in 06 §8 remain unchanged. No evidence now closes A1–A3 or C1–C3. The signed decision in 07 remains **pending_env**; Phase 1B real dispatch remains blocked. Lifecycle timing remains `not_measured`. The acceptance owner reassessed the gates in 07 §7; no automatic pass follows from a complete offline suite.

## Appendix A — output snapshot

```text
Ran 12 tests in 0.069s

OK
{"total_cents": 2500}
All checks passed!
{"status": "pending_env", "missing": ["endpoint", "credential", "server_digest", "execd_digest", "egress_digest", "workload_digest", "dedicated_linux"]}
```
