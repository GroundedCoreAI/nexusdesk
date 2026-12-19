# P1 Technical Design

- T-1. Inspect channel, employee, release, ticket and outcome metrics for a selected period. (G-1, FR-1, AC-1)
- T-2. Set reception hours, escalation keywords and turn limits. (G-2, FR-2, AC-2)
- T-3. Assign tickets and inspect deadlines and change history. (G-3, FR-3, AC-3)
- T-4. Publish and restore pinned team member versions. (G-4, FR-4, AC-4)
- T-5. Pick one eligible ReAct member by first match or hand off when unavailable. (G-5, FR-5, AC-5)
- T-6. Record resolution and optional feedback for closed conversations. (G-6, FR-6, AC-6)

Keep existing routes, menu permissions, tenant scope and single-agent release compatibility.

## Operational semantics

- The application release freezes the selected ReAct members and agent versions. Rollback creates a new release and verifies membership and agent availability. Each inbound turn checks membership and employment again. Hours use a fixed UTC offset. Escalation precedes ordered keyword selection. Only one agent is dispatched.
- Review coverage uses closed conversations with active outcomes. The reporting window follows conversation creation. Resolution rates use reviewed conversations, ratings use rated conversations. First contact excludes reopened and transferred conversations. No cross-conversation identity matching is performed.
- Migration 0109 adds a partial unique index for the active outcome. Reopening archives the previous outcome in the same transaction. Roll back the application first and retain the table. Schema downgrade drops history and requires a backup.
