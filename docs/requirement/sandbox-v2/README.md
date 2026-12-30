# NexusDesk · Sandbox v2

> Proposed · 2026-12-27 · Baseline `64e507ad` · [中文路线图与需求摘要](README.zh-CN.md) · [Architecture](../../architecture/sandbox/codex-opensandbox.en.md) · [Prior scope](../sandbox/README.md)

## Purpose

Deliver one independently operated OpenSandbox service for remote-only Codex runs. Current evidence covers an offline calculation and business simulation. It cannot qualify generated code, browser access or interactive sessions. The target is a verified deliverable that survives instance destruction and can be revised under fresh authorization.

## Roadmap

P0 is the core product path. P1 extends capability or optimizes cost. IDs are local to this v2 plan. The dependency column is authoritative. Estimate effort after the Phase 0 protocol findings.

| Phase | Scope | Priority | Requires | Review documents |
|---|---|---|---|---|
| 0 | Qualify the remote protocols | P0 | — | [Goals](phase-0-protocol-qualification/01-business-goals.md) · [Requirements](phase-0-protocol-qualification/02-requirements.md) · [Design](phase-0-protocol-qualification/03-technical-design.md) · [Tests](phase-0-protocol-qualification/04-test-plan.md) · [Acceptance](phase-0-protocol-qualification/05-acceptance-plan.md) |
| 1 | Deploy the service and pin the images | P0 | 0 | [Goals](phase-1-deployment-images/01-business-goals.md) · [Requirements](phase-1-deployment-images/02-requirements.md) · [Design](phase-1-deployment-images/03-technical-design.md) · [Tests](phase-1-deployment-images/04-test-plan.md) · [Acceptance](phase-1-deployment-images/05-acceptance-plan.md) |
| 2 | Own and recover sandbox attempts | P0 | 1 | [Goals](phase-2-ownership-recovery/01-business-goals.md) · [Requirements](phase-2-ownership-recovery/02-requirements.md) · [Design](phase-2-ownership-recovery/03-technical-design.md) · [Tests](phase-2-ownership-recovery/04-test-plan.md) · [Acceptance](phase-2-ownership-recovery/05-acceptance-plan.md) |
| 3 | Mediate inference and external actions | P0 | 2 | [Goals](phase-3-model-tool-authority/01-business-goals.md) · [Requirements](phase-3-model-tool-authority/02-requirements.md) · [Design](phase-3-model-tool-authority/03-technical-design.md) · [Tests](phase-3-model-tool-authority/04-test-plan.md) · [Acceptance](phase-3-model-tool-authority/05-acceptance-plan.md) |
| 4 | Run Codex CLI remotely and measure readiness | P0 | 3 | [Goals](phase-4-remote-cli/01-business-goals.md) · [Requirements](phase-4-remote-cli/02-requirements.md) · [Design](phase-4-remote-cli/03-technical-design.md) · [Tests](phase-4-remote-cli/04-test-plan.md) · [Acceptance](phase-4-remote-cli/05-acceptance-plan.md) |
| 5 | Deliver private files and office outputs | P0 | 4 | [Goals](phase-5-files-office/01-business-goals.md) · [Requirements](phase-5-files-office/02-requirements.md) · [Design](phase-5-files-office/03-technical-design.md) · [Tests](phase-5-files-office/04-test-plan.md) · [Acceptance](phase-5-files-office/05-acceptance-plan.md) |
| 6 | Support App Server and project continuity | P0 | 5 | [Goals](phase-6-interactive-development/01-business-goals.md) · [Requirements](phase-6-interactive-development/02-requirements.md) · [Design](phase-6-interactive-development/03-technical-design.md) · [Tests](phase-6-interactive-development/04-test-plan.md) · [Acceptance](phase-6-interactive-development/05-acceptance-plan.md) |
| 7 | Extend tools under scoped policies | P1 | 5 | [Goals](phase-7-specialist-tools/01-business-goals.md) · [Requirements](phase-7-specialist-tools/02-requirements.md) · [Design](phase-7-specialist-tools/03-technical-design.md) · [Tests](phase-7-specialist-tools/04-test-plan.md) · [Acceptance](phase-7-specialist-tools/05-acceptance-plan.md) |
| 8 | Optimize allocation with optional clean standby | P1 | 5 | [Goals](phase-8-startup-optimization/01-business-goals.md) · [Requirements](phase-8-startup-optimization/02-requirements.md) · [Design](phase-8-startup-optimization/03-technical-design.md) · [Tests](phase-8-startup-optimization/04-test-plan.md) · [Acceptance](phase-8-startup-optimization/05-acceptance-plan.md) |
| 9 | Rehearse remote-only cutover and rollback | P0 | 6 | [Goals](phase-9-cutover-operations/01-business-goals.md) · [Requirements](phase-9-cutover-operations/02-requirements.md) · [Design](phase-9-cutover-operations/03-technical-design.md) · [Tests](phase-9-cutover-operations/04-test-plan.md) · [Acceptance](phase-9-cutover-operations/05-acceptance-plan.md) |

- **0 → 1 → 2 → 3 → 4** establishes a qualified, isolated CLI trace. Phase 0 may document an unavailable duplex route. This blocks interactive work until it is proven.
- **5** is the first end-to-end office handoff. A new instance revises the delivered workbook. **6** adds interactive project continuity.
- **7 and 8** can proceed independently after 5. Keep unqualified tools disabled. Keep zero idle instances when startup measurements do not justify pooling. A release including either option requires its own evidence.
- **9** rehearses the remote-only cutover after 6. No phase grants production access. Earlier deployments use isolated test installations only.

## Shared rules

1. One backend, direct official SDK integration and no generic work-environment API. No automatic local or direct Docker execution. An unqualified request is denied. Keep reviewed calculations separate and simulation and replay free of live effects.
2. One instance per attempt. Scope grants by tenant, business, workspace, principal, Run and attempt. Verify claims before sensitive staging. Keep management, provider and storage keys out of workloads. Only the platform may authorize inference, issue tool approvals or publish artifacts.
3. Preserve existing migrations through `0122_sandbox_wiki_merge`. Numbers 0123 and 0124 are proposed placeholders. Check the current head and prior-reader compatibility before implementation. Existing code paths are linked in each design. New paths and controls are proposals. Existing settings retain their live defaults until a reviewed change.
4. Pre-pull on execution nodes. Compare P50/P95 by image cache, standby hit and bytes. The 10-second P95 for cached starts with at most 1 MiB and no queue is exploratory. It excludes inference. Timing is never a functional release gate.
5. No general S3 mount. Select authorized versions, edit local copies and publish verified files. Defer any dedicated read-only dataset mount until measured transfer cost justifies a separate review of object scoping, revocation and unmount.
6. Production routing and untrusted tenant execution require distinct security and operations authorization. Require independent review of security boundaries, migrations and production deployment changes. Keep unapproved paths disabled.

## Review and evidence

Start with each [phase requirement](phase-0-protocol-qualification/02-requirements.md) and follow G → US → FR → AC → UT/IT/CM → A/C within the same directory. Test IDs include the phase. Track decisions against the effective release and include the linked architecture in a future documentation change. Cross-check image pins and transport assumptions on the target host. Plans report no implementation or test results. Add 06-test-report.md after actual tests and 07-acceptance-report.md after acceptance. Reserve 08-implementation-breakdown.md for any later implementation planning.

## Line F integration

[Remote-only execution requirements](line-f-integration/02-requirements.md) · [Design](line-f-integration/03-technical-design.md) · [Local test report and outstanding server checks](line-f-integration/06-test-report.md)
