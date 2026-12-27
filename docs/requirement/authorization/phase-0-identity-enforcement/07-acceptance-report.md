# Phase 0 — Acceptance report

> Status: Passed — owner signed full acceptance on 2026-12-05
> Date: 2026-12-05 (Asia/Shanghai)
> Basis: [Acceptance plan](05-acceptance-plan.md) and [functional test report](06-test-report.md)
> Acceptance owner and executor: JackChow
> Original regression target: `c225fc2dde8d5c0fa3fbf299b2e060e0efe30afb` plus the working-tree change identified by backend digest `4a5d385e38016578ed84a75d7a9a74a5d8f5c09b2b6a39993943033a79d5c710`.

> Accepted candidate: base HEAD `ecfb007` plus the staged backend binary diff SHA-256 `2237659128930c94217fd113cc8c3c0eb83753b3d5ef95c7ba5e69b7220b89c0`. The scoped rerun passed 135 tests (06 Appendix B) and the full regression passed 420 tests with one documented skip on a fresh database at `0083_authorization_bindings`.

> PR candidate: The same acceptance checks passed after integration synchronization and migration renumbering. See [06 Appendix C](06-test-report.md#appendix-c--integration-based-pr-candidate-2026-12-05) for the base, digest and regression result.

## 1. Scope and preconditions

Acceptance covers the current working-tree candidate using the isolated PostgreSQL 17 test instance, synthetic data and local ASGI routes. It covers trusted identity, owned conversations, resuming and retrying durable runs, query-only Tool enforcement, failure-closed auditing and supported rollback. Existing operational or business approval paths are outside the Runtime Tool grant boundary. Phase 1 and production enablement have separate decisions.

Preconditions and regression status are recorded in [the test report](06-test-report.md#2-execution-summary). All applicable Phase 0 checks passed. No Phase 0 P0/P1 defect remains open in this assessment.

## 2. Functional acceptance

| ID | Decision | Evidence and observation |
|---|---|---|
| A1 | Pass | P0-IT-01. Two authenticated operators exercised matching and mismatched access, forged authority and unresolved history. Ownership denials occurred before protected data or snapshots were returned. |
| A2 | Pass | P0-IT-02. Claim after worker recreation restored the binding. A retry retained identity and scope; an incomplete attempt terminated without calling the runtime or business terminal hook. |
| A3 | Pass | P0-IT-03 and P0-CM-03. The reviewed built-in goes through identity, policy, a durable decision and scoped handler. Disabled entries made no upstream call. The simulated response remained non-executing. |
| A4 | Pass | P0-IT-04. The reviewed ticket query respected existing allowlist and policy rules. All role fixtures denied proposals and writes through Runtime Tools. The test-only viewer without `ticket.read` denied the query with `MISSING_PERMISSION` in both supported modes, without a handler call and with a persisted denial. The administrative approval regression remained idempotent. |
| A5 | Pass | P0-IT-05. Off and shadow tested the same protected access outcome; invalid mode and enforce failed server settings validation. An unavailable ledger prevented dispatch. |
| A6 | Pass | P0-IT-06. Crossed binding scope stopped dispatch. Actual cross-tenant, cross-business, cross-workspace and cross-conversation queries returned no ticket and recorded the applicable scope denial. |

### Manual evidence checks

1. Reviewed the asserted allow and denied ledger shapes. They contain a principal identifier, scope, resource, action, reason, policy version and correlation ID. The sample assertions exclude ticket IDs, arguments and result data.
2. Reviewed the [entry-point inventory](08-implementation-breakdown.md#2-entry-point-inventory-artifact) against composition, route and adapter code. Verified that only the reviewed local ticket query reaches a handler and that simulation validates without transport.
3. Reviewed the server setting and Run API schema. User authority fields are rejected at the HTTP boundary and the caller cannot select an authorization mode.

## 3. Hard gates

| ID | Decision | Evidence |
|---|---|---|
| C1 | Pass | A1–A4 and A6, including named identity denials, guarded read paths, scoped ticket lookups and zero handler calls for invalid dispatch. |
| C2 | Pass | P0-CM-01 and A5. Additive upgrade conserved legacy data; flag rollback preserved binding and audit data and continued to deny. The guarded schema downgrade worked before authorization data and refused data removal afterward. |
| C3 | Pass | P0-CM-02, A3 and A5. Public RunView excludes the binding. Decision evidence contains no credentials or protected payloads. Ledger failure blocks dispatch in both supported modes. |

## 4. Remaining items

| Item | Disposition | Owner / follow-up |
|---|---|---|
| L-01 | Scope boundary. Unreviewed live HTTP, knowledge/memory Tools and proposal/write dispatch remain disabled. | Authorization maintainer, evaluate mappings in a later approved phase. |
| L-02 | Existing formatting debt and documented out-of-scope regression skip are recorded in the test report. | Repository maintainers, track with normal maintenance. |
| L-03 | Production rollout and a committed candidate remain release follow-ups; the owner has accepted the current candidate as a full pass. | Project owner, record the release candidate and any separate enablement approval during rollout. |

## 5. Decision record

| Acceptance owner | Executor | Date | Decision | Evidence |
|---|---|---|---|---|
| JackChow | JackChow | 2026-12-05 | Passed (full acceptance) | [Test report and candidate identity](06-test-report.md) |

The baseline is intended to run with `AGENT_AUTHORIZATION_MODE=off`. Shadow is available for audit-only mode and records the grant evaluator as unavailable. Enforce is rejected throughout Phase 0. This acceptance record grants no high-risk production approval.

Owner signature: JackChow, 2026-12-05.
