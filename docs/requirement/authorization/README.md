# Authorization — phased requirement plans

> Status: Phase 0 and Phase 1 are fully accepted by the owner on 2026-12-05. See the [Phase 0 signed acceptance report](phase-0-identity-enforcement/07-acceptance-report.md) and [Phase 1 signed acceptance report](phase-1-query-tool-grants/07-acceptance-report.md). Production enablement remains a separate approval.
> Created: 2026-12-04; Revised: 2026-12-04; Reviewed: 2026-12-04 by JackChow.
> Basis: [Approved authorization architecture](../../architecture/authorization/authorization-architecture.md), checkout e2683e7, owner-confirmed query-only scope and both phase requirements reviews.

## Background

The platform reuses IAM/RBAC, ExecutionPolicy, handlers and ledgers. The first deliverable makes identity and data scope durable; the second adds reviewed exact query-resource grants. These plans do not claim implementation or test success.

## Principles

One authoritative authorization model; readable resource keys resolved exactly; no generic ABAC or new middleware. Viewer may qualify for Profiles but still needs all applicable permissions. Grants only cover reviewed read queries. Document-level content, writes, operational execution and approvals are excluded from this delivery.

## Roadmap

| Phase | Theme | Planning status | Dependency / directory |
|---|---|---|---|
| 0 | Identity and enforcement | Full planning suite | [Phase 0](phase-0-identity-enforcement/01-business-goals.md) |
| 1 | Query Tool grants | Fully accepted; [test report](phase-1-query-tool-grants/06-test-report.md) and [signed acceptance report](phase-1-query-tool-grants/07-acceptance-report.md) | Phase 0; [Phase 1](phase-1-query-tool-grants/01-business-goals.md) |
| 2 | Knowledge ACL | Deferred; outside approved delivery | Knowledge ownership and Collection decision |
| 2b | Organization/department | Separate deferred project | Identity membership model |
| 3 | Additional resources | Deferred by resource readiness | Controlled Skill/Metric/Application runtimes |
| 4 | Governance | Deferred; minimal provisioning belongs to Phase 1 | Existing grant administration |

Each active directory contains 01-business-goals, 02-requirements, 03-technical-design, 04-test-plan, 05-acceptance-plan, 08-implementation-breakdown and 09-requirements-review. Reports 06/07 are created only after tests/acceptance actually run; 09 records requirements-review findings only and is not test or acceptance evidence. A phase-specific development and test review, where present, is numbered 10 and is also verification evidence rather than an acceptance record. FR/AC/test/task IDs are phase-local.

## Review guidance

Review Phase 0 ownership migration and all execution paths first, then Phase 1 readable-key mapping, grant provisioning and cutover. Phase-specific findings and closure criteria are tracked in each phase's 09-requirements-review.md. Proposed migration numbers must be rechecked before coding. The 08 reality register records built-in Registry identity and snapshot reuse caveats. A single acceptance owner may also execute tests. No fixed traffic or performance quota blocks acceptance; safety and data correctness remain required.

## Deferred documentation tasks

See [future planning backlog](future-planning-backlog.md). These are design tasks, not approval to implement excluded capabilities. No development, commit, push or PR is performed as part of this documentation request.
