# Phase 4 — Governance acceptance report

> **Status** — **Fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)** — see [§ Owner acceptance verdict — Phase 4 fully accepted (2026-12-08)](#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08). A1–A4 and applicable C1–C3 passed functional acceptance in the synthetic scope and were independently reproduced. Production activation is a separate approval and is not granted by this verdict.
> **Executed** — 2026-12-08 (Asia/Shanghai) by Codex as development self-verification.
> **Basis** — [Acceptance plan](05-acceptance-plan.md), [approved T0 policies](03-technical-design.md#approved-t0-policies-2026-12-08), [test report](06-test-report.md) and [runbook](emergency-runbook.md).

## 1. Candidate and environment

The candidate is the local `feat/authorization-phase-4-governance` working tree on integration `6f95a2540096ac3079e55a5ff0bc82d08b0e343e`, content SHA-256 `68b34c02821bc5b8d98e8fdab14952093601c78bf123e7b3ee67f684cb4e9951`. The hash identifies the working-tree content exercised by the final local tests. The acceptance environment used disposable PostgreSQL 17.11 with Alembic head `0095_governance_review`, authenticated FastAPI synthetic workspaces and local Chromium with controlled API responses. The emergency drill supplied separate fixture identities and an injected verifier. The [executed evidence](06-test-report.md#4-integration-cases) supports the gates below.

## 2. Functional acceptance

| Gate | Technical verdict | Actual outcome |
|---|---|---|
| A1 / AC-1 | **Pass** | Keyset pagination returned every visible tied row once. The diagnostic query used the intended scoped index. Foreign and nonexistent probes had the same response. Scoped JSON/CSV exports contained only the documented metadata. An unavailable audit write withheld the export. [IT-01 and CM-02](06-test-report.md#4-integration-cases) |
| A2 / AC-2 | **Pass** | The second write fault left zero new grants and the original revision, with one failed audit outcome. A clean concurrent repeat produced two grants, one revision increase and one idempotent result. Fresh evaluation observed the new revision. A previous preview and a Shadow preview both denied. A duplicate with a different validity period returned a conflict. An identical grant reported a no-op. A Knowledge batch advanced its workspace ACL revision once. [IT-02](06-test-report.md#4-integration-cases) |
| A3 / AC-3 | **Pass for the reviewed fixture** | The reviewed Ticket Lookup evaluator agreed for equal observations and produced explicit reason differences for changed observations. The read-only simulator used no Tool transport. Cross-scope requests were unavailable. Repeated-denial, broad-grant, readiness, directory projection and emergency-use alerts each coalesced to one record per trigger/window. [IT-03 and IT-04](06-test-report.md#4-integration-cases) |
| A4 / AC-4 | **Pass for the synthetic drill** | The application registered injected adapters and completed the workflow through authenticated HTTP sessions and its internal use hook. Separate fresh-auth actors requested and approved an exact intent. Two concurrent attempts yielded exactly one successful use. Self-approval, wrong version and approver review denied. Exact use wrote an alert and correlated evidence, then the independent actor appended review. An alert write failure rolled back use. The clock-based expiry and explicit revocation denied later use. PostgreSQL protected event history from rewriting. [IT-04](06-test-report.md#4-integration-cases) |

## 3. Hard gates and operator checks

| Gate | Technical verdict | Evidence |
|---|---|---|
| C1 — Isolation and denied side effects | **Pass** | A workspace delegate could act in the enrolled workspace. The separate workspace, service credential, withdrawn assignment, self-delegation, role-based self-expansion and delegated organizational ACL revocation were refused. The browser captured the intended scope and confirmed idempotent retry behavior. [Delegation and console](06-test-report.md#4-integration-cases) |
| C2 — Migration and rollback | **Pass** | New lanes defaulted Off. Enforce emergency startup required both adapters. Shadow data could not authorize commit. The disposable database upgraded from empty and from a populated legacy parent. The downgrade retained older decision rows and refused to delete emergency history. The incremental review migration retained pre-existing quota and emergency evidence. [CM-01](06-test-report.md#5-common-checks) |
| C3 — Audit and sensitive data boundaries | **Pass** | The sampled ledger recorded explicit contract fields, actual matches and correct scope/revision. Export dropped private data. Audit and alert faults failed closed. Emergency use joined the decision and management audit by the generated use reference. [CM-02 and IT-04](06-test-report.md#5-common-checks) |

The local browser verified operator-facing preview, confirmation and retry. The backend drill used separate synthetic identities. Both checks provide development self-verification evidence for a single acceptance owner.

## 4. Open production items

These items are release prerequisites and do not block the stage-acceptance verdict recorded in §7. They remain open at the time of acceptance.

| ID | Item | Owner and timing |
|---|---|---|
| L1 | Bind the live emergency verifier and protected host adapter. Confirm the database writer's DDL boundary, approval pool, reviewer and notification destination. Bind final grant validation to the protected effect boundary. | Authorization maintainer and deployment owner, before emergency activation. The lane stays Off. |
| L2 | Record the retention owner, physical purge and hold rules, and production rollout parameters. | Data-retention owner to be designated by the project owner, before allowing purge. |
| L3 | Core-maintainer review of the authorization changes and migrations for integration. | Project owner or designated maintainer, before merge. |
| L4 | The release supports one configured pilot workspace. Multi-workspace rollout needs an approved enrollment and scope model, updated C1 criteria, and crossed-workspace coverage for every governance lane. | Authorization maintainer, before enabling another workspace. |

## 5. Review follow-up

The reviewed candidate retained the synthetic phase scope. All seven findings in [11-code-review-findings.md](11-code-review-findings.md) were closed before this verdict; the [review remediation trace](06-test-report.md#9-review-remediation-trace) records the rolling discovery boundary, factory startup behavior, single-use evidence and continued single-workspace rollout scope.

## 6. Single acceptance record

| Acceptance owner | Executor | Date | Candidate and conclusion |
|---|---|---|---|
| JackChow | Codex | 2026-12-08 (Asia/Shanghai) | Fully accepted by the owner in §7. Evidence: A1–A4 and C1–C3 passed in the synthetic scope; the candidate and working-tree fingerprint are in §1. Production activation approval is a separate record. |

<a id="owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08"></a>

## 7. Owner acceptance verdict — Phase 4 fully accepted (2026-12-08)

Acceptance owner **JackChow** recorded the final verdict on 2026-12-08 (Asia/Shanghai). This closes the stage-acceptance gate for the candidate verified in §1 and in the [test report](06-test-report.md). The verdict covers the owner-approved synthetic scope; it is not a production activation approval and does not assert that the release items in §4 are complete.

| Field | Record |
|---|---|
| Verdict | **Fully passed** — Phase 4 Governance (A1–A4 and C1–C3) |
| Acceptance owner | **JackChow** |
| Date | 2026-12-08 (Asia/Shanghai) |
| Candidate | `feat/authorization-phase-4-governance` working tree; 41 backend/frontend files, content SHA-256 `68b34c02821bc5b8d98e8fdab14952093601c78bf123e7b3ee67f684cb4e9951`; Alembic head `0095_governance_review` |
| Runtime basis | 20 Phase 4 tests, 111 targeted PostgreSQL regression tests and 2 Chromium cases passed; `ruff check`, architecture gate, frontend `typecheck` / `check:i18n` (4,235 keys × 4 locales) / `build` passed; independently reproduced after remediation |
| Gate outcome | A1 / A2 / A3 / A4 and C1 / C2 / C3 **passed** in the synthetic scope; no open P0/P1 stage-acceptance finding |
| Review disposition | RV4-01 through RV4-07 **closed** with evidence in [11 §4](11-code-review-findings.md#4-owner-verdict-2026-12-08); review remediation trace in [06 §9](06-test-report.md#9-review-remediation-trace) |
| Scope decision | Technical acceptance covers the approved synthetic scope only. Broader policy-family simulation, live emergency adapters and multi-workspace enrollment are outside this verdict. |
| Open production items | L1–L4 in §4 remain open as release prerequisites and are **not** stage-acceptance blockers. |
| Production activation | **Not granted by this verdict**; separate approval. All four governance lanes remain disabled by default in the shipped configuration. |

Acceptance owner signature: JackChow, 2026-12-08.
