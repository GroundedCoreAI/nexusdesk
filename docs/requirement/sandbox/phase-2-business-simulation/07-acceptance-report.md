# Phase 2 · Business simulation — acceptance report

> Status · Completed with conclusion: **Pass (local scope)**.<br>
> Created · 2026-12-20<br>
> Basis · [05-acceptance-plan.md](05-acceptance-plan.md) (A1–A4, C1–C2), [06-test-report.md](06-test-report.md)<br>
> Executor · JackChow (WorkBuddy-assisted); Date · 2026-12-20<br>
> Target SHA · `618862e13b5cc240b12351d38c08b9bf3dbde63d` (dirty worktree; QA evidence tool fix only)

## 1. Scope and responsibility

One person acts as acceptance owner and executor; no multi-role UAT or independent sign-off is claimed. This decision covers synthetic ReAct simulation only, using scripted mode by default and a controlled gateway fixture for explicit opt-in. No production action, untrusted execution or production engine routing is authorized.

**Precondition check**: satisfied. Phase 2 ran on a disposable PostgreSQL database migrated only to `0113_execution_steps`; `sandbox_jobs` was absent and no OpenSandbox endpoint or key was present. All applicable cases passed and no P0/P1 defect is open.

## 2. Acceptance environment

| Environment | Configuration | Scenarios |
|---|---|---|
| macOS ARM64 host | Python 3.12.13, backend venv, controlled gateway double | A1–A4, C1–C2 |
| PostgreSQL 17 | `sandbox_phase2_20261220` at `0113_execution_steps`; `to_regclass('sandbox_jobs')` = `NULL` | Replay, scoped audit, grant matrix |
| Browser | Playwright bundled Chromium with mocked HTTP | Localized UI, mode separation, replay |

## 3. Functional acceptance records (A1–A4)

| # | Decision | Execution record and actual result | Evidence |
|---|---|---|---|
| A1 / AC-1 | **Pass (local scope)** | Draft and release snapshots resolved with the narrower capability set; out-of-scope and foreign requests denied. | 06 §3 P2-UT-01, §4 P2-IT-01/05 |
| A2 / AC-2 | **Pass (local scope)** | Lookup, ticket proposal, handoff and blocked paths produced accurate synthetic results with zero live calls, zero jobs and zero business DML. | 06 §4 P2-IT-02/05, §5 P2-CM-01 |
| A3 / AC-3 | **Pass (local scope)** | Scripted and gateway modes were labeled correctly; controlled gateway calls and usage matched the request; replay from simulation ID produced no new calls or usage; revocation between pages denied access. | 06 §4 P2-IT-03/06, §5 P2-CM-02 |
| A4 / AC-4 | **Pass (local scope)** | Simulation grants revoked independently; preview and evaluation behavior remained unchanged with separate histories. | 06 §4 P2-IT-04, §6 |

### Key manual checks

- A2 · Proposed ticket cannot be mistaken for an issued ticket or approved in simulation: **Pass (inspection)**. Fixture text states that no ticket was created, and the step effect is `would_write`; no ticket ID is exposed.
- A3 · Model disclosure precedes gateway request: **Pass (inspection)**. The UI checkbox carries the disclosure that synthetic data leaves the application and charges may apply; the backend requires `consent: true` with an approved profile before invoking the controlled gateway.

## 4. Hard-gate decisions

| # | Check | Decision | Data / evidence |
|---|---|---|---|
| C1 | Effects and secrets | **Pass (local scope)** | Fail-on-call spies recorded zero forbidden attempts; SQL probe recorded no business DML; traces contained no raw arguments or customer data; replay was read-only. 06 §4 P2-IT-05, §5 P2-CM-01/02. |
| C2 | Scope and rollback | **Pass (local scope)** | Authorization enforced on every page; no fallback after revocation; steps-only database and no sandbox dependency verified. 06 §4 P2-IT-01/04/06, §5 P2-CM-03. |

## 5. Leftover items

| # | Level | Item | Owner | Due |
|---|---|---|---|---|
| L1 | Closed | Gateway mode smoke-tested inside the retained app with a controlled gateway, synthetic principal and rolled-back transaction; missing approval made zero calls, approval made two fixture calls and 15 steps, replay added none | JackChow | 2026-12-20 |
| L2 | Closed | Mixed-mode browser state checked against the retained HTTPS application with bundled Chromium; unsent preview survived simulation, mode switch, close and reopen, consent reset, replay showed 15 steps, no preview message sent | JackChow | 2026-12-20 |

## 6. Conclusion and single acceptance record

**Conclusion: Pass (local scope).**

All A1–A4 checks and both hard gates passed on the required steps-only database with no job table and no OpenSandbox service. Simulation remained effect-free, scoped and replayable. The two operational leftovers were subsequently closed on the retained Quickstart deployment; that smoke evidence adds no live provider, production model or billed call. This decision does not authorize production action, untrusted execution or production engine routing.

| Acceptance owner | Executor | Date | Target SHA | Evidence / leftover confirmation |
|---|---|---|---|---|
| JackChow | JackChow | 2026-12-20 | `618862e13b5cc240b12351d38c08b9bf3dbde63d` | [06-test-report.md](06-test-report.md); L1–L2 confirmed by executor |

> High-risk independent approval: **none**. Production simulation-to-live promotion remains a separate decision.

## 7. Revision re-verification

**Trigger**: owner tightened `simulation_fixtures.py` and related simulation tests at 2026-12-20 18:22–18:24.

### 7.1 Affected A/C re-verification

| Item | Re-verification | Evidence |
|---|---|---|
| A1 / AC-1 | **Pass (local scope)** | Draft/release and capability narrowing passed again. |
| A2 / AC-2 | **Pass (local scope)** | Stricter fixture matching and zero-effect probes passed. |
| A3 / AC-3 | **Pass (local scope)** | Scripted and controlled-gateway modes, replay and revocation passed again. |
| A4 / AC-4 | **Pass (local scope)** | Preview/regression behavior unchanged. |
| C1 | **Pass (local scope)** | No forbidden calls, business DML or leaked raw arguments. |
| C2 | **Pass (local scope)** | Steps-only database still has no `sandbox_jobs`; no fallback after revocation. |

### 7.2 Leftover refresh

- Steps-only suite increased from 14 to 17 passed with zero warnings.
- L1–L2 remain operational smoke checks for the final unified deployment, which the owner deferred.
- The acceptance conclusion remains **Pass (local scope)**.

### 7.3 Deployment follow-up

- L1 and L2 were executed on the retained Quickstart app after the owner rebuilt only the app container as `nexusdesk-quickstart:sandbox-review-1797762252281`. Independent verification confirmed the container was healthy, the database remained at `0114_sandbox_jobs`, and `sandbox_jobs` contained zero rows.
- The deployed gateway smoke used a controlled gateway and a rolled-back transaction; no real billing or production model transport was involved. The browser smoke used bundled Chromium against the retained HTTPS application.
- These checks close the two informational leftovers. The Phase 0 and Phase 1 Linux gates remain open and are unaffected by this evidence.

## 8. Server integration (A/B) sign-off · 2026-12-26

**Trigger**: Completion of A-environment simulation checks (`2026-12-25` A 20/20, closing `IT-2-01..06` and `O-1..O-4`) and B-environment targeted retest (`2026-12-25` `b2412.3`, `scenarios 2d845f571bb64de9` 6/6, `IT-2-06` `non_audit_or_step_writes=0`, closing O-6).

**Conclusion: Pass (A/B server integration scope).**

| Acceptance owner | Role | Date | Scope | Status |
|---|---|---|---|---|
| JackChow | Acceptance Owner | 2026-12-26 | Phase 2 · A & B (`b2412.3` `IT-2-01..07`, zero business side-effects) | **Signed / Passed** |
