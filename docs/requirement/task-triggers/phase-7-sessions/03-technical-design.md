# Phase 7 · Design

> Created 2026-12-29 · Based on FR-1–4.

Migration 0124 stores session_policy and conversation_id on plans and captures policy on each occurrence. Default existing rows to new_session. Direct employees can reuse a Workspace conversation. Team steps run in separate console conversations and keep new_session. Check owner, scope, channel, employee, version, source and mode on save, enable and dispatch. Reserve dedicated IDs across edits that retain the policy. Changing policy detaches the old binding without deleting history.

Use the admission lock and locked plan. Lock the destination before checking active runs. Enqueue through ordinary runtime admission with the original external ID. Bind first dedicated delivery within the same savepoint. Missing or inaccessible bindings fail closed. Retain bounded retries and existing overlap semantics. Queue policy selection belongs to T9.5.

Drain older schedulers before upgrading. Reject downgrade when session-specific state or history exists. No extra services.

## Implementation

[API examples](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md#session-delivery) cover full replacements and permissions. The personal plan service resolves private destinations by internal UUID and applies a uniform not-found response. Stale IDs are retained to distinguish lost destinations from first use. The dispatcher locks the conversation within the same transaction as runtime submission. A partial unique index reserves each bound dedicated destination. Session selection never trusts a client-provided external ID.

The owner can continue using the conversation interactively. Dedicated means exclusive to this automation among plans while bound. A queued or running turn from another source triggers bounded retry. An active occurrence of the same plan continues to use the existing overlap decision. Runtime context limits and persistent session checks remain unchanged.
