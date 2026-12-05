# Phase 1 — Requirements Review

> Status: Reviewed; implementation and tests not started. Phase 1 depends on Phase 0 acceptance. Residual pre-implementation gates are recorded in §8.
> Created: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: Phase 1 suite (01, 02, 03, 04, 05, 08) and [authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§4–7, 10, 12, 14–15; source checkout `e2683e7`.
> Scope: requirement quality and implementation readiness. No code was changed and no tests were executed.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Six P1 findings must be closed first. The phase correctly narrows the first grant slice to reviewed read queries, but it does not identify the reviewed slice, does not define the immutable/live state boundary, and does not convert the architecture's shadow and rollback criteria into testable acceptance cases.

P1 = blocks implementation freeze or makes an acceptance criterion unverifiable. P2 = must be closed before acceptance. P3 = residual risk to record.

## 2. Confirmed alignments

- Status headers honestly state that planning is drafted and implementation/tests have not started, and acceptance explicitly depends on Phase 0.
- The exact Tool key grammar in `03-technical-design.md:14` matches architecture §5.1: lowercase ASCII, `tool:` type prefix, dot-separated `[a-z0-9_-]+` segments, no normalization or wildcards.
- Deny precedence, ROLE/USER-only subjects and the partial-unique active-grant index are consistent with architecture §§4.3 and 6.2.
- The R1–R4 reality register in `08-implementation-breakdown.md:24-38` correctly records built-in Tool identity, existing snapshots, candidate data that is not yet a Tool, and deferred scope.
- Migration `0083` is presented as a proposal after the observed head `0081_knowledge_center`; no migration is claimed to exist.
- Query-only scope, exclusion of document content, and the `INVOKE` clarification are consistent with the approved architecture and owner decision.

## 3. Findings

### P1-RV-01 — FR contracts and test cases are template placeholders [P1]

**Location:** `02-requirements.md:10-14`, `:22-27`, `:34-39`, `:46-51`, `:58-63`, `:70-75`; `04-test-plan.md:20-24`, `:30-34`; `05-acceptance-plan.md:20-24`.

**Evidence:** All user stories repeat the same sentence pattern. All FR tables repeat the same Trigger, Input and Failure rows. UT case names are only "Validate contract: <goal>", and their expected values are copies of the AC expected values. IT-01–IT-05 and A1–A5 repeat the AC text verbatim.

**Impact:** FR-2 does not define the concrete duplicate scope, subject types, expiry transition or audit fields an implementation must satisfy; FR-3 does not name the five cumulative checks it requires. The 06 report cannot record meaningful node IDs or assertions from this plan.

**Required change:** Rewrite each FR with concrete inputs, outputs and denial reason codes. For FR-1, define malformed, ambiguous, duplicate and disabled-key cases. For FR-2, define duplicate-active-row scope, ROLE/USER subject validation, DENY precedence, expiry transition and audit fields. For FR-3, list the five checks in evaluation order. Then rewrite UT/IT/A rows with input tuples, invocation points and assertions while keeping the trace columns.

**Verification:** No UT/IT/A row is a verbatim copy of an AC expected value; each row has at least one concrete input and one observable assertion.

### P1-RV-02 — The reviewed exact allowlist is not in the requirements [P1]

**Location:** `01-business-goals.md:17`, `02-requirements.md:32`, `03-technical-design.md:15`, `08-implementation-breakdown.md:15`; architecture §5.1.1.

**Evidence:** The documents repeatedly require "a reviewed exact allowlist" and "seed only a reviewed exact allowlist", but no appendix lists resource keys, subject roles, effects, conditions, approvers or effective dates. Architecture §5.1.1 lists four candidate mappings with explicit conditions, including unregistered alert Tools and sample status, but those conditions are not carried into the requirements. AC-2 says "Seed twice" without a seed artifact, and AC-3 refers to a proposal/write/approval Tool without a fixture definition.

**Impact:** No one can determine which grants may be seeded, and the seed-related test cases are not reproducible.

**Required change:** Add an appendix table with columns: business-readable resource key, Registry name or built-in module ID, Registry UUID/internal reference, allowed subject roles, effect, expiry, read-only review evidence, approver and effective date. Mark each architecture candidate as included or excluded with a reason. Define the seed artifact path and the negative Tool fixture used by AC-3.

**Verification:** The seed CLI can be run twice against the appendix with the AC-2 expectations; AC-3 has a defined negative fixture.

### P1-RV-03 — Snapshot immutability conflicts with live revalidation; tenant revision is undefined [P1]

**Location:** `02-requirements.md:56` and `:62` (FR-4), `03-technical-design.md:17`, `:25`, `:29`, `08-implementation-breakdown.md:17`; architecture §§10.1–10.3 and 6.2.

**Evidence:** FR-4 requires checking current role/grant/config/resource state before every protected call, while architecture §10.3 requires revalidation when the relevant version has changed and uses an immutable per-run snapshot. The design says to check an "authoritative PostgreSQL revision" in the same decision transaction, but the only version field in architecture §6.2 is a per-grant `policy_version`; no tenant revision record or storage location is defined. "No baseline on UI open" is not reconciled with Phase 0 G1's conversation ownership binding.

**Impact:** Implementers may either make the snapshot authoritative and miss revocations, or bypass it entirely and break immutability. AC-4 cannot assert which state is read.

**Required change:** Define the immutable fields (principal, tenant/business/workspace, assistant version, conversation/run references) and the live fields (role/grant/config/resource status). State where the tenant revision is stored, how it is incremented atomically with grant changes, and how it is compared with the run snapshot. Clarify that conversation ownership binding and authorization baseline creation are distinct events.

**Verification:** AC-4 enumerates role change, grant revocation, config change, resource disablement and concurrent-run cases with the expected source of truth for each.

### P1-RV-04 — Grant administration trust boundary and audit are not tested [P1]

**Location:** `03-technical-design.md:15`, `02-requirements.md:32`, `:84`, `04-test-plan.md:41`, `05-acceptance-plan.md:36`; architecture §6.2:262 and §13.

**Evidence:** The design describes an "admin-authenticated idempotent CLI", but no AC or IT covers an unauthenticated or non-admin invocation. FR-2 mentions audit without naming `audit_records` or required fields. No case verifies DENY precedence across simultaneous ROLE and USER grants, or that expired ACTIVE rows are transitioned to EXPIRED before replacement inserts.

**Impact:** An authorization-management path could accept untrusted callers or leave unaudited grant changes, which would undermine the entire grant model.

**Required change:** Add AC/IT cases for rejected non-admin seeding, `audit_records` content, ROLE-versus-USER DENY precedence, and expired ACTIVE row transition before replacement. Define the required audit fields in FR-2.

**Verification:** Negative admin cases deny and produce no grant rows; positive cases write an audit row with actor, subject, resource, action, effect and reason.

### P1-RV-05 — Shadow, cutover and rollback criteria are not converted into acceptance cases [P1]

**Location:** `01-business-goals.md:20` (G5), `02-requirements.md:68` (FR-5), `:94` (AC-5), `05-acceptance-plan.md:24`, `:35` (C2); architecture §6.3 and §6.2:302-307.

**Evidence:** "Unsafe new allows", "shadow preserves existing outcome" and "rollback removes L2 only" are not defined. The architecture's mismatch taxonomy—unexplained new allow, principal/scope mix-up, bypass versus explainable extra deny—is not present in the requirements. No representative scenario list is given for the advisory five-business-day cycle. C2 again claims migration rollback while CM-01 only rolls the mode back.

**Impact:** Cutover and rollback can be declared successful without demonstrating the safety properties that justify them.

**Required change:** Add a mismatch taxonomy and a named scenario set covering positive, negative, cross-user, cross-business/workspace, disabled Tool and expired-context cases. Define flag-only rollback with grants/audits retained, and the guarded destructive downgrade path. Add a migration rollback case and cite it from C2.

**Verification:** AC-5/IT-05/A5 assert each mismatch category; C2 cites a case that performs the migration path and records retained rows.

### P1-RV-06 — Grant isolation lacks cross-tenant and cross-business negative cases [P1]

**Location:** `02-requirements.md:84` (NFR), `:90-94` (AC), `05-acceptance-plan.md:34` (C1); architecture §15.

**Evidence:** The NFR makes tenant/business/workspace isolation mandatory, but no AC uses a second tenant or workspace. A grant valid in tenant A must not authorize the same resource key in tenant B, yet that case is absent.

**Impact:** Hard gate C1 lacks evidence specific to the grant layer.

**Required change:** Add AC-6, IT-06 and A6 with a two-tenant fixture and an identical resource key granted only in tenant A. Expect denial, no handler execution and a decision record scoped to tenant B.

**Verification:** The negative case denies and the decision record contains the correct tenant/business/workspace fields.

### P1-RV-07 — Named new modules do not match the Files column [P2]

**Location:** `03-technical-design.md:14-18`, `08-implementation-breakdown.md:14-18`.

**Evidence:** The Change rows and task deliverables name new `authorization/resources.py`, `authorization/repository.py`, `authorization/service.py` and an authorization payload in `repository.py`, but the Files column points to `tool_gateway/registry.py`, `business_tools/platform_tools.py`, `agent_runtime/repository.py` and `tool_gateway/ledger.py` as if those were the implementation files.

**Impact:** Task estimates and code review scope will be wrong.

**Required change:** List the actual new module paths in the Files column and keep existing files only as integration points in a separate column or note.

**Verification:** Every T1–T5 row names the file an implementer will create or modify.

### P1-RV-08 — Built-in Tool identity is not reconciled with the resource key grammar [P2]

**Location:** `03-technical-design.md:14` and `:25`, `08-implementation-breakdown.md:26` (R1); architecture §§5.1 and 5.1.1.

**Evidence:** The adapter validates `tool:[a-z0-9_-]+(?:\.[a-z0-9_-]+)+$`, but R1 says built-in contributions may have no Registry UUID and will use "stable module ID plus invocation name and version". No canonical format for that composite identifier is defined, and no rule states how a version change affects an existing grant.

**Impact:** Built-in Tools may be ungrantable, or grants may silently follow a version that changed their behavior.

**Required change:** Define the canonical built-in resource key, its mapping fields and its version field. State whether version is part of the grant identity or a reviewed migration, and add a contract check that every active grant resolves to exactly one active Tool.

**Verification:** The appendix from RV-02 includes built-in Tools with resolvable keys; AC-1 covers version-change and unresolved-key cases.

### P1-RV-09 — Context expiry constant is not approved but affects test fixtures [P2]

**Location:** `02-requirements.md:80` (Configuration), `:93` (AC-4).

**Evidence:** The 30-minute per-run validity is labelled "a design default, not an owner-approved constant", while AC-4 requires expired/stale authority to be rejected.

**Impact:** A test cannot assert expiry without choosing an unapproved value.

**Required change:** Obtain owner approval for the constant or make it a configurable fixture value with a fixed test value distinct from any production default.

**Verification:** No test depends on an unapproved production constant.

### P1-RV-10 — Negative Tool fixture for AC-3 is undefined [P2]

**Location:** `02-requirements.md:92` (AC-3), `04-test-plan.md:32` (IT-03).

**Evidence:** AC-3 requires testing a proposal/write/approval Tool, but the environment section only creates two users, businesses, roles, disabled resources and expired records. No write or proposal Tool fixture is defined.

**Impact:** The most important negative case in the query-only boundary cannot be executed as written.

**Required change:** Define a synthetic Tool with a non-read manifest, a write-capable handler stub and a proposal path, and assert denial with no handler execution in off, shadow and enforce modes.

**Verification:** IT-03 names the fixture and asserts zero handler invocations for all three modes.

## 4. Remediation order

1. Close RV-01 and RV-02 together: contracts, allowlist appendix, then executable cases.
2. Define the snapshot/revision contract for RV-03 before writing grant evaluation code.
3. Add RV-04, RV-05 and RV-06 cases to 02, 04 and 05.
4. Correct module paths and built-in identity for RV-07 and RV-08 in 03 and 08.
5. Settle expiry and fixtures for RV-09 and RV-10 before freezing the test plan.

## 5. Re-review checklist

- [ ] All six P1 findings have revised document locations and named verification cases — RV-02 approval evidence remains pending (§8).
- [ ] The reviewed allowlist appendix exists with conditions and a negative fixture; approver, effective date and mapping evidence are still pending (§8).
- [x] Immutable snapshot fields and live revalidation fields are explicitly separated.
- [x] Grant administration denial and `audit_records` assertions have AC/IT coverage.
- [x] Shadow mismatch taxonomy and rollback paths have AC/IT/A coverage.
- [x] Cross-tenant grant denial and decision-record fields have AC/IT coverage.
- [x] 03 and 08 Files columns name the modules actually created.
- [ ] RV-08 built-in key format and version field are aligned between 03, 02 and the 08 appendix.
- [ ] NEW-01 L3 glossary matches architecture §4.1.

## 6. Notes

- This document is a requirements review, not test or acceptance evidence. `06-test-report.md` and `07-acceptance-report.md` remain uncreated until execution.
- Phase 0 findings are tracked separately in `../phase-0-identity-enforcement/09-requirements-review.md`; closing them is a prerequisite for Phase 1 acceptance, not for this review.
- The single-owner acceptance model in `05-acceptance-plan.md:10` is retained as a repository convention; independent review of hard gates C1–C3 is recorded as a residual risk.

## 7. Revision follow-up

The planning documents were revised on 2026-12-04 to address the findings above: concrete FR contracts and reason codes, executable UT/IT/CM/A cases, the exact-key allowlist appendix and non-read fixture, immutable/live state boundary and tenant revision contract, admin trust boundary/audit coverage, shadow mismatch taxonomy, rollback paths, isolation coverage, module paths, built-in identity and configurable test expiry were added to `01`–`05` and `08`. The allowlist still requires final mapping evidence, approver and effective-date entries before seeding; this is an explicit pre-implementation gate, not test evidence. A formal re-review was completed on 2026-12-04; the disposition and residual gates are recorded in §8.

## 8. Review disposition and sign-off

| Item | Record |
|---|---|
| Reviewer | JackChow |
| Review date | 2026-12-04 |
| Review outcome | Reviewed; not approved for implementation freeze until the residual gates below and the Phase 0 gates are closed. |
| P1 closure | RV-01, RV-03, RV-04, RV-05 and RV-06 are closed. RV-02 is structurally closed but approval evidence is pending. |
| P2 closure | RV-07, RV-09 and RV-10 are closed. RV-08 is partially closed pending key/version alignment; NEW-01 is open. |

Residual gates before implementation freeze:

1. RV-02 — complete `08-implementation-breakdown.md:26-34` with exact Registry UUID/module evidence, subject/effect/condition, approver and effective date, and create or name the versioned `allowlist.yaml`. Rows marked pending/excluded cannot seed.
2. RV-08 — align the built-in canonical key `tool:<stable_module_id>.<invocation_name>` in `03-technical-design.md:26` and `08-implementation-breakdown.md:40` with the internal IDs at `08:28-29`; add a version field to the appendix because AC-1 requires `RESOURCE_VERSION_MISMATCH` coverage.
3. NEW-01 — `02-requirements.md:18` defines L3 as the ledger/side-effect boundary. Architecture §4.1 defines L3 as data scope. Correct the glossary.
4. Phase 0 residual gates in `../phase-0-identity-enforcement/09-requirements-review.md:§8` remain prerequisites.

Signature: JackChow, 2026-12-04.

## 9. Development kickoff (2026-12-05)

Phase 0 merged to integration at `2ada9dd` via PR #207. The dependency has a
local acceptance record and a successful PR CI run. Phase 1 starts from that
integration commit with `0083_authorization_bindings` as the migration head.

NEW-01 is corrected in the requirements glossary. The [proposed seed
manifest](allowlist.yaml) and the [implementation breakdown](08-implementation-breakdown.md)
record the Phase 0 ticket mapping and proposed version. JackChow approved the ticket row effective 2026-12-05, closing the RV-02 approval gate for that row. No pending row is eligible for seed.
