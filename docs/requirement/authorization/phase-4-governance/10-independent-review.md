# Phase 4 — Governance: Independent Review

| Item | Value |
|---|---|
| Review target | [Phase 4 requirements suite](01-business-goals.md) — `01`, `02`, `03`, `04`, `05`, `08`, `09` |
| Review type | Independent requirements and architecture-alignment review |
| Review date | 2026-12-05 (Asia/Shanghai) |
| Reviewer | WorkBuddy (independent review); requirements-review sign-off recorded 2026-12-05 in `09` |
| Baseline | [Authorization architecture V2.0](../../../architecture/authorization/authorization-architecture.md), [architecture review](../../../architecture/authorization/authorization-architecture-review.md), [delivery plan](../future-planning-backlog.md), [roadmap README](../README.md) |
| Code baseline | `origin/integration` at `c2adbd3` (#208); migration head `0084_authorization_grants`; local HEAD `39a2413` |
| Scope | Requirement quality, traceability, and deviation from the approved architecture / delivery plan. No code was changed and no tests were executed. |

> This document is an independent review of the phase suite. It is not test, development, or acceptance evidence, and does not replace [`09-requirements-review.md`](09-requirements-review.md) (the owner's requirements-review and disposition record) or the future `06`/`07` reports. Systemic findings CP-RV-01…CP-RV-10 shared by all four new phases are recorded in [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).
>
> **Independent review status (Round 3, 2026-12-05):** Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze. See [§10](#10-round-3-verification-2026-12-05-post-rv2-remediation) for the post-RV2 dispositions and new findings. Sections 1–8 are the preserved Round 1 record and §9 the Round 2 record; both are superseded as the current status by §10.
>
> **Requirements review decision (2026-12-05, recorded after this independent review):** **Requirements review passed — development authorized**, requirements review owner JackChow. The owner's decision in [`09` Requirements review sign-off record](09-requirements-review.md#requirements-review-sign-off-record-2026-12-05) closes the requirements-review / freeze gate and authorizes development to start; the independent "still not ready for implementation freeze" recommendation is resolved for that gate only, and its findings are carried into development rather than waived. Sections 1–10 are preserved unchanged as technical history; this sign-off is not an acceptance verdict, not test or acceptance evidence, and does not authorize production activation.

## 1. Verdict

**Not ready to be frozen as an implementation baseline.** Seven P1 findings and five P2/P3 findings must be closed first.

This suite has the most concrete single assertion of the four ("handler call count remains zero" in AC-3), correctly acknowledges that Phase 1 already delivered authenticated management and decision records, and keeps emergency mode independently gated and disabled by default. However, its break-glass requirement is weaker than the architecture: "Separate requester and approver **where required by the approved workflow**" makes explicit approval conditional, while §12.4 and the delivery plan require strong authentication, immutable audit, alerting and independent review. The decision explorer design assumes `business_id`/`workspace_id` leading filters on a table that has only `correlation_id`, `tenant_id`, a JSONB `decision` payload and `created_at`, and the existing ledger hard-codes `matched_grant_ids: []`. FR-2 also embeds an undecided atomicity choice as a requirement while AC-2 asks to verify "the documented transaction semantics" that the suite never documents.

Severity: **P1** = blocks implementation freeze, makes an acceptance criterion unverifiable, or weakens a security invariant. **P2** = must be closed before acceptance. **P3** = residual risk or documentation defect to record.

## 2. Confirmed alignments

- `01:9` "Phase 1 includes authenticated management and decision records" — verified: `0083_authorization_bindings.py:16-25` creates `authorization_decision_records`, `authorization/ledger.py` writes decision payloads, and `applications/customer_service/grant_routes.py` provides authenticated grant management. Consistent with architecture §6.2 ("Grant creation ... require an authenticated administrative actor and write to the existing management audit store") and the AUTH-12 resolution that a minimal management API is required earlier than Phase 4.
- `02:13` (FR-1) "Reuse existing management audit and authorization decision storage ... distinguish management mutations from execution decisions" — consistent with architecture §12.1's reuse table and its rule "do not create a duplicate general audit store".
- `02:19` (FR-2) preview bound to scope, canonical batch and revision; stale preview rejected; idempotent retry; actor and outcomes recorded — consistent with delivery plan P4-T02 ("dry-run impact preview, bounded bulk mutation, confirmation, idempotency and audit", "preview/commit stale-revision tests").
- `02:25` (FR-3) "Use the same evaluator and revision semantics for offline comparison ... emit bounded, scope-safe alerts" — consistent with architecture §6.3 ("Do not maintain two independent long-term policy sources") and delivery plan P4-T03 ("read-only comparison using the same evaluator as runtime, with explicit snapshot/revision provenance").
- `02:43` (AC-3) "reasons match live evaluation and **handler call count remains zero**; duplicate alerts are coalesced" — a concrete, executable assertion; consistent with delivery plan P4-T03 "no handler dispatch from simulation, verify reason parity".
- `02:31` (FR-4) binds "exact reason, resource, tenant, scope, validity and approval", immediate revoke, and "preserve existing data-scope and ledger gates" — directionally consistent with architecture §12.4's narrow recovery path and with "Do not implement an unaudited superuser bypass".
- `01:26` "Keep simulation read-only and emergency mode independently gated and disabled by default"; `01:28` excludes "Operational Tool writes and sandbox credentials, cross-tenant audit export, automatic emergency elevation" — consistent with architecture §14 Future ("Only after a separate security review") and §12.4.
- `08:15` T4 "Approve runbook, deliver gated workflow and rehearse expiry/rollback" — consistent with delivery plan P4-T04 ("runbook and recovery drill before enablement").
- Status headers state implementation and verification have not started; `06`/`07` are correctly absent. Cited `c2adbd3` exists on `origin/integration`.

## 3. Findings

### P4-RV-01 — FR contracts, UT cases, IT cases and A gates are template placeholders [P1]

**Location:** `02-requirements.md:11-31`, `:41-44`; `04-test-plan.md:15-22`; `05-acceptance-plan.md:15-18`.

**Evidence:** All four FRs are single prose paragraphs without trigger/input/output/failure rows or denial reason codes; all four UT rows are the identical "Run the `<X>` evaluator with a valid scoped input, then repeat with an unknown or crossed resource/principal and assert fail-closed behavior"; all four IT rows and all four A gates are verbatim copies of AC rows (CP-RV-02/CP-RV-03). AC-2's "injected failure matches the documented transaction semantics" and AC-3's "replay a fixture against two revisions" name useful scenarios but P4-IT-02/P4-IT-03 restate them without a fixture, revision value or assertion target.

**Impact:** `06` cannot record node IDs or measurable outcomes. AC-2 and AC-3 are not executable as written.

**Required change:** Rewrite FRs as contracts; derive UT/IT/A rows with concrete inputs, fixture state and assertions.

**Verification:** No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and observable assertion.

### P4-RV-02 — Break-glass controls are weaker than architecture §12.4 and the delivery plan [P1]

**Location:** `01-business-goals.md:22` (G4), `:26`, `:28`; `02-requirements.md:31` (FR-4), `:44` (AC-4); `04-test-plan.md:22`; `05-acceptance-plan.md:18`; `08-implementation-breakdown.md:15` (T4).

**Evidence:** FR-4 says "Separate requester and approver **where required by the approved workflow**" — approval is conditional, not mandatory. Architecture §12.4: "It must require **strong authentication, time limit, reason, actor, affected resource, and immutable audit/alerting**. Do not implement an unaudited superuser bypass." §12.3: "Alert on ... **break-glass use**." Delivery plan P4-T04: "time-limited break-glass with **explicit approval, minimal scope, alerting, expiry, revocation and independent audit review** ... runbook and recovery drill before enablement, no implicit bypass." The suite omits strong authentication, immutable audit, alerting and independent audit review from FR-4, and AC-4 tests only "Unapproved or expired emergency request denies; approved fixture is limited to its exact case and expiry; revoke takes effect without destroying audit" — no alerting, no audit-immutability assertion, no independent review. `01:28` excludes "automatic emergency elevation" (good), but that does not restore the missing controls.

**Impact:** A governance phase intended to provide a safe recovery path could ship a break-glass workflow that is unaudited or unalerted — the exact failure §12.4 prohibits.

**Required change:** Make requester/approver separation mandatory (or name the owner decision that authorizes an exception), add strong authentication, immutable audit, alerting and independent review to FR-4, and add AC-4/IT-04 assertions for alert emission and audit immutability.

**Verification:** AC-4 proves an approved grant emits an alert, writes an immutable audit record and is reviewed independently.

### P4-RV-03 — Decision explorer asserts filters on columns that do not exist; decision-record fields are missing [P1]

**Location:** `01-business-goals.md:19` (G1); `02-requirements.md:13` (FR-1), `:41` (AC-1); `03-technical-design.md:19`, `:30`; `04-test-plan.md:24` (CM-02).

**Evidence:** `03:30` says "Page by a stable timestamp/ID cursor with **tenant/business/workspace as leading filters**" and FR-1 requires "scoped cursor pagination, filtering, redaction and retention". **Code check:** `0083_authorization_bindings.py:16-25` defines `authorization_decision_records` with only `id`, `correlation_id`, `tenant_id`, `decision` (JSONB) and `created_at`; `business_id` and `workspace_id` live *inside* the JSONB payload written by `authorization/ledger.py:35-50`. There is no index on those fields. The same ledger hard-codes `matched_grant_ids: []` and omits latency, cache-hit status, assistant and conversation/run — all required by architecture §12.1 ("A decision record should include principal, tenant/business/workspace, assistant, conversation/run, resource, action, ALLOW/DENY, reason code, matched grant IDs, policy/config version, latency, and cache-hit status"). G1 promises "inspect scoped decision reasons" and delivery plan P4-T01 promises "Protected explanation" with "metadata-only responses" and "no protected payload in results or exports". CM-02 checks only scope, reason, correlation and timestamp (CP-RV-06).

**Impact:** The explorer cannot be implemented as designed without a schema/index decision that `03` omits, and the decision record cannot currently explain a deny (no matched grant IDs). AC-1's "Foreign tenant, business and workspace traces are unavailable" has no defined query path.

**Required change:** Decide between adding scoped columns/indexes to `authorization_decision_records` (with an Alembic revision) or JSONB expression indexes; define the correlation contract between `audit_records` and `authorization_decision_records`; disposition the `matched_grant_ids: []` gap and the missing §12.1 fields; assert the full field set in CM-02.

**Verification:** AC-1/IT-01 execute against a defined query plan; a sampled row contains every §12.1 field; exports contain no protected payload.

### P4-RV-04 — Atomicity is an undecided decision embedded as a requirement; AC-2 is circular [P1]

**Location:** `02-requirements.md:19` (FR-2), `:42` (AC-2); `04-test-plan.md:18` (IT-02); `05-acceptance-plan.md:16` (A2); `09-requirements-review.md:9`.

**Evidence:** FR-2 ends with "**State atomicity or explicit per-item failure**" — the requirement asks the implementer to choose the transaction semantics rather than specifying them. AC-2 says "injected failure matches **the documented transaction semantics**", but the suite documents no semantics. `09:9` confirms the decision is open: "Decide batch atomicity and emergency approval rules before their respective tasks". Delivery plan P4-T02 similarly requires "traced partial-failure or atomicity behavior" as an exit check. This is the same placeholder class as CP-RV-02, applied to a data-integrity control.

**Impact:** Two implementations can both pass A2 with opposite behavior (all-or-nothing vs per-item), and neither can be judged wrong. Bulk grant mutation is a high-risk operation where partial application can silently over-grant.

**Required change:** Record the owner decision (atomic batch vs explicit per-item failure with per-item outcomes) in `03`/`09`; rewrite FR-2 to state the chosen semantics, including how a partial failure is surfaced and audited; give AC-2/IT-02 a concrete injected-failure fixture and expected row state.

**Verification:** AC-2 asserts exact grant-row counts and audit outcomes for the injected failure, matching the documented choice.

### P4-RV-05 — Simulation and decision explorer have no declared trust boundary [P1]

**Location:** `02-requirements.md:13` (FR-1), `:25` (FR-3); `03-technical-design.md:21`, `:30`; `04-test-plan.md:20`; `05-acceptance-plan.md:17`.

**Evidence:** Architecture §13: "Browser and model-facing APIs **must not expose a general-purpose policy check endpoint** ... Every call must authenticate the service or user and validate context ownership. A stolen context ID must not enable resource enumeration or decision probing. **Rate-limit discovery and return non-enumerating errors.**" Architecture §15 Operations: "Discovery is rate-limited and does not leak unauthorized resource existence." FR-1/FR-3 specify pagination, filtering, redaction, retention, revision parity and "no handler transport" (`03:30`), but never state that the explorer/simulation APIs are internal-only or service-authenticated, never require rate limiting or non-enumerating errors, and never bind results to the caller's tenant ownership. `03:21` proposes reusing `authorization/shadow.py` (a Phase 1 shadow-decision comparison module per the Phase 1 development/test review) for offline simulation — an unvalidated design assumption.

**Impact:** A simulation or decision-explorer endpoint reachable from the browser/LLM could be used for resource enumeration or decision probing, violating §13.

**Required change:** Declare the APIs as internal backend contracts with authenticated service/user callers, non-enumerating errors, rate limiting and tenant-ownership validation; add an AC/IT case for a cross-scope probe; validate or replace the `shadow.py` reuse assumption.

**Verification:** AC-1/AC-3 include a cross-scope/context-ID probe that returns a non-enumerating deny; the reuse assumption is dispositioned in `03`.

### P4-RV-06 — No mode matrix, no full decision-record assertion, no grant-commit revision/cache contract [P1]

**Location:** `02-requirements.md:35` (cross-cutting); `03-technical-design.md:27`; `04-test-plan.md:23-24`; `05-acceptance-plan.md:21-23`.

**Evidence:** Cross-cutting is generic boilerplate (CP-RV-05). Architecture §6.3 requires `off`/`shadow`/`enforce`; §12.2 requires invalidation "On grant, role, Agent Config, resource lifecycle, or document ACL changes"; §12.1 requires the full decision-record field set. **Code check:** `repository.py:140-173` and `:246-274` already bump `tenant_authorization_revisions` and `policy_version` on grant create/expire/revoke, and `0084:72-80` adds triggers for role/enabled and published-version changes — but FR-2 says only "Bind preview and commit to scope, canonical batch and revision; stale preview is rejected" and never states that a bulk commit must use that same revision bump and invalidate runtime decision caches. CM-02 checks four fields (CP-RV-06).

**Impact:** A bounded bulk grant change could be committed without invalidating cached decisions, leaving stale allow/deny results until a TTL expires — directly contrary to §12.2's "execution-time version checks must still detect stale state".

**Required change:** Add the mode matrix, state that bulk commits use the existing `tenant_authorization_revisions`/`policy_version` mechanism and invalidate caches, add a stale-decision case, and assert all §12.1 fields in CM-02.

**Verification:** IT-02 proves a decision made before the bulk commit is revalidated after the revision bump.

### P4-RV-07 — `09` is an unchecked agenda and T0's gate is circular [P1]

**Location:** `09-requirements-review.md:1`, `:3`, `:13-16`; `08-implementation-breakdown.md:11` (T0); `../README.md:30`.

**Evidence:** `09` is titled "Phase 4 Governance — Requirements review agenda", status "Pending owner review. No verdict or approval has been recorded", with four unchecked boxes and no findings, closure criteria or sign-off (CP-RV-01). `09:9` correctly lists the open decisions ("Approve exploration and mutation roles and retention policy first. Decide batch atomicity and emergency approval rules") but none is resolved in `01`–`05`/`08`. README says phase-specific findings are tracked in `09` and its review guidance covers only Phase 0/1 (CP-RV-08). T0's gate is "Requirements review" — a verdict that does not exist.

**Required change:** Record the owner verdict, the four named decisions and the integration revision in `09`; replace the circular T0 gate; extend README review guidance.

**Verification:** `09` carries a signed verdict; T0 cites it; the four decisions are dispositioned in `03`.

### P4-RV-08 — Retention and export rules are placeholders; audit correlation is undefined [P2]

**Location:** `01-business-goals.md:13`, `:19`; `02-requirements.md:13` (FR-1), `:41` (AC-1); `03-technical-design.md:30`.

**Evidence:** FR-1 requires "redaction and retention" and `03:30` says "retention rules", but no retention period, no legal owner and no deletion/expiry behavior are defined, even though `01:13` lists "approve administrative roles, **retention** and tenant rollout" as an entry condition. AC-1 says "exports exclude protected payload and credentials" but no export artifact or case is defined in `04` (P4-IT-01 is a verbatim copy of AC-1). FR-1's "distinguish management mutations from execution decisions" has no correlation contract between `audit_records` (management) and `authorization_decision_records` (execution); architecture §12.1 requires correlation to `audit_records` "where appropriate".

**Required change:** Define the retention period, export artifact, redaction rule set and the correlation key between the two stores; add a CM case for retention/expiry and export content.

**Verification:** A sampled export contains only metadata; a retention case proves expired records are removed or inaccessible.

### P4-RV-09 — Alert triggers are incomplete [P2]

**Location:** `02-requirements.md:25` (FR-3), `:43` (AC-3); `04-test-plan.md:20`; `../future-planning-backlog.md` §5 P4-T03.

**Evidence:** FR-3 says "emit bounded, scope-safe alerts for **policy and projection anomalies**". Architecture §12.3 requires alerting on "**repeated authorization failures, broad grant changes, and break-glass use**"; delivery plan P4-T03 requires "anomaly indicators for **repeated denials, readiness changes and projection failures**". AC-3 tests only "duplicate alerts are coalesced" — no case for any trigger.

**Required change:** Enumerate the alert triggers and add cases for repeated denials, broad grant changes, readiness changes, projection failures and break-glass use.

**Verification:** Each trigger has an IT case with an observable alert and a coalescing assertion.

### P4-RV-10 — Reality register and code seams lack evidence and precision [P2]

**Location:** `08-implementation-breakdown.md:19-23` (R1–R3); `03-technical-design.md:15`, `:19-22`.

**Evidence:** R1–R3 are verbatim copies of `01:9`, `:26`, `:28` (CP-RV-07). `03:20` lists "`Knowledge ACL management API`" and "`frontend settings`" as integration seams, but the former is a Phase 2 deliverable that does not exist yet and the latter is not a backend enforcement point. "`platform monitoring`" (`03:21-22`) is not a resolvable module. By contrast `authorization/ledger.py`, `authorization/shadow.py`, `authorization/repository.py` and `customer_service/grant_routes.py` do exist (under `core_platform/authorization/` and `applications/customer_service/`) but are given only as short paths with no exact `module:function`.

**Required change:** Mark Phase 2-dependent and frontend items as dependencies/consumers, give exact resolved paths for existing modules, and convert R1–R3 into doc-vs-reality adjudications.

**Verification:** Every seam resolves to an exact path or is explicitly marked as a not-yet-existing dependency.

### P4-RV-11 — Traceability and baseline consistency [P2]

**Location:** `04-test-plan.md:23-24` (CM rows); `05-acceptance-plan.md:21-23`; `../README.md:4`, `:22-26`; `../future-planning-backlog.md:4-5`.

**Evidence:** CM-01/CM-02 trace only to "03 rollback" / "02 cross-cutting"; UT rows trace only to FR. README cites `e2683e7` with stale 2026-12-04 dates while suites/backlog cite `c2adbd3`/`0084_authorization_grants`; the roadmap "Dependency / directory" column lost dependency text for phases 2–4 (CP-RV-08).

**Required change:** Link CM cases to FR/AC; refresh README basis/dates/dependencies/guidance.

**Verification:** Every case row has FR/AC trace; README agrees with the suites on baseline.

### P4-RV-12 — Grammar, title and sign-off copy defects [P3]

**Location:** `02-requirements.md:11` ("As a audit operator"), `:29` ("As a incident administrator"); `09-requirements-review.md:1`; `03-technical-design.md:34`.

**Evidence:** Two user stories use "a" before a vowel sound; `09` uses an auto-generated slug title rather than the numbered convention (CP-RV-10); `03:34` "Required design sign-off" is a verbatim copy of `01:13` and omits the four decisions in `09:9` (CP-RV-09).

**Required change:** Correct grammar, align the `09` title, and replace the sign-off section with the named decisions.

**Verification:** Titles and user stories follow the accepted convention; sign-off lists phase-specific decisions.

## 4. Deviation analysis

| ID | Baseline requirement | Suite statement | Assessment |
|---|---|---|---|
| D-01 | Architecture §12.4: strong authentication, time limit, reason, actor, affected resource, **immutable audit/alerting**; §12.3 alert on break-glass use; delivery plan P4-T04 explicit approval + independent review | FR-4 "Separate requester and approver **where required by the approved workflow**"; no alerting, immutable audit or independent review | **Deviation** — mandatory control made conditional |
| D-02 | Architecture §12.1: decision record must include matched grant IDs, policy/config version, latency, cache-hit, assistant, conversation/run | `ledger.py` hard-codes `matched_grant_ids: []` and omits five fields; CM-02 checks four | **Deviation** |
| D-03 | `0083_authorization_bindings.py:16-25`: decision table has no business/workspace columns | `03:30` asserts tenant/business/workspace as leading filters | **Deviation** — design contradicts code reality; no schema/index plan |
| D-04 | Architecture §13: no general-purpose policy check endpoint; authenticate callers; rate-limit; non-enumerating errors | FR-1/FR-3 have no trust-boundary statement | **Deviation** |
| D-05 | Architecture §12.3 alert on repeated failures, broad grant changes, break-glass; delivery plan P4-T03 repeated denials/readiness/projection | FR-3 "policy and projection anomalies" only | **Partial deviation** |
| D-06 | Architecture §12.2 / `repository.py` revision mechanism: invalidate version/cache on grant changes | FR-2 binds preview to revision but states no commit→revision/cache contract | **Deviation** |
| D-07 | Architecture §6.3 `off`/`shadow`/`enforce`; §12.1 full decision-record fields | Generic cross-cutting; CM-02 four fields | **Deviation** (CP-RV-05/06) |
| D-08 | Delivery plan P4-T02 atomicity/partial-failure as an exit check; `09:9` decision before tasks | FR-2 "State atomicity or explicit per-item failure"; AC-2 circular | **Deviation** — undecided requirement |
| D-09 | Architecture §12.1 "correlated to `audit_records` where appropriate"; §14 Phase 4 retention rules | No correlation contract, retention period or export artifact | **Gap** |
| D-10 | Requirement-lifecycle skill / Phase 0/1 accepted reviews: concrete FR contracts, executable cases, concrete paths and migration numbers | Prose FRs, identical UT placeholders, verbatim IT/A copies, generic `03` | **Regression** (CP-RV-02/03/04) |
| D-11 | Architecture §14 Phase 4 / AUTH-12: minimal authenticated management API required earlier | `01:9` acknowledges Phase 1 delivered it | **Aligned** |

## 5. Systemic findings

CP-RV-01 through CP-RV-10 apply to this suite in full; see [§5 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). Phase-specific additions: the `09` agenda's "Approve exploration and mutation roles and retention policy first. Decide batch atomicity and emergency approval rules before their respective tasks" is the correct decision list, but all four items remain unresolved in `01`–`05` and `08`.

## 6. Remediation order

1. **P4-RV-02 / P4-RV-04 / P4-RV-07**: record the four owner decisions in `09`; make break-glass approval mandatory and add alerting/immutable-audit/independent-review assertions; fix the atomicity requirement and AC-2.
2. **P4-RV-03**: resolve the decision-record schema/index gap, the `matched_grant_ids: []` gap and the §12.1 field set.
3. **P4-RV-05**: declare the internal trust boundary, rate limiting and non-enumerating errors.
4. **P4-RV-01 / CP-RV-02/03**: rewrite FR contracts and derive executable UT/IT/A cases.
5. **P4-RV-06**: mode matrix, commit→revision/cache contract and full decision-record assertion.
6. **P4-RV-08 / P4-RV-09**: retention/export artifact, audit correlation and the complete alert trigger set.
7. **P4-RV-10 / P4-RV-11 / P4-RV-12**: reality register, seam precision, traceability, README consistency, grammar and sign-off.
8. Record the integration revision used for implementation in `09`.

## 7. Re-review checklist

- [ ] Break-glass requires explicit approval, strong authentication, immutable audit, alerting and independent review; AC-4 proves each.
- [ ] Decision-record schema/index plan, correlation contract and full §12.1 field assertion exist; `matched_grant_ids: []` is dispositioned.
- [ ] Explorer/simulation APIs are internal-only with authentication, rate limiting and non-enumerating errors; a cross-scope probe case exists.
- [ ] Atomicity decision is recorded and FR-2/AC-2 assert concrete injected-failure row states.
- [ ] Mode matrix, shadow parity, commit→revision/cache invalidation and stale-decision case exist.
- [ ] No FR/UT/IT/A row is a verbatim copy of another row's expected value; each has a concrete input and assertion.
- [ ] Retention period, export artifact, redaction rules, audit correlation and all alert triggers are defined and tested.
- [ ] `09` carries a signed verdict; T0 cites it; README basis/dates/dependencies/guidance are aligned.
- [ ] `08` R rows contain exact `module:function`, reviewer and disposition; Phase 2/frontend dependencies are marked as such.

## 8. Status note

Round 1 (sections 1–8) did not change the phase suite. After remediation, [`09-requirements-review.md`](09-requirements-review.md) now records an independent "not ready for implementation freeze" verdict, a finding-by-finding disposition table and an owner signature block that is still pending. Test and acceptance results belong in `06` and `07` after execution. Stage acceptance does not authorize production activation. Section 9 records the Round 2 verification of the revised suite.

## 9. Round 2 verification (2026-12-05, post-remediation)

> **Scope.** Re-review of the revised `01`–`05`, `08`, `09`, the [shared decision contract](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 are the unchanged Round 1 record; this section records dispositions only. No code was changed and no tests were executed. Verified baseline is still `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Cross-phase findings RV2-01…RV2-05 are recorded in [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

### 9.1 Round 2 verdict

**Strongest remediation of the four phases; still not ready for implementation freeze.** Seven of twelve Round 1 findings are closed and five are partially closed; none is open or regressed. Ten of eleven deviation entries are dispositioned. Break-glass is now mandatory with strong authentication, a distinct approver, immutable append-only audit, immediate alerts and independent post-use review. The decision-explorer schema/index gap has a concrete `0085_decision_scope_index` plan, the explorer and simulation are declared internal authenticated contracts with rate limits and non-enumerating errors, atomic bulk semantics are proposed with a concrete injected-failure case, retention/export and audit correlation are defined, and all five alert triggers have cases.

Freeze remains blocked by the owner decisions the suite now names (operator roles, legal retention/export owner and periods, atomic bulk semantics, emergency approval/authentication/expiry rules), the unsigned `09` verdict, the still-unresolved integration seams in `03`, and the five cross-phase findings RV2-01…RV2-05.

### 9.2 Finding disposition

Status legend as in [§9.2 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md).

| Finding | Round 2 status | Verification evidence |
|---|---|---|
| P4-RV-01 | Partially closed | `02:10-48` FRs now carry Trigger / Trusted inputs / Output and state / Denial and audit / Trace; `04:16-25` UT/IT/CM rows have concrete fixtures, revision values and assertions; `05:16-19` A gates are distinct pass criteria. Residual: all four AC (`02:65-68`) and US (`02:52-55`) rows verbatim-copy the FR "Output and state" cell — RV2-03. |
| P4-RV-02 | Closed | FR-4 `02:46` "Require strong authentication and distinct approver; immutable append-only audit, immediate alerts on use and independent post-use review"; `03:31`; `04:22` UT-04 rejects same requester/approver, wrong scope and expired timestamp; `04:23` IT-04 asserts "one use alert, append-only audit, independent reviewer entry … Writer cannot rewrite prior records"; `05:19` A4 requires the runbook drill. |
| P4-RV-03 | Closed | `03:27` — `0085_decision_scope_index` adds nullable typed business/workspace columns, `(tenant, business, workspace, created_at DESC, id DESC)` index, validated JSONB backfill, exclusion of unresolved legacy scope, the full shared decision schema on new events with only actual matched IDs, a server-generated operation correlation ID and a field-allowlist metadata export; `04:16-17` UT-01/IT-01. |
| P4-RV-04 | Partially closed (decision proposed, approval pending) | FR-2 `02:26` "Proposed all-or-nothing batch. Under revision lock validate preview, mutate grants and revision atomically; invalidate decision cache. On failure preserve pre-batch state"; `03:31` concrete atomic path with preview ID, batch hash, TTL and full rollback on any mutation failure; `04:19` IT-02 "fault item 2, assert zero new grant rows, unchanged revision, one failed audit; retry clean … two rows, one revision bump and refreshed decision". Residual: still labelled "Proposed", `05:17` A2 says "pending owner atomicity approval", `09:10` and `03:35` list atomic bulk semantics as an open owner decision. The circularity is broken (one semantics is specified), but it is not yet approved. |
| P4-RV-05 | Closed | FR-1 `02:15-16` "Internal authenticated search or export", per-principal/scope rate limits, non-enumerating missing/foreign behavior; FR-3 `02:36` "Rate-limit and scope-bind simulation"; `03:29` "Explorer and simulation are internal authenticated, ownership-checked backend contracts … no model/general policy endpoint. Rate-limit per actor/scope and use identical missing/foreign external errors", and it dispositions the `shadow.py` assumption ("may classify differences, but cannot supply an authoritative evaluator or live transport"); `04:20` UT-03 and `04:21` IT-03 cross-scope probes. |
| P4-RV-06 | Closed | Shared decision contract; `03:31` "take the current tenant revision lock … mutate all rows and increment the revision/row policy versions atomically … Reject stale cache state at the next decision"; `04:19` IT-02 refreshed decision; `04:24-25` CM-01/CM-02. |
| P4-RV-07 | Partially closed | `09` now carries an independent verdict, a 12-row disposition table, closure criteria and an owner signature block; `08:12` T0 gate is "[09 signed freeze verdict](09-requirements-review.md), pending". Residual: signature, date and implementation SHA are still "Pending". |
| P4-RV-08 | Closed | `03:27` field-allowlist CSV/JSON metadata export with expiry and retention policy, "the owner/legal retention decision must specify duration, legal hold and delete versus access expiry", fixed clock and synthetic 30-day fixture; operation correlation ID join; `04:17` IT-01 export as audit operator with tied timestamps, foreign scope, expired rows and no private payload; `05:16` A1 explicit export schema and scoped query plan. |
| P4-RV-09 | Closed | FR-3 `02:36` enumerates five triggers (repeated denials, broad grants, readiness changes, projection failures, emergency use); `04:21` IT-03 "Drive each named trigger twice within its fixture coalescing window and assert one scoped alert per trigger"; `05:18` A3. |
| P4-RV-10 | Partially closed | `08:22-24` R1–R3 cite exact `module:function` seams (verified: `ObservabilityService.audit`, `DecisionLedger.record`, `GrantRepository.create_many`, `shadow.py::classify_candidate`), observed behavior and adjudication; `03:29` dispositions the `shadow.py` reuse. Residual: `03:21-23` still lists "Knowledge ACL management API", "frontend settings" and "platform monitoring" without marking them as future dependencies / non-enforcement consumers — P4-RV2-01. |
| P4-RV-11 | Partially closed | All `04` rows trace FR/AC; README basis/dates/roadmap refreshed. Residual: README "Review guidance" still covers only Phase 0/1 and roadmap status wording says "pending review" while `09` records a verdict. |
| P4-RV-12 | Closed | "As a audit operator" / "As a incident administrator" defects removed (user stories replaced by "User outcomes"); `09` title follows the numbered convention; `03:33-35` "Decisions required before implementation" lists the four named decisions. |

### 9.3 Deviation status

| D-ID | Round 1 assessment | Round 2 status |
|---|---|---|
| D-01 | Deviation — mandatory break-glass control made conditional | Closed — FR-4/IT-04/A4 mandatory approval, strong auth, immutable audit, alerts, independent review |
| D-02 | Deviation — decision-record field set | Closed — shared contract + `03:27` full schema on new events + CM-02 |
| D-03 | Deviation — `0083` table has no business/workspace columns | Closed — `0085_decision_scope_index` typed columns, index, backfill and legacy exclusion |
| D-04 | Deviation — no trust-boundary statement | Closed — `02:15`/`03:29` internal authenticated, ownership-checked, rate-limited, non-enumerating |
| D-05 | Partial deviation — incomplete alert triggers | Closed — five triggers + IT-03 |
| D-06 | Deviation — no commit→revision/cache contract | Closed — `03:31` revision lock, policy-version increment, stale cache rejection |
| D-07 | Deviation — mode matrix / decision-record fields | Closed — shared contract + CM-01/CM-02 |
| D-08 | Deviation — undecided atomicity requirement | Partially closed — one semantics specified with a concrete failure fixture; owner approval still pending |
| D-09 | Gap — correlation / retention / export | Closed — `03:27` correlation ID, retention/export artifact, 30-day fixture, IT-01 |
| D-10 | Regression — prose FRs / placeholder cases / generic `03` | Closed — structured FRs, concrete UT/IT/CM, distinct A gates, concrete schema (RV2-03 residual) |
| D-11 | Aligned — minimal authenticated management API in Phase 1 | Aligned (unchanged) |

### 9.4 New findings in Round 2

Cross-phase findings **RV2-01…RV2-05** apply in full; see [§9.4 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). RV2-01 (`0085` collision — this phase claims `0085_decision_scope_index`), RV2-02 (verbatim "Modes" paragraph), RV2-03 (AC/US mirror FR output), RV2-04 (unapproved shared contract) and RV2-05 (residual placeholders / non-named reviewers) are all present in this suite.

| ID | Severity | Finding | Required change |
|---|---|---|---|
| P4-RV2-01 | P2 | `03:21-23` still lists "`Knowledge ACL management API`", "`frontend settings`" and "`platform monitoring`" as integration seams. The first is a Phase 2 deliverable that does not exist at `c2adbd3`, the second is an admin UI consumer rather than a backend enforcement point, and the third is not a resolvable module (by contrast `platform_services/observability/service.py` is). Round 1 P4-RV-10 asked for exactly this distinction. | Mark the first as a not-yet-existing Phase 2 dependency and the second as a consumer; replace "platform monitoring" with a resolved module path or label it as a proposed integration with a named owner. |

### 9.5 Re-review checklist (Round 2)

- [x] Break-glass requires explicit approval, strong authentication, immutable audit, alerting and independent review; AC-4/IT-04 prove each.
- [x] Decision-record schema/index plan, correlation contract and full §12.1 field assertion exist; the legacy ledger gap is dispositioned.
- [x] Explorer/simulation APIs are internal-only with authentication, rate limiting and non-enumerating errors; cross-scope probe cases exist.
- [ ] Atomicity decision is owner-approved (currently "Proposed" with a concrete injected-failure case).
- [x] Mode matrix, shadow parity, commit→revision/cache invalidation and stale-decision case exist.
- [x] No UT/IT/A row is a verbatim copy of an AC expected value; each has a concrete input and assertion.
- [x] Retention period/export artifact/redaction rules, audit correlation and all five alert triggers are defined and tested.
- [ ] `09` carries a signed verdict; T0 cites it; README "Review guidance" covers phases 2–4.
- [ ] `08`/`03` seams mark Phase 2 and frontend dependencies as such and resolve "platform monitoring".
- [ ] P4-RV2-01 and RV2-01…RV2-05 are closed.

### 9.6 Remaining owner decisions before freeze

1. Approve operator roles, the legal retention/export owner and periods, and the delete-versus-access-expiry rule (30-day value is a fixture).
2. Approve the atomic bulk semantics (all-or-nothing with full rollback), then remove "Proposed" from FR-2 and "pending owner atomicity approval" from A2.
3. Approve emergency approval/authentication/expiry rules and define event-coalescing thresholds.
4. Record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close P4-RV2-01 and RV2-01…RV2-05.

## 10. Round 3 verification (2026-12-05, post-RV2 remediation)

> **Scope.** Re-review of the second remediation: the revised `01`–`05`, `08`, `09`, the new [migration allocation register](../migration-allocation-register.md), the revised [shared decision profile](../shared-decision-contract.md), [README](../README.md) and the [delivery plan](../future-planning-backlog.md). Sections 1–8 (Round 1) and §9 (Round 2) are preserved unchanged. No code was changed and no tests were executed. Verified baseline remains `origin/integration` at `c2adbd3` with migration head `0084_authorization_grants`. Architecture §4.4 action table and every cited `module:function` symbol were checked against the codebase.

### 10.1 Round 3 verdict

**Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze.** Seven of the nine applicable Round 2 / phase-specific findings are closed and two are partially closed; none regressed. The three integration seams are now labelled future dependency / consumer-only / existing service with proposed alert integration, and the module path was verified to exist. Freeze remains blocked by unsigned `09`, the unapproved atomic bulk semantics, operator/retention/emergency decisions and the RV3 series.

### 10.2 Round 2 finding disposition

Status legend: **Closed** — the Round 2 verification criterion is now met; **Partially closed** — substantive remediation with a named residual; **Open** / **Regressed** — no material change or a reintroduced defect.

| Finding | Round 3 status | Verification evidence |
|---|---|---|
| RV2-01 | Closed | All four `03`s now cite work keys `M-KNOWLEDGE-ACL`, `M-ORG-IDENTITY`, `M-RESOURCE-TYPES` and `M-DECISION-INDEX` from the new [migration allocation register](../migration-allocation-register.md), each with a "Migration allocation" section stating "Proposed identifiers are work keys and cannot be used as Alembic revision IDs". `0085` occurs zero times in any `03`. The register is explicitly "Unallocated; maintainer approval pending" and defines the allocate-before-file procedure (refresh integration, verify `alembic heads`, record unique revision/parent/branch/date). |
| RV2-02 | Closed | "Modes, audit and invalidation" is now a per-lane `off`/`shadow`/`enforce` table in each `03`; the four paragraphs are byte-different (1019 / 837 / 962 / 898 chars). Phase 2 has KB/Document, retrieval/replay and Knowledge Tool lanes; Phase 2b directory and Knowledge-subject lanes; Phase 3 Skill, Metric/App-Tab and Profile lanes; Phase 4 explorer, bulk and emergency lanes. The Phase-4-specific "neither dispatches a Tool" clause is gone. |
| RV2-03 | Closed | 0 of 17 AC rows now match the corresponding FR "Output and state" cell; ACs are named fixtures with expected values (ACL-EMPTY, ACL-RANK, ACL-REVOKE, SKILL-VERSION, METRIC-DIFF, TAB-RELEASE, PROFILE-TOOL and equivalents). US rows are user-visible outcomes. All 17 `05` A gates are also distinct from AC text (verbatim-copy count 0). |
| RV2-04 | Partially closed | The [shared decision profile](../shared-decision-contract.md) remains "Draft application profile; owner approval pending" with "Proposed document owner: JackChow, to confirm. Approval date: pending", but now declares "Architecture is authoritative"; backlog §6 says "Use the draft shared profile for traceability" instead of letting a draft govern freeze; all four `02`/`04`/`05`/`09` reference it as "draft evidence guidance under the architecture baseline". Owner and approval date remain open — see RV3-02. |
| RV2-05 | Partially closed | The `02` cross-cutting placeholder ("Review exact knobs and defaults") is replaced by a shared-contract reference, though the resulting paragraph is still byte-identical in all four phases (RV3-04). [Content entry-point inventory](../phase-2-knowledge-acl/content-entrypoint-inventory.md) names "JackChow (proposed reviewer)" on all nine rows; all four `08` reality registers name "JackChow (proposed document disposition owner; signature pending)"; the [library disposition](../phase-2-knowledge-acl/library-enrollment-disposition.md) names a proposed production inventory owner. Residual: `content-entrypoint-inventory.md:17` still says "downstream caller binding must be proved", and every reviewer is "proposed / signature pending" rather than an approved owner. |
| P4-RV2-01 | Closed | `03:19` labels the "Phase 2 Knowledge ACL management API" as "(future dependency)" and the "admin settings UI" as "(consumer only)"; `03:20-21` replaces "platform monitoring" with `core_platform/platform_services/monitoring/service.py (existing service; proposed alert integration)`; `08` T2–T4 carry the same labels. The path `core_platform/platform_services/monitoring/service.py` was verified to exist in the codebase. |

### 10.3 New findings in Round 3 (RV3)

Cross-phase findings **RV3-01…RV3-04** apply in full; see [§10.3 of the Phase 2 review](../phase-2-knowledge-acl/10-independent-review.md). RV3-01 covers this phase's retroactively renamed `M-DECISION-INDEX` evidence row; RV3-02 covers the backlog "signed 09 verdict" wording.


### 10.4 Re-review checklist (Round 3)

- [x] Integration seams distinguish a future Phase 2 dependency, a UI consumer and an existing monitoring service with a proposed alert integration.
- [x] `03` cites work key `M-DECISION-INDEX`; `0085` is gone.
- [x] Lane-specific `off`/`shadow`/`enforce` table covers explorer/simulation, bulk management and emergency access.
- [x] Break-glass mandatory controls, five alert triggers, atomic failure fixture and retention/export artifact remain intact.
- [x] ACs and A gates are observable named fixtures; reality-register reviewers are named (proposed).
- [ ] Atomic bulk semantics is owner-approved (FR-2 still "Proposed", A2 still "pending owner atomicity approval").
- [ ] Operator roles, retention/export periods and emergency approval/authentication/expiry rules are approved.
- [ ] `09` owner verdict, reviewer, date and implementation SHA are recorded; T0 cites a signed verdict.
- [ ] RV3-01…RV3-04 are closed.

### 10.5 Remaining owner decisions before freeze

1. Approve operator roles, the legal retention/export owner and periods, and the delete-versus-access-expiry rule (30-day value is a fixture).
2. Approve the atomic bulk semantics (all-or-nothing with full rollback), then remove "Proposed" from FR-2 and "pending owner atomicity approval" from A2.
3. Approve emergency approval/authentication/expiry rules and define event-coalescing thresholds.
4. Record the owner verdict, reviewer, date and implementation SHA in `09`.
5. Close RV3-01…RV3-04.
