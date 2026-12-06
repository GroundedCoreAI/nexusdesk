# Authorization — phased requirement plans

> Status: Phase 0 and Phase 1 are fully accepted by the owner on 2026-12-05. See the [Phase 0 signed acceptance report](phase-0-identity-enforcement/07-acceptance-report.md) and [Phase 1 signed acceptance report](phase-1-query-tool-grants/07-acceptance-report.md). Phases 2, 2b, 3 and 4 have an **owner-signed requirements-review conclusion of "Requirements review passed — development authorized" recorded on 2026-12-05** (requirements review owner JackChow) in each phase's `09-requirements-review.md`. This closes the requirements-review / freeze gate and authorizes development kickoff; it is **not** an acceptance verdict. Phase 2A is **fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai)** with runtime defects closed and verified; see [07 §12](phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) and [11 §13](phase-2-knowledge-acl/11-development-test-review.md#13-owner-verdict-2026-12-06). Phase 2B is a separate subsequent delivery and has not started. Evidence- and governance-type review points were removed from the functional acceptance scope by owner decision and are not registered as findings in this or later phases. Phases 2b, 3 and 4 have no `06`/`07` yet. Open findings are carried into development rather than waived. Production enablement remains a separate approval.
> Created: 2026-12-04; Revised: 2026-12-05; subsequent phases independently reviewed and owner-signed on 2026-12-05.
> Basis: [Approved authorization architecture](../../architecture/authorization/authorization-architecture.md), integration `c2adbd3`, integration migration head `0084_authorization_grants`, owner-confirmed query-only scope and both phase requirements reviews. The uncommitted Phase 2 development working tree carries the additional `0085_knowledge_acl` revision (see the [migration allocation register](migration-allocation-register.md)); it is not part of the integration baseline.

## Background

The platform reuses IAM/RBAC, ExecutionPolicy, handlers and ledgers. The first deliverable makes identity and data scope durable; the second adds reviewed exact query-resource grants. The signed acceptance reports record implemented and tested results for Phases 0 and 1.

## Principles

One authoritative authorization model; readable resource keys resolved exactly; no generic ABAC or new middleware. Viewer may qualify for Profiles but still needs all applicable permissions. Grants only cover reviewed read queries. Document-level content, writes, operational execution and approvals are excluded from this delivery.

## Roadmap

| Phase | Theme | Planning status | Dependency / directory |
|---|---|---|---|
| 0 | Identity and enforcement | Full planning suite | [Phase 0](phase-0-identity-enforcement/01-business-goals.md) |
| 1 | Query Tool grants | Fully accepted; [test report](phase-1-query-tool-grants/06-test-report.md) and [signed acceptance report](phase-1-query-tool-grants/07-acceptance-report.md) | Phase 0; [Phase 1](phase-1-query-tool-grants/01-business-goals.md) |
| 2 | Knowledge ACL | Phase 2A fully accepted by owner JackChow (2026-12-06); Phase 2B not started | Phase 1, Knowledge owner and AUTH-06; [Phase 2 requirements](phase-2-knowledge-acl/02-requirements.md) |
| 2b | Organization/department | Owner-signed: review passed — development authorized (2026-12-05) | Separate identity project; ACL integration needs Phase 2; [Phase 2b requirements](phase-2b-organization-department/02-requirements.md) |
| 3 | Additional resources | Owner-signed: review passed — development authorized (2026-12-05) | Per-slice runtime and identity proof; [Phase 3 requirements](phase-3-additional-resources/02-requirements.md) |
| 4 | Governance | Owner-signed: review passed — development authorized (2026-12-05) | Stable decision/management contracts; [Phase 4 requirements](phase-4-governance/02-requirements.md) |

Each phase directory contains 01-business-goals, 02-requirements, 03-technical-design, 04-test-plan, 05-acceptance-plan, 08-implementation-breakdown and 09-requirements-review; the independent review for phases 2–4 is kept in that phase directory as 10-independent-review.md rather than in a separate review folder. Reports 06/07 are created only after tests/acceptance actually run; 09 records requirements-review findings only and is not test or acceptance evidence. A phase-specific development and test review, where present, is verification evidence rather than an acceptance record: [Phase 1](phase-1-query-tool-grants/10-development-test-review.md) numbers it 10, and [Phase 2](phase-2-knowledge-acl/11-development-test-review.md) numbers it 11 because its 10 slot is occupied by the independent review. FR/AC/test/task IDs are phase-local.

## Review guidance

Review Phase 0 ownership migration and all execution paths first, then Phase 1 readable-key mapping, grant provisioning and cutover. Phase-specific findings and closure criteria are tracked in each phase's 09-requirements-review.md. Proposed migration numbers must be rechecked before coding. The 08 reality register records built-in Registry identity and snapshot reuse caveats. A single acceptance owner may also execute tests. No fixed traffic or performance quota blocks acceptance; safety and data correctness remain required.

## Subsequent requirements and development tasks

See the [delivery plan after Phase 1](future-planning-backlog.md) for proposed requirements, task ordering, code integration points, exit checks and decisions required before activation.

Review the independent findings recorded in each phase's `10-independent-review.md` alongside its `09` disposition: [Phase 2](phase-2-knowledge-acl/10-independent-review.md), [Phase 2b](phase-2b-organization-department/10-independent-review.md), [Phase 3](phase-3-additional-resources/10-independent-review.md) and [Phase 4](phase-4-governance/10-independent-review.md). For Phase 2 review AUTH-06 and enrollment first; for Phase 2b review sync freshness; for Phase 3 review each slice separately; for Phase 4 settle operator and emergency controls. Round 2 post-remediation verification (2026-12-05) is recorded in section 9 of each independent review. Round 3 verification (2026-12-05) is recorded in section 10 and mirrored in each phase's `09` disposition; its independent recommendation was "Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze" (Phase 3's P1 architecture deviation closed). On 2026-12-05 the owner recorded a **"Requirements review passed — development authorized"** conclusion in each phase's `09`, which closes the requirements-review / freeze gate and allows development to begin. It does not waive the independent findings, which are carried into development. The independent sections 1–10 are preserved as technical history and are not test or acceptance evidence.

Cross-phase schema work is coordinated through the [migration allocation register](migration-allocation-register.md). The [shared decision profile](shared-decision-contract.md) remains a draft under the architecture baseline.

The requester approved the [first Knowledge ACL scope](phase-2-knowledge-acl/adr-auth-06-collection-boundary.md) and [administrator/delegated sub-administrator governance](phase-4-governance/02-requirements.md). Each phase review records approved business direction and remaining implementation/rollout inputs.
