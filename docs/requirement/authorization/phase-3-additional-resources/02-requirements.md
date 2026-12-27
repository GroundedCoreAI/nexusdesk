# Phase 3 — Additional resource types: Requirements

> Status: **Phase 3 fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)** — see [07 §Owner acceptance verdict](07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). All FR-1–FR-4 / AC-1–AC-4 and applicable C1–C3 criteria are evidenced in the synthetic scope. Production activation remains a separate approval.
> Revised: 2026-12-07. Recorded the owner's full stage acceptance; implementation and verification evidence is in [06](06-test-report.md) and [07](07-acceptance-report.md).
> Revised: 2026-12-05. Independent review remediation draft; owner approval remains open.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Functional contracts

### FR-1 — Reviewed Skill query adapter

| Field | Contract |
|---|---|
| Trigger | Model invokes a published query Skill |
| Trusted inputs | trusted run and scope, exact Skill key/version, approved query adapter, underlying Tool grants |
| Output and state | Resolve immutable approved Skill release; apply Skill query and underlying Tool checks. Simulation has no live provider or live grant dispatch. General Skill execution is excluded unless separately approved. |
| Denial and audit | SKILL_NOT_READY; RESOURCE_VERSION_MISMATCH; deny unresolved/non-read paths and ledger decision |
| Trace | US-1, G1, AC-1 |

### FR-2 — Controlled aggregate Metric query

| Field | Contract |
|---|---|
| Trigger | Authenticated aggregate request |
| Trusted inputs | canonical metric ID/version, allowed measures/dimensions/filters, approved disclosure profile, tenant/business/workspace |
| Output and state | Controlled catalog adapter returns scoped aggregates only after group and complementary-query controls. No raw SQL. |
| Denial and audit | METRIC_QUERY_INVALID; METRIC_DISCLOSURE_DENY; redact group data and audit reason |
| Trace | US-2, G2, AC-2 |

### FR-3 — Application and Tab access

| Field | Contract |
|---|---|
| Trigger | Discovery or backing API request |
| Trusted inputs | trusted user and scope, application ID, server-owned Tab key, route/method, immutable release |
| Output and state | Resolve the route against the reviewed contract and require ACCESS derived from an underlying actionable permission. Filter UI discovery from the same decision. |
| Denial and audit | RESOURCE_UNAVAILABLE; RELEASE_VERSION_MISMATCH; non-enumerating external denial |
| Trace | US-3, G3, AC-3 |

### FR-4 — Assistant/Profile view

| Field | Contract |
|---|---|
| Trigger | Discover or admit published Agent Config |
| Trusted inputs | agent ID, published version, trusted permission/scope, existing Tool and policy facts |
| Output and state | Derive visible and usable views from actionable permissions. This view has no independent L2 grant or ACCESS grant. |
| Denial and audit | PROFILE_DENY; RESOURCE_VERSION_MISMATCH; deny admission or dispatch without widening Tool grants |
| Trace | US-4, G4, AC-4 |

## User outcomes

- **US-1** — Skill maintainers can expose a reviewed published query without giving preview live authority.
- **US-2** — A metric reader sees only aggregates that satisfy the disclosure policy.
- **US-3** — Users see only application tabs that they can actually open.
- **US-4** — Users see and run only published assistants they can use.

## Cross-cutting requirements

Use the architectural baseline in §§6.3, 10.3 and 12.1–12.3. The [shared decision contract](../shared-decision-contract.md) is a draft traceability profile; phase-specific lane behavior is specified in [03](03-technical-design.md).

## Acceptance criteria

| ID | Outcome | Trace |
|---|---|---|
| AC-1 | SKILL-VERSION: request v1 after v2 replaces it and receive RESOURCE_VERSION_MISMATCH; simulation and direct bypass fixtures make zero live provider calls. | G1, US-1, FR-1 |
| AC-2 | METRIC-DIFF: total 8 and visible group 5 cannot both be released when their difference exposes suppressed group 3; forbidden dimension returns METRIC_QUERY_INVALID. | G2, US-2, FR-2 |
| AC-3 | TAB-RELEASE: a revoked Tab ACCESS is absent from discovery; direct route/backing API under old release R1 returns non-enumerating denial with zero protected fields. | G3, US-3, FR-3 |
| AC-4 | PROFILE-TOOL: a foreign/archived publish version cannot admit a Run; an allowed Profile with no Tool grant produces zero Tool calls and zero Profile grant rows. | G4, US-4, FR-4 |

## Approved business direction

The requester approved retaining per-resource, audience-specific activation and aggregate-only handling where metrics could expose individuals or small groups. No slice priority, audience roster or production disclosure threshold was supplied.
