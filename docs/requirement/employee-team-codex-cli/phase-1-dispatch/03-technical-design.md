# Employee teams · technical design

> Status — Proposed · Created 2026-12-13 · Basis — 02-requirements

## Change map and data
At 091c3fa3, business_capabilities/agent_config/teams.py validates membership and availability. applications/platform_runtime/api/routes.py creates a conversation for default_agent_id and calls customer.send. This was the original single-executor path. Reuse ai_teams, ai_team_members, ai_team_tasks and agent_versions. P0 alone needs no migration. P3 requires 0103.
## Read and save
1. In teams.py batch join scoped agents to agent_versions on agent_id and published_version. Use the existing typed config parser. Require engine.engine_id = codex, engine.protocol_id = cli_exec and consistent normalized codex.protocol. Reject invalid snapshots. Never inspect drafts. Keep status checks ahead of engine checks.
2. Add executor_eligible and executor_block_reason to options and detail members and a default executor summary to list and detail. Return only safe values. Avoid per-row queries and worker probes. Eligibility describes configuration, never guarantees capacity.
3. Reuse this predicate in save_team for creation and executor changes. Preserve revision checks. Existing non-CLI defaults may remain unchanged on metadata edits if existing checks pass.
## Admission and model path
POST /api/v1/ai-teams/{team_id}/tasks retains Operator, scope, advisory lock, team lock and actor-specific replay/conflict checks in that order. For a new ID lock the default employee FOR SHARE, verify membership and read its immutable published version in the transaction. Before conversations.create reject inactive employees with ai_team_executor_unavailable and wrong engine or protocol with ai_team_codex_cli_required (409). Fail closed on invalid data.
Keep customer.send in the same transaction. Verify the admitted snapshot matches the checked version and selector before commit, rolling back on mismatch. Preserve existing runtime, tenant, credential, worker and version checks. No fallback or new model client.
## Console
Update employeeTeamTypes.ts and EmployeeTeamsPage, EmployeeTeamCreate, EmployeeTeamMembers and EmployeeTeamDetail. Separate candidate membership from default selection. Remove automatic replacement on edit. Show current executor and reason. For a stale 409 refresh eligibility, retain input and require explicit resubmission. Use all locales. Admin can edit, Operator can submit when permitted, Reader can inspect. Show setup guidance only for an empty dataset and reset filters only for zero matches.
## Configuration, tests and rollback
Keep deployment settings unchanged. Run the matrix in 04. Deploy API first. On UI rollback retain the server guard. If the server must revert, block new team submissions before rollback and verify historical reads.

## Revision 2026-12-13 · P2 and P3
Migration 0103 adds a nullable JSON plan and indexed continuation flag. Keep each run in its own scoped conversation. Lock admission, team and members in that order. Pin version, team revision and requester identity. API lifespan advances persisted plans transactionally under row locks. Recheck eligibility before each new run. Bound handoff text and treat results as data. Deploy migration before services. Drain plans before downgrade and export history because removing plan columns loses step links.

## Delivery notes

- Keep the existing four-step editor and business binding. Review the actual default on the owner screen. Readiness indicates published configuration only. Runtime availability is checked on submission.
- POST accepts optional team_revision, mode (single by default) and ordered assignments containing agent_id and instruction. Each contributor can appear once. The default may also contribute before synthesis. Collaboration accepts 5,000 characters plus 1,000 per assignment. A single task keeps its 8,000-character allowance.
- Single dispatch uses one run. Collaboration with N assignments creates up to N+1 runs. Handoff excerpts share the 8,000-character run input budget. Full results stay in the original conversations. An API process must be running for continuations. It checks every three seconds. Workers remain responsible for executing runs.
- The plan fails before the next step when publication, team or bound authorization revision changes. Already admitted sibling runs can finish. A new submission needs a new task ID. Existing actor-scoped retries return the recorded plan.
- The PostgreSQL fixture simulates run completion. Include a separate controlled CLI exercise in later testing to cover worker availability, credentials and session ownership.
