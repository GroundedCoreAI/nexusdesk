# Phase 9 · Design

> Created 2026-12-29 · Based on FR-1–4.

Project the current state on read from plan occurrences, actor-scoped team tasks, owner-scoped runs and live worker controls. Page before resolving steps. Batch lookups and reuse the existing control lease check. No schema migration, background scan or second completion writer. Keep admission and delivery separate. GET /api/v1/task-plans/{pid}/runs/{occurrence_id} uses a plan occurrence UUID. Do not expose prompts, control display data, snapshots or contributor output. Existing team task rights authorize team results. Direct output also requires runtime.read.

Revert the API for rollback. No historical transition log or external approval workflow is introduced.

## State and authorization

The [public contract](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md#invocation-tracking) lists all fields. The plan history query resolves FIFO followers and task references only for the requested page. The projection batches employee, contributor and lead IDs under the same owner and workspace. The runtime mailbox supplies live controls for running IDs. Require a pending interaction and matching open turn, worker lease and epoch. Prefer command or file approvals over input. Unconfirmed cancellation takes precedence over a stop request.

Completion and task review remain separate. An accepted team output can survive its runtime record under the existing team task read policy. If neither an authorized final run nor a delivered team result exists, expose unavailable once coordination has ended. The earliest step start is useful for overall duration. Keep the end timestamp null if the coordinator fails without a lead run.
