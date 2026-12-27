# Phase 0 — Requirements Review

> Status: Historical requirements review. The 2026-12-05 implementation and verification follow-up appears in §10.
> Created: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: Phase 0 suite (01, 02, 03, 04, 05, 08) and [authorization architecture](../../../architecture/authorization/authorization-architecture.md), §§4–7, 10, 12, 14–15; source checkout `e2683e7`.
> Scope: requirement quality and implementation readiness. No code was changed and no tests were executed.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Six P1 findings must be closed first. The suite defines the correct phase boundary, IDs and non-goals, but several core contracts are still template text rather than executable requirements. In particular, the Tool entry-point inventory, the mode/readiness decision table, and the rollback evidence are asserted without being defined as deliverables.

P1 = blocks implementation freeze or makes an acceptance criterion unverifiable. P2 = must be closed before acceptance. P3 = residual risk to record.

## 2. Confirmed alignments

- Status headers honestly state that planning is drafted and implementation/tests have not started.
- Source checkout `e2683e7` is the current repository HEAD; the referenced source files exist; the latest migration is `0081_knowledge_center`, so `0082` is only a proposed revision.
- ID traceability exists at document level: G → US → FR → AC → UT/IT/CM → A. This review challenges the content of those links, not their presence.
- Performance, capacity, CI provenance and traffic volume are explicitly excluded from acceptance gates, consistent with the repository lifecycle rules.
- The scope exclusion for document content, writes, operational execution and organization grants matches architecture §§2 and 14.

## 3. Findings

### P0-RV-01 — FR contracts and user stories are template placeholders [P1]

**Location:** `02-requirements.md:10-14`, `:22-27`, `:34-39`, `:46-51`, `:58-63`, `:70-75`.

**Evidence:** All five user stories use the same sentence pattern. All five FR tables repeat the same Trigger ("Request, worker or administrative operation relevant to this requirement"), Input ("Authenticated server context and durable configuration; model input is untrusted") and Failure ("Deny before protected data is returned; preserve audit correlation without secrets"). FR-1's Output says "Reject all three" without defining the three cases at FR level.

**Impact:** An implementer cannot derive concrete behavior, reason codes or observable outputs from the FRs. Unit tests cannot be written against these contracts.

**Required change:** Rewrite each FR table with a concrete trigger event, named input fields and their trusted source, an output stating the response/state change and denial reason code, and a failure row stating exactly what is written to the ledger. Give each user story a distinct actor and benefit instead of a repeated phrase.

**Verification:** Each AC (`02-requirements.md:90-94`) maps to a unique FR input/output pair without copying the AC sentence; a reviewer can write a unit assertion from the FR alone.

### P0-RV-02 — Test and acceptance cases copy AC text instead of specifying executable cases [P1]

**Location:** `04-test-plan.md:20-24` (UT), `:30-34` (IT), `05-acceptance-plan.md:20-24` (A), compared with `02-requirements.md:90-94` (AC).

**Evidence:** UT case names are only "Validate contract: <goal>" and their expected values are the AC expected values. IT-01–IT-05 and A1–A5 repeat the AC scenarios and expected results verbatim. No case defines input tuples, fixture state, invocation point, or assertion target.

**Impact:** `06-test-report.md` is required to record case ID, node ID, environment, actual outcome and evidence, but the plan supplies no node ID candidates or measurable outcome. Skips and environment gaps would be hard to classify.

**Required change:** For each UT, state the function under test, input values (for example, spoofed principal payload, stale conversation binding, missing scope) and the exact assertion. For each IT, state the HTTP/worker steps and PostgreSQL state to assert. For CM cases, name the query or artifact inspected. Keep the AC/FR trace columns.

**Verification:** No UT/IT row is a verbatim copy of an AC expected value; every row has at least one concrete input and one observable assertion.

### P0-RV-03 — Tool entry-point inventory is a goal, not a defined deliverable [P1]

**Location:** `01-business-goals.md:18` (G3), `02-requirements.md:44` (FR-3), `03-technical-design.md:16` (T3 file row), `08-implementation-breakdown.md:16` (T3), `04-test-plan.md:32` and `:42`.

**Evidence:** G3 and FR-3 name the paths to inventory (normal, HTTP, base runtime, connection/live/Skill test, direct gateway), but the design and breakdown only say "record an entry-point inventory with evidence". No artifact name, schema, owner, or disposition rule is given. CM-03 says "inspect actual reachable query adapters" without enumerating them.

**Impact:** The Phase 0 exit criterion "no reachable Tool execution bypass" (architecture §14) cannot be proven or re-checked when the code changes.

**Required change:** Add a named inventory artifact, either as an appendix to `08` or a dedicated file, with columns: entry point, caller authentication, policy hook, ledger event, disposition (routed / gated / disabled), evidence reference, and reviewer. Add a contract test that enumerates the inventory and fails if a reachable path has no policy and ledger evidence. Define what "disabled or explicitly gated" means for the direct gateway path.

**Verification:** The inventory is reviewed, and the enumerating contract test passes on the target SHA; a new path without policy/ledger evidence fails the test.

### P0-RV-04 — Mode behavior matrix and enforce-readiness gate are undefined [P1]

**Location:** `01-business-goals.md:20` (G5), `02-requirements.md:68` (FR-5), `:80`, `03-technical-design.md:18`, `04-test-plan.md:24` and `:34`, `05-acceptance-plan.md:24`, `08-implementation-breakdown.md:18`; architecture §6.3 and §12.3.

**Evidence:** The design says invalid values fail startup, while FR-5 says invalid and premature enforce are "rejected" without stating when or where. "Phase 0 must reject enforce until Phase 1 is installed and ready" has no definition of readiness. No Phase 0 test covers ledger-write failure, although architecture §12.3 requires fail-closed behavior for protected execution when the required ledger cannot be written.

**Impact:** Two implementations can satisfy the text with different security behavior; AC-5 and A5 cannot be judged consistently.

**Required change:** Add a decision table covering `off`, `shadow`, `enforce` against L0–L3 and the failure cases (missing principal, scope mismatch, policy error, ledger failure). State one authoritative rejection point for invalid mode values. Define the readiness condition as an explicit server-side state tied to Phase 0 acceptance plus Phase 1 migration and reviewed seed, and state how Phase 1 transitions out of it. Add ledger-failure cases to the Phase 0 test plan.

**Verification:** AC-5, IT-05 and A5 enumerate the matrix rows and assert one outcome per row; the rejection point is described in exactly one way across 02/03/04/05/08.

### P0-RV-05 — Rollback evidence does not exercise migration rollback [P1]

**Location:** `03-technical-design.md:41`, `04-test-plan.md:40` (CM-01), `05-acceptance-plan.md:35` (C2); architecture §6.2:302-307.

**Evidence:** C2 claims "Additive migration and safe rollback retain data", but CM-01 only upgrades a populated database and rolls the mode back. No case performs a migration downgrade or distinguishes the pre-grant destructive downgrade from the post-grant export/retention path allowed by architecture §6.2.

**Impact:** Acceptance could pass while the actual migration rollback behavior is unknown.

**Required change:** Define two rollback paths: flag-only rollback that retains grant rows and audit history, and destructive downgrade permitted only before any production grant is written or after an approved export. Add a CM case for a populated database that asserts row counts and audit retention after flag rollback, and a guarded downgrade case for the permitted window.

**Verification:** C2 cites a named CM case that actually performs the migration path and records the observed data state.

### P0-RV-06 — Tenant isolation and decision-record content are mandatory but untested [P1]

**Location:** `02-requirements.md:84` (NFR), `:90-94` (AC), `04-test-plan.md:41` (CM-02), `05-acceptance-plan.md:34` (C1); architecture §12.1 and §15.

**Evidence:** AC-1 spoofs user/scope but no case uses a second tenant or a second business/workspace. CM-02 checks only that credentials and internal authority payloads are not exposed. The required decision-record fields in architecture §12.1 (principal, scope, resource, action, decision, reason code, matched grant IDs, version, correlation ID) are not asserted anywhere.

**Impact:** Hard gate C1 has no evidence path, and an audit record missing authorization context would not be detected.

**Required change:** Add AC-6, IT-06 and A6 using a two-tenant/two-workspace fixture, expecting denial with no handler execution. Define the required ledger/decision fields in FR-3 and assert their presence in CM-02.

**Verification:** Cross-tenant and cross-business/workspace negative cases deny, and a sampled ledger row contains every required field without secrets or payload data.

### P0-RV-07 — Ownership backfill uses undefined evidence [P2]

**Location:** `03-technical-design.md:25`, `08-implementation-breakdown.md:14`.

**Evidence:** "Only backfill ownership from reliable server evidence" is required, but no source precedence, conflict rule or test case is defined.

**Impact:** Historical conversations may be assigned inconsistently, approaching the prohibited "first reader owns it" behavior.

**Required change:** List accepted evidence sources and precedence, state that unresolved rows remain unowned, and add a CM case that verifies unowned rows are not claimed after a protected read.

**Verification:** Backfill rule is documented and the CM case passes on a populated fixture.

### P0-RV-08 — "No new infrastructure" conflicts with security/audit persistence [P2]

**Location:** `01-business-goals.md:28`, `02-requirements.md:84`.

**Evidence:** Both exclude new infrastructure while the same documents require ownership columns, a durable principal payload and security/audit persistence as control-plane operations.

**Impact:** Reviewers can disagree on whether additive tables are in scope.

**Required change:** State that "no new infrastructure" means no new service or deployment; additive tables in the existing PostgreSQL database are explicitly in scope.

**Verification:** Scope section contains the explicit clarification.

### P0-RV-09 — Undefined terms and an unapproved timing constant [P2]

**Location:** `03-technical-design.md:18` (L2), `02-requirements.md:62` (Profile allowlist), `:80` (30-minute expiry).

**Evidence:** L2, Profile and ExecutionPolicy are used without definitions in the phase suite; the 30-minute context expiry is labelled "a design default, not an owner-approved constant" but remains in the requirements.

**Impact:** Implementers must consult the architecture to interpret FR-4/FR-5, and tests may hard-code an unapproved value.

**Required change:** Add a short glossary for L0–L3, ExecutionPolicy, Profile and INVOKE. Either obtain owner approval for the 30-minute value or make it a configurable fixture value with no production default asserted by tests.

**Verification:** No test depends on an unapproved constant; all terms used in FRs appear in the glossary.

## 4. Remediation order

1. Close RV-01 and RV-02 together: contracts first, then UT/IT/A cases derived from them.
2. Produce the entry-point inventory artifact for RV-03 before finalizing T3.
3. Add the mode matrix and readiness definition for RV-04 before freezing FR-5.
4. Add rollback and isolation cases for RV-05 and RV-06 to 04 and 05.
5. Clean up RV-07, RV-08 and RV-09 in the same revision pass.

## 5. Re-review checklist

- [x] All six P1 findings have revised document locations and named verification cases; see §10 and the current 08 inventory.
- [x] No FR/UT/IT/A row is a verbatim copy of another row's expected value.
- [x] Entry-point inventory artifact exists and is referenced by T3 and CM-03; implementation evidence is recorded in 08 and 06.
- [x] Mode decision table exists and AC-5/IT-05/A5 reference its rows; NEW-01 is corrected in the glossary and mode table.
- [x] C2 cites a migration rollback case, not only a flag rollback.
- [x] Cross-tenant/cross-workspace denial and decision-record fields have AC and IT coverage.
- [x] RV-03 inventory rows carry exact module:function evidence, a named implementation reviewer and a final disposition (08 §2).
- [x] NEW-01 L3 glossary and mode-table layer labels match architecture §4.1.

## 6. Notes

- This document is a requirements review, not test or acceptance evidence. Execution is now recorded in [06](06-test-report.md) and [07](07-acceptance-report.md); those reports provide the current test and acceptance evidence.
- The single-owner acceptance model in `05-acceptance-plan.md:10` is retained as a repository convention; independent review of hard gates C1–C3 is recorded as a residual risk, not as a finding that changes the agreed process.

## 7. Revision follow-up

The planning documents were revised on 2026-12-04 to address the findings above: concrete FR contracts and reason codes, executable UT/IT/CM/A cases, the entry-point inventory appendix and contract check, the mode/readiness matrix, migration rollback paths, isolation/decision-record coverage, ownership evidence precedence, scope clarification and glossary were added to `01`–`05` and `08`. A formal re-review was completed on 2026-12-04; the disposition and residual gates are recorded in §8.

## 8. Review disposition and sign-off

| Item | Record |
|---|---|
| Reviewer | JackChow |
| Review date | 2026-12-04 |
| Review outcome | Reviewed; not approved for implementation freeze until the residual gates below are closed. |
| P1 closure | RV-01, RV-02, RV-04, RV-05 and RV-06 are closed. RV-03 is structurally closed but not evidenced. |
| P2 closure | RV-07 is covered by P0-IT-01 rather than a new CM case; RV-08 is closed; RV-09 is open only for the L3 definition below. |

Residual gates before implementation freeze:

1. RV-03 — complete `08-implementation-breakdown.md:22-35` with exact `module:function` evidence, a named reviewer per row and a final routed/gated/disabled disposition; rerun the inventory contract check on the target SHA.
2. NEW-01 — `02-requirements.md:18` defines L3 as the ledger/side-effect boundary. Architecture §4.1 defines L3 as data scope. Correct the glossary and the mode table at `02-requirements.md:78-83`, which currently omits L3.
3. RV-09 residual — the configurable expiry change is closed; no owner approval of a production duration is required while tests use a controlled fixture.

Signature: JackChow, 2026-12-04.

## 9. Implementation coordination — round 1 (2026-12-04)

The requirements agent inspected actual source entry functions at checkout `c225fc2`. NEW-01 is corrected: L3 is handler data scope, ledger is cross-cutting. RV-03 has concrete baseline functions and target dispositions in 08; final code/ledger/test evidence remains an implementation deliverable and acceptance gate rather than a reason to prevent coding. Phase 0 enforce is unconditionally rejected, and successful ready-enforce is assigned to Phase 1. The unsafe paths may be explicitly disabled, while pure simulation remains available. These clarifications permit implementation to proceed; they do not constitute acceptance or test evidence. Historical review and signatures above remain unchanged.


## 10. Implementation follow-up (2026-12-05)

The implementation review closed the planning findings through concrete dispatch
evidence, the off/shadow settings matrix, populated and guarded migration
fixtures, durable decision records, same-scope ownership evidence, and isolated
runtime and ticket fixtures. L3 denotes handler/data-scope enforcement.
The historical verdict and signed disposition above describe the original planning
revision. The §5 checklist reflects implementation closure as of 2026-12-05. The [entry-point inventory](08-implementation-breakdown.md),
[test report](06-test-report.md) and [acceptance record](07-acceptance-report.md)
carry the current result.
