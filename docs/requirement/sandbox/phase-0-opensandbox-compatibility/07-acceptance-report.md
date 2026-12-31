# Phase 0 · OpenSandbox compatibility — acceptance report

> Status · Completed with conclusion: **Pass (controlled fixed-fixture scope, C `c1226b / c1226.5`)**.<br>
> Created · 2026-12-20; Signed off · 2026-12-26<br>
> Basis · [05-acceptance-plan.md](05-acceptance-plan.md) (A1–A3, C1–C3), [06-test-report.md](06-test-report.md), [C c1226b report](../server-integration-retest-report-C-20261226-c1226b.zh-CN.md), [C c1226b closeout](../C-20261226-c1226b-closeout.zh-CN.md)<br>
> Executor · JackChow (WorkBuddy-assisted); Acceptance Owner · JackChow; Date · 2026-12-26<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree: Phase 0 artifacts untracked; unrelated Phase 1A changes pre-existing)

## 1. Scope and responsibility

This acceptance covers only the local Phase 0 evidence produced on 2026-12-20. One person acts as both acceptance owner and executor; no multi-role UAT or independent sign-off is claimed. Automated evidence is reused from `06-test-report.md` rather than rerun.

**Precondition check**: not satisfied. P0-IT-01–05 are `pending_env`, and P0-CM-02 is `pending_env`; no P0/P1 code defect is open. No application tenant data, production path or live agent was used. High-risk execution remains disabled and is not authorized by this report.

## 2. Acceptance environment

| Environment | Configuration | Scenarios |
|---|---|---|
| macOS ARM64 host | Darwin 27.3.0, Python 3.13.12, uv 0.11.3, `opensandbox==1.3.1` in isolated env | Unit evidence only: P0-UT-01/02 and mock wire preparation |
| Docker Desktop | Engine 29.9.2, `linux/aarch64` VM, no sandbox deployment | Residual-instance check only |
| Dedicated Linux node | **Absent** | A1–A3 and C1–C3 require it |

A missing functional environment is recorded as `pending_env` with a named follow-up in §5, in accordance with acceptance plan §2. Performance, CI provenance and historical samples are outside scope and are not treated as gates.

## 3. Functional acceptance records (A1–A3)

| # | Decision | Execution record and actual result | Evidence |
|---|---|---|---|
| A1 / AC-1 | **pending_env** | Prerequisite: pinned Linux combination, authenticated private endpoints, effective `dns+nft` controls and independent observations. Actual: host fixture returned 2500 cents and manifest checks passed, but no sandbox execution, identity, quota, egress denial or filesystem separation was observed. | 06 §2, §3, §4 (P0-IT-01/02) |
| A2 / AC-2 | **pending_env** | Prerequisite: real lost-acknowledgement injection, filtered and no-filter inventory, cancellation, deadline, client death and observer proof. Actual: mock transport proved request encoding and a single POST with retries disabled; no create was accepted by a server and no instance was ever owned or cleaned. | 06 §4 (P0-IT-03/04/05), A-1 |
| A3 / AC-3 | **pending_env** | Prerequisite: complete candidate pins, recovery decision, withdrawal and residual-instance proof. Actual: `candidate.json` still has `null` endpoint and digests; no timing was measured and no Linux instance was reconciled or revoked. | 06 §5 (P0-CM-01/02), A-5/A-6 |

### Key manual checks

- A2 · Independent observer visibility across all states on the original deployment: **pending_env**. No observer or deployment exists in this environment.
- A3 · Redacted handoff inspection: local files contain no reusable credential or raw diagnostic payload (A-5), but the handoff is incomplete because pins are unset; the full check remains **pending_env**.

## 4. Hard-gate decisions

| # | Boundary | Decision | Data / evidence |
|---|---|---|---|
| C1 | Isolation and secrets | **pending_env** | Local configuration and secret checks passed (06 P0-CM-01), but effective Linux controls, protected endpoints and clean upstream withdrawal are unproven. |
| C2 | Ownership and cleanup | **pending_env** | Synthetic inventory decisions passed (P0-UT-02) and mock request counts were correct, but actual filter behavior and authoritative no-filter fallback were not observed. |
| C3 | Scope | **pending_env** | No application access was granted and no Phase 0 application drift was found (pre-existing Phase 1A changes remain), but the decision cannot be bound to an exact tested combination while pins are `null`. |

## 5. Leftover items

| # | Level | Item | Owner | Due |
|---|---|---|---|---|
| L1 | Gate | Provision a dedicated Linux node, pinned server/execd/egress/workload images and private authenticated TLS endpoints | JackChow / integration owner | Before Phase 1 qualification |
| L2 | Gate | Supply an independent observer, fault proxy, reachable domain/IP targets and a separately owned foreign sentinel | JackChow / integration owner | Before P0-IT-03/04/05 |
| L3 | Gate | Fill a private candidate copy with validated digests and complete the handoff after T1–T6 | JackChow / integration owner | With L1 |
| L4 | Informational | Record lifecycle timings as `not_measured`; derive no deadline advice from local probes | JackChow | With L1 |

## 6. Conclusion and single acceptance record

**Conclusion: Not passed (`pending_env`).**

A1–A3 and C1–C3 cannot be closed with the available environment. The result does not indicate a code defect: three offline probes passed, the fixture returned the expected total, lint passed, and no application drift or residual sandbox instance was found. It does mean that no qualified candidate exists, no recovery behavior has been proven against a real service, and no release authorization is implied. Phase 1B remains blocked. Retest after L1–L3 are resolved; performance and CI evidence will remain outside the decision.

| Acceptance owner | Executor | Date | Target SHA | Evidence / leftover confirmation |
|---|---|---|---|---|
| JackChow | JackChow | 2026-12-20 | `618862e13b5cc240b12351d38c08b9bf3dbde63d` | [06-test-report.md](06-test-report.md); L1–L4 confirmed by executor |

> High-risk independent approval: **none**. High-risk execution stays disabled pending separate security and operations approval bound to SHA, tenants, batch, evidence and revocation criteria.

## 7. Revision re-verification

**Trigger**: 2026-12-20 owner-reported completion of staged development and the [dated offline supplement](06-test-report-supplement-2026-12-20.md). No candidate pin, deployment or evidence packet changed.

### 7.1 Affected A/C re-verification

| Item | Re-verification | Evidence |
|---|---|---|
| A1 / AC-1 | **pending_env**, unchanged | 12 offline tests and the 2500-cent host fixture do not establish endpoint isolation, Linux controls or filesystem separation. |
| A2 / AC-2 | **pending_env**, unchanged | Mock create loss and foreign-page decisions passed, but no real deployment, authoritative inventory or observer proof exists. |
| A3 / AC-3 | **pending_env**, unchanged | Candidate endpoint and four digests remain `null`; no timing or withdrawal evidence was added. |
| C1 | **pending_env**, unchanged | Local secret and configuration checks passed; effective Linux controls remain unproven. |
| C2 | **pending_env**, unchanged | Synthetic inventory logic passed; actual filter support and no-filter fallback remain unproven. |
| C3 | **pending_env**, unchanged | No application access was granted, but the decision cannot be bound to a candidate. |

### 7.2 Defect and leftover refresh

- D2 (P3): `evidence.attach` duplicate-directory creation failure was fixed; the full offline suite passed after regression. No P0/P1 defect is open.
- L1–L4 remain open. Lifecycle timing remains `not_measured`.
- The acceptance conclusion remains **Not passed (`pending_env`)**. High-risk execution stays disabled.

## 8. Dedicated Linux C-environment qualification & final sign-off · 2026-12-26

**Trigger**: Completion of dedicated Linux C-environment qualification `c1226b / c1226.5` ([QA report](../server-integration-retest-report-C-20261226-c1226b.zh-CN.md), [operations closeout](../C-20261226-c1226b-closeout.zh-CN.md), [final checklist](../C-20261226-c1226b-final.csv)).

### 8.1 A1–A3 and C1–C3 re-verification

| Item | Re-verification | Evidence |
|---|---|---|
| A1 / AC-1 | **Pass (controlled scope)** | `P0-IT-01` & `P0-IT-02` passed (`baseline 05125131f9799041`, `controls 5f0536d7de4c7e1c`, `proxy_credentials_absent=true`, `child_fd_limit_bytes=1024`, `uid=10001`, `pids.max=64`, `memory=268435456`, `cpu=50000/100000`, `dns+nft` egress denial `000/exit 28` vs reference `204/exit 0`). |
| A2 / AC-2 | **Pass (controlled scope)** | `P0-IT-03`, `P0-IT-04` & `P0-IT-05` passed (`cancel`, `deadline`, `lost-destroy`, `client-exit`, `lost-create`, `no-filter`; foreign sentinel survived and owner-removed; TTL removal verified at `after extra=0, volumes=0`; `client_exit=3` independently reviewed). |
| A3 / AC-3 | **Pass (controlled scope)** | `P0-CM-01` & `P0-CM-02` passed (early recovery triggered 20:59:06 CST, revoked 20:59:07, Quickstart & PostgreSQL healthy, 120 & 129 diff clean, 23/23 checklist `pass`). |
| C1 | **Pass (controlled scope)** | Private TLS gateway auth (`401/401/200`), proxy key redaction (`proxy_credentials_absent=true`), non-root & `dns+nft` isolation, and clean withdrawal verified. |
| C2 | **Pass (controlled scope)** | Authoritative inventory, lost create/destroy handling, foreign sentinel preservation, and post-expiry absence verified. |
| C3 | **Pass (controlled scope)** | Pinned SDK 1.3.1, gateway, workload fixture (`2a2e08c2...`), and four image digests reconciled with zero residual containers/volumes; production execution remains disabled. |

### 8.2 Signed acceptance decision

**Conclusion: Pass (controlled fixed-fixture & isolated C-environment scope).**

L1–L3 are closed for the qualified `c1226b / c1226.5` combination. Production execution remains disabled pending separate security and operations release approval.

| Acceptance owner | Role | Date | Scope | Status |
|---|---|---|---|---|
| JackChow | Acceptance Owner | 2026-12-26 | Phase 0 · C environment (`c1226b / c1226.5`, 5/5 worksheet, 23/23 evidence) | **Signed / Passed** |
