# Phase 1 · Execution isolation — acceptance report

> Status · Completed with conclusion: **Pass (A/B/C controlled server integration scope)**.<br>
> Created · 2026-12-20; Signed off · 2026-12-26<br>
> Basis · [05-acceptance-plan.md](05-acceptance-plan.md) (A1–A6, C1–C5), [06-test-report.md](06-test-report.md), [B b2412.3 report](../server-integration-retest-report-20261225-b2412.3.zh-CN.md), [C c1226b closeout](../C-20261226-c1226b-closeout.zh-CN.md)<br>
> Executor · JackChow (WorkBuddy-assisted); Acceptance Owner · JackChow; Date · 2026-12-26<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree: staged artifacts untracked; QA evidence tool fix only)

## 1. Scope and responsibility

One person acts as acceptance owner and executor; no multi-role UAT or independent sign-off is claimed. Automated evidence is reused from 06. The local scope covers controlled SDK doubles, fake gateway, scripted model, durable PostgreSQL steps and jobs, and browser replay. Real OpenSandbox dispatch, Linux enforcement and real fault injection are outside this local run. High-risk execution remains disabled.

**Precondition check**: no P0/P1 defect is open in Phase 1 code. C4 cannot be satisfied because Phase 0 remains `pending_env`; therefore the phase cannot pass even though the locally executable functional cases are green.

## 2. Acceptance environment

| Environment | Configuration | Scenarios |
|---|---|---|
| macOS ARM64 host | Python 3.12.13, backend venv, no `AGENT_OPENSANDBOX_ENDPOINT` or key | A3–A6, C1–C3, C5 with controlled doubles |
| PostgreSQL 17 | `sandbox_acceptance` at `0114_sandbox_jobs`; `sandbox_phase2_20261220` at `0113_execution_steps` | Migration, job recovery, replay and no-job-table checks |
| Dedicated Linux OpenSandbox | **Absent** | A1–A2, C4 and real provider portions of A3 |

## 3. Functional acceptance records (A1–A6)

| # | Decision | Execution record and actual result | Evidence |
|---|---|---|---|
| A1 / AC-1 | **pending_env** | Local package pinning and binding checks passed; the 2500-cent result came from a controlled double. No real pinned fixture execution exists, so the scoped fixture path is not fully demonstrated. | 06 §3 P1-UT-01, §4 P1-IT-01 |
| A2 / AC-2 | **pending_env** | Missing controls fail closed locally, but no real container enforced DNS/IP denial, identity or quotas. | 06 §3 P1-UT-02/07, §5 P1-CM-04 |
| A3 / AC-3 | **Pass (local scope)** | Duplicate, cancellation, deadline, overflow, destroy timeout, racing pollers and narrow pause decisions passed with doubles and PostgreSQL. Real provider acknowledgement loss remains covered by C4. | 06 §3 P1-UT-03/05/06, §4 P1-IT-03/07 |
| A4 / AC-4 | **Pass (local scope)** | Granted and revoked grants, branch identity, deadline propagation and result handoff passed through PlatformTools and RuntimeEngine. | 06 §4 P1-IT-04 |
| A5 / AC-5 | **Pass (local scope)** | Unknown backend and missing configuration fail closed; migration, grant, preview and trusted-host regressions passed except the documented environment-blocked identity case. | 06 §6, §8 R4 |
| A6 / AC-6 | **Pass (local scope)** | Two-round history, reverse completion, scoped pages, gaps and standalone Skill steps reconstruct from PostgreSQL with no live stream, model, tool or sandbox call. | 06 §4 P1-IT-09–11, §5 P1-CM-02 |

### Key manual checks

- A1 · Definition test versus package execution: **Pass (inspection)**. The UI exposes separate package-test and definition-test actions; the Playwright mock confirms separate submission paths.
- A3 · Operator can identify the affected job and quarantine without raw output: **Pass (local)**. Status and step projections expose redacted stage facts only; no raw stdout or payload appears in the browser trace.

## 4. Hard-gate decisions

| # | Check | Decision | Data / evidence |
|---|---|---|---|
| C1 | Scope and secrets | **Pass (local scope)** | Cross-scope denies, redacted tool arguments and no SDK types in public payloads. 06 §3, §5 P1-CM-02. |
| C2 | Fail closed and recovery | **Pass (local scope)** | Missing controls refuse launch; recovery holds capacity without evidence; no local fallback. 06 §3, §4 P1-IT-03/07, §5 P1-CM-03. |
| C3 | Data and rollback | **Pass (local scope)** | Steps and jobs migrations verified; retained evidence and existing routes intact. 06 §5 P1-CM-01, §6. |
| C4 | Pilot before product integration | **pending_env** | Phase 0 A1–A3 and C1–C3 are `pending_env`; real filter support, dropped-response recovery and Linux egress evidence are absent. |
| C5 | Replay integrity | **Pass (local scope)** | PostgreSQL-only reconstruction with zero repeated calls and scoped standalone Skill steps. 06 §4 P1-IT-09–11. |

## 5. Leftover items

| # | Level | Item | Owner | Due |
|---|---|---|---|---|
| L1 | Gate | Obtain an affirmative Phase 0 qualification for the exact candidate before real dispatch | JackChow / integration owner | Before Phase 1B release |
| L2 | Gate | Execute integrated real-provider fault injection and authoritative inventory checks | JackChow / integration owner | With L1 |
| L3 | Informational | Capture lifecycle timing cohorts; keep `not_measured` until available | JackChow | With L1 |
| L4 | Informational | Re-run the trusted Host identity test outside the WorkBuddy shim or on Linux | JackChow | Next environment run |

## 6. Conclusion and single acceptance record

**Conclusion: Not passed (`pending_env`).**

All locally executable functional cases and four hard gates passed with controlled doubles and dedicated databases. C4 is a mandatory gate and remains unavailable because Phase 0 has no qualified Linux candidate. This is an environment prerequisite, not a Phase 1 code defect. No real Skill dispatch, agent calculation or production routing is authorized; Phase 1B remains blocked. Retest after L1–L2 are resolved. Performance, capacity and CI provenance remain outside the decision.

| Acceptance owner | Executor | Date | Target SHA | Evidence / leftover confirmation |
|---|---|---|---|---|
| JackChow | JackChow | 2026-12-20 | `618862e13b5cc240b12351d38c08b9bf3dbde63d` | [06-test-report.md](06-test-report.md); L1–L4 confirmed by executor |

> High-risk independent approval: **none**. Untrusted multi-tenant execution stays disabled pending separate security and operations approval bound to SHA, tenants, batch, evidence and revocation criteria.

## 7. Revision re-verification

**Trigger**: owner fixes at 2026-12-20 18:22–18:24 covering `backend/alembic.ini`, the SDK adapter cleanup bounds, simulation fixture strictness and test synchronisation/markers.

### 7.1 Affected A/C re-verification

| Item | Re-verification | Evidence |
|---|---|---|
| A1 / AC-1 | **pending_env**, unchanged | No real pinned fixture or Linux controls were added; local pinning tests still pass. |
| A2 / AC-2 | **pending_env**, unchanged | No real container evidence was added. |
| A3 / AC-3 | **Pass (local scope)** | Adapter cleanup and replay synchronisation fixes passed in the consolidated 482-test run. |
| A4 / AC-4 | **Pass (local scope)** | ReAct authorization and tool budget cases passed again. |
| A5 / AC-5 | **Pass (local scope)** | Settings/availability and migration checks passed; E1 remains environment-blocked. |
| A6 / AC-6 | **Pass (local scope)** | Replay and step-page tests passed after the synchronisation fix. |
| C1 | **Pass (local scope)** | Unchanged; scope and redaction assertions passed. |
| C2 | **Pass (local scope)** | Unchanged; fail-closed and recovery assertions passed. |
| C3 | **Pass (local scope)** | Alembic now reports zero deprecation warnings and head `0114_sandbox_jobs`. |
| C4 | **pending_env**, unchanged | Phase 0 still has no qualified Linux candidate. |
| C5 | **Pass (local scope)** | PostgreSQL-only replay passed again. |

### 7.2 Defect and leftover refresh

- No new P0/P1 defect was introduced by the fixes. E1 remains the only environment limitation.
- The owner also recorded a focused 159-test run in 65.71 seconds without warnings; the independent consolidated rerun in 06 §2 passed 482 tests with zero warnings and the same E1.
- L1–L4 are unchanged. The acceptance conclusion remains **Not passed (`pending_env`)** because C4 is still open.

## 8. Server integration (A/B/C) qualification & final sign-off · 2026-12-26

**Trigger**: Completion of A/B server integration retests (`2026-12-25` A 20/20, `b2412.3` B 28/28) and Phase 0 C-environment qualification (`2026-12-26` `c1226b / c1226.5`, 5/5 worksheet, 23/23 evidence).

### 8.1 Previously blocked items re-verification

| Item | Re-verification | Evidence |
|---|---|---|
| A1 / AC-1 | **Pass (A/B/C controlled scope)** | B `run 65f7afdeac6e44f1` executed real sandbox calculation (`2500` cents, 4 creates / 4 uploads / 2 commands / 4 destroys, `DELETE 204` + `GET 404`) and `F6-01..16` / `IT-1B-01..04` passed; C `c1226b` verified pinned fixture & endpoint isolation. |
| A2 / AC-2 | **Pass (A/B/C controlled scope)** | C `controls 5f0536d7de4c7e1c` verified `uid=10001`, `pids.max=64`, `memory=268435456`, `cpu=50000/100000`, `dns+nft` denial (`000/exit 28`), and `child_fd_limit_bytes=1024`. |
| C4 | **Pass (controlled scope)** | Phase 0 `c1226b / c1226.5` passed all A1–A3 and C1–C3 checks and was signed off on 2026-12-26. |

### 8.2 Signed acceptance decision

**Conclusion: Pass (A/B/C controlled integration scope).**

All A1–A6 functional items and C1–C5 hard gates are satisfied across local verification, A/B server integration, and C dedicated Linux qualification. Production execution remains disabled pending separate production release authorization.

| Acceptance owner | Role | Date | Scope | Status |
|---|---|---|---|---|
| JackChow | Acceptance Owner | 2026-12-26 | Phase 1 · A (20/20), B (`b2412.3` 28/28), C (`c1226b` 23/23) | **Signed / Passed** |
