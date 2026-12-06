# Phase 2b — Organization and department: Requirements

> Status: Fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai); see [07 §6](07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06). Positive protected Tool delivery belongs to the separate Knowledge ACL follow-on; production activation remains a separate approval.
> Revised: 2026-12-06 (Asia/Shanghai). Refreshed after development review.
> Revised: 2026-12-05. Independent review remediation draft; owner review and stage acceptance completed 2026-12-06.
> Created: 2026-12-05 (Asia/Shanghai)
> Basis: [Business goals](01-business-goals.md) and [Authorization architecture](../../../architecture/authorization/authorization-architecture.md), [delivery plan](../future-planning-backlog.md), and integration `c2adbd3`.

## Functional contracts

### FR-1 — Resolve organization identity

| Field | Contract |
|---|---|
| Trigger | Import hierarchy or resolve membership |
| Trusted inputs | tenant, source namespace, external org/department ID, parent ID, member user ID, reporting manager ID |
| Output and state | Resolve stable IDs within one tenant; maintain separate hierarchy, membership and reporting edges. Organization/department are L2 subjects only; handlers still enforce user/business/workspace L3. |
| Denial and audit | MEMBERSHIP_SCOPE_MISMATCH; HIERARCHY_CYCLE; audit rejected upserts |
| Trace | US-1, G1, AC-1 |

### FR-2 — Synchronize and revalidate

| Field | Contract |
|---|---|
| Trigger | Ordered sync event or protected decision |
| Trusted inputs | tenant/source cursor, event ID, authoritative observed_at, membership validity, user, policy/config and membership revisions |
| Output and state | Atomically apply convergent cursor/tombstone updates; mark stale source and require live membership revision on each protected decision and before Tool calls. |
| Denial and audit | MEMBERSHIP_STALE; MEMBERSHIP_EVENT_CONFLICT; preserve last known state for diagnostics, never authorize from stale state |
| Trace | US-2, G2, AC-2 |

### FR-3 — Enable organizational ACL subjects

| Field | Contract |
|---|---|
| Trigger | Grant/ACL mutation or protected evaluation |
| Trusted inputs | subject type, canonical subject UUID, trusted context, source readiness and phase gate |
| Output and state | Both APIs reject organizational types until their supported path is enabled. Proposed first activation is Knowledge ACL only, after Phase 2 and sync acceptance; generic Tool grants stay USER/ROLE. |
| Denial and audit | SUBJECT_TYPE_UNSUPPORTED; MEMBERSHIP_NOT_READY; audit deny and no handler execution |
| Trace | US-3, G3, AC-3 |

## User outcomes

- **US-1** — Organization owners can distinguish identities that share directory IDs.
- **US-2** — Removed memberships stop granting access even if delivery is delayed.
- **US-3** — Knowledge administrators can activate verified membership subjects independently.

## Cross-cutting requirements

Use the architectural baseline in §§6.3, 10.3 and 12.1–12.3. The [shared decision contract](../shared-decision-contract.md) is a draft traceability profile; phase-specific lane behavior is specified in [03](03-technical-design.md).

## Acceptance criteria

| ID | Outcome | Trace |
|---|---|---|
| AC-1 | ORG-ISO-01: external dept-01 resolves to two distinct tenant UUIDs; a cross-tenant parent and reporting-only authorization both deny. | G1, US-1, FR-1 |
| AC-2 | ORG-CURSOR: apply remove at cursor 10 then add at 9; membership remains removed, revision remains at cursor 10, and the resumed protected call makes zero handler calls. | G2, US-2, FR-2 |
| AC-3 | ORG-GATE: off-mode create of DEPARTMENT is rejected by both APIs with zero binding rows created; gated Knowledge fixture denies old department after move. | G3, US-3, FR-3 |

## Approved business direction

The requester approved prompt removal of obsolete membership-derived access on the next protected decision after the authoritative change is applied. Reporting relationships grant no automatic authority. Source choice, source delay/freshness policy and activation evidence remain pending.
