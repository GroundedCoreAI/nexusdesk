# Phase 10 · Technical Design

> Created 2026-12-29 · T9.7 · Based on phase 9 and the guardrails request.

Migration 0126 adds plan guardrails and check deadlines, occurrence approval fields and audit evidence through the existing audit service. Hold the plan lock before changing an occurrence. A human gate supplements native tool controls. Check all pinned participants at admission and carry restrictions to later team steps. Cap each runtime execution at the lower timeout.

Recheck limits on scheduler scans and before admission. Count admitted occurrences over the plan lifetime and failures since enable. Use current runtime usage leaves for tokens and gateway costs for CNY. Unknown consumption pauses further admissions when a budget requires it. Thresholds govern future admissions, not exact provider-side spend. Upgrade all replicas before enabling policies. Refuse incompatible downgrade.

## Review and compatibility

The API checks owner scope, submit rights and approval rights. Approval is bound to a pending occurrence on the enabled revision and expires after 30 minutes. A guarded replacement must explicitly include the policy. Removing an approval requirement needs the same permission as adding it. Both review and dispatch check the current revision. Review can wake a scheduler only after the transaction commits. A decision never authorizes a tool call.

## Accounting and operations

Count distinct runtime IDs in the tenant, business, workspace and owner scope, including team steps. Exclude superseded measurements. Missing terminal token or cost evidence pauses a plan if the respective budget is configured. Periodic checks run every 30 seconds, with an earlier wakeup for an end time. Keep the existing busy policy and late window. Reject parallel occurrence admission for budgeted plans. Existing team steps can execute concurrently. A partial charge or delayed report can increase totals after delivery.

The gateway run index supports billing lookups. Building it during migration can block writes on a busy gateway. Drain old workers, plan the migration window and verify replica versions before enabling policies. See the [API examples](../../../../backend/src/agent_platform/business_capabilities/task_automation/README.md#optional-plan-guardrails).
