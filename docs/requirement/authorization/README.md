# Authorization — phased requirement plans

> Status: Phase 0 and Phase 1 are fully accepted by the owner on 2026-12-05. See the [Phase 0 signed acceptance report](phase-0-identity-enforcement/07-acceptance-report.md) and [Phase 1 signed acceptance report](phase-1-query-tool-grants/07-acceptance-report.md). Phases 2, 2b, 3 and 4 have an **owner-signed requirements-review conclusion of "Requirements review passed — development authorized" recorded on 2026-12-05** (requirements review owner JackChow) in each phase's `09-requirements-review.md`. This closes the requirements-review / freeze gate and authorizes development kickoff; it is **not** an acceptance verdict. Phase 2A is **fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai)** with runtime defects closed and verified; see [07 §12](phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) and [11 §13](phase-2-knowledge-acl/11-development-test-review.md#13-owner-verdict-2026-12-06). The Knowledge ACL follow-on for protected Runtime retrieval, historical replay and Tool exposure remains open. Evidence- and governance-type review points were removed from the functional acceptance scope by owner decision and are not registered as findings in this or later phases. Architecture Phase 2b is **fully accepted by owner JackChow on 2026-12-06 (Asia/Shanghai)** with directory projection, scoped Knowledge HTTP enforcement and stale worker refusal verified; see [07 §6](phase-2b-organization-department/07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06) and [11 §12](phase-2b-organization-department/11-development-test-review.md#12-owner-verdict-2026-12-06), with executed evidence in the [test report](phase-2b-organization-department/06-test-report.md) and [development/test review](phase-2b-organization-department/11-development-test-review.md). Production activation remains a separate approval. Phase 3 is **fully accepted by owner JackChow on 2026-12-07 (Asia/Shanghai)**: A1–A4 and applicable C1–C3 passed functional acceptance in the synthetic scope, independently reproduced in Round 3, and signed off by the owner; see [Phase 3 §Owner acceptance verdict](phase-3-additional-resources/07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07). Production activation and the production Metric source policy remain a separate approval. Phase 4 is **fully accepted by owner JackChow on 2026-12-08 (Asia/Shanghai)**: A1–A4 and C1–C3 passed functional acceptance in the synthetic scope and were independently reproduced after review remediation; see [07 §7](phase-4-governance/07-acceptance-report.md#owner-acceptance-verdict--phase-4-fully-accepted-2026-12-08), [11 §4](phase-4-governance/11-code-review-findings.md#4-owner-verdict-2026-12-08) and the [test report](phase-4-governance/06-test-report.md). All review findings RV4-01–07 are closed. Production enablement remains a separate approval.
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
| 2b | Organization/department | **Fully accepted by owner JackChow (2026-12-06)**; review passed 2026-12-05 | Directory and scoped Knowledge HTTP enforcement accepted; protected Runtime and Tool delivery remain a separate Knowledge follow-on; [Phase 2b acceptance](phase-2b-organization-department/07-acceptance-report.md#6-owner-acceptance-verdict-2026-12-06) |
| 3 | Additional resources | **Fully accepted by owner JackChow (2026-12-07)**; A1–A4 and applicable C1–C3 passed and independently reproduced in Round 3. Production activation and the production Metric data policy are a separate approval | [Test report](phase-3-additional-resources/06-test-report.md), [acceptance report](phase-3-additional-resources/07-acceptance-report.md#owner-acceptance-verdict--phase-3-fully-accepted-2026-12-07), [development/test review](phase-3-additional-resources/11-development-test-review.md#18-owner-verdict-2026-12-07), [slice readiness](phase-3-additional-resources/slice-readiness.md) |
| 4 | Governance | Local technical acceptance passed for approved synthetic scope (2026-12-08) | [Phase 4 test evidence](phase-4-governance/06-test-report.md) and [acceptance report](phase-4-governance/07-acceptance-report.md) |
| 5 | Workspace authorization console | [Planning suite](phase-5-console-lifecycle/01-business-goals.md) | [Walkthrough](phase-5-console-lifecycle/quickstart.md) |
| 6 | Resource authorization and navigation | [Acceptance record](phase-6-resource-navigation/07-acceptance-report.md) | [Design](phase-6-resource-navigation/03-technical-design.md) |
| 7 | Unified roles | Design finalized | [Phase 7 review](#phase-7-review) |

The original planning suite contains 01-business-goals, 02-requirements, 03-technical-design, 04-test-plan, 05-acceptance-plan, 08-implementation-breakdown and 09-requirements-review; the independent review for phases 2–4 is kept in that phase directory as 10-independent-review.md rather than in a separate review folder. Reports 06/07 are created only after tests/acceptance actually run; 09 records requirements-review findings only and is not test or acceptance evidence. A phase-specific development and test review, where present, is verification evidence rather than an acceptance record: [Phase 1](phase-1-query-tool-grants/10-development-test-review.md) numbers it 10, and [Phase 2](phase-2-knowledge-acl/11-development-test-review.md) numbers it 11 because its 10 slot is occupied by the independent review. FR/AC/test/task IDs are phase-local.

## Review guidance

Review Phase 0 ownership migration and all execution paths first, then Phase 1 readable-key mapping, grant provisioning and cutover. Phase-specific findings and closure criteria are tracked in each phase's 09-requirements-review.md. Proposed migration numbers must be rechecked before coding. The 08 reality register records built-in Registry identity and snapshot reuse caveats. A single acceptance owner may also execute tests. No fixed traffic or performance quota blocks acceptance; safety and data correctness remain required.

## Subsequent requirements and development tasks

The [Phase 6 resource authorization and navigation design](phase-6-resource-navigation/01-business-goals.md) covers center links, a combined connector and tool view, and scoped console menu access. See the [design review](../../superpowers/specs/2026-12-12-resource-navigation-design.md) and [architecture note](../../architecture/authorization/console-page-access.md). Local evidence is available in the [test report](phase-6-resource-navigation/06-test-report.md) and [acceptance report](phase-6-resource-navigation/07-acceptance-report.md).

The [workspace authorization console lifecycle](phase-5-console-lifecycle/01-business-goals.md) adds a [standard Quickstart walkthrough](phase-5-console-lifecycle/quickstart.md) for configuring and testing business roles and resource policies from the browser.

See the [delivery plan after Phase 1](future-planning-backlog.md) for proposed requirements, task ordering, code integration points, exit checks and decisions required before activation.

Review the independent findings recorded in each phase's `10-independent-review.md` alongside its `09` disposition: [Phase 2](phase-2-knowledge-acl/10-independent-review.md), [Phase 2b](phase-2b-organization-department/10-independent-review.md), [Phase 3](phase-3-additional-resources/10-independent-review.md) and [Phase 4](phase-4-governance/10-independent-review.md). For Phase 2 review AUTH-06 and enrollment first; for Phase 2b review sync freshness; for Phase 3 review each slice separately; for Phase 4 settle operator and emergency controls. Round 2 post-remediation verification (2026-12-05) is recorded in section 9 of each independent review. Round 3 verification (2026-12-05) is recorded in section 10 and mirrored in each phase's `09` disposition; its independent recommendation was "Round 2 findings substantially closed; ready for owner review, still not ready for implementation freeze" (Phase 3's P1 architecture deviation closed). On 2026-12-05 the owner recorded a **"Requirements review passed — development authorized"** conclusion in each phase's `09`, which closes the requirements-review / freeze gate and allows development to begin. It does not waive the independent findings, which are carried into development. The independent sections 1–10 are preserved as technical history and are not test or acceptance evidence.

Cross-phase schema work is coordinated through the [migration allocation register](migration-allocation-register.md). The [shared decision profile](shared-decision-contract.md) remains a draft under the architecture baseline.

The requester approved the [first Knowledge ACL scope](phase-2-knowledge-acl/adr-auth-06-collection-boundary.md) and [administrator/delegated sub-administrator governance](phase-4-governance/02-requirements.md). Each phase review records approved business direction and remaining implementation/rollout inputs.

## Phase 7 review

> Revised 2026-12-15 · Design finalized. Earlier phases document their original behavior.

The current proposal uses one role directory, UUID-based memberships and scoped actions for Admin, Operator, Viewer and custom roles. See R1–R4 in the technical design. The [current design review](phase-7-unified-roles/08-design-review.md) records the five adopted decisions (A / B / A / B / A). See the [design response](phase-7-unified-roles/09-design-review-response.md) or [中文回复](phase-7-unified-roles/09-design-review-response.zh-CN.md). The response predates the final decision. Implementation and acceptance remain separate.

| Document | English | 简体中文 |
|---|---|---|
| 01 | [Business goals](phase-7-unified-roles/01-business-goals.md) | [业务目标](phase-7-unified-roles/01-business-goals.zh-CN.md) |
| 02 | [Requirements](phase-7-unified-roles/02-requirements.md) | [需求文档](phase-7-unified-roles/02-requirements.zh-CN.md) |
| 03 | [Technical design](phase-7-unified-roles/03-technical-design.md) | [技术设计](phase-7-unified-roles/03-technical-design.zh-CN.md) |
| 04 | [Test plan](phase-7-unified-roles/04-test-plan.md) | [测试方案](phase-7-unified-roles/04-test-plan.zh-CN.md) |
| 05 | [Acceptance plan](phase-7-unified-roles/05-acceptance-plan.md) | [验收方案](phase-7-unified-roles/05-acceptance-plan.zh-CN.md) |
