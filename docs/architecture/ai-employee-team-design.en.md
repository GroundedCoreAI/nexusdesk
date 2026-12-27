# NexusDesk AI Employee Work and Operations Design

[简体中文](ai-employee-team-design.md)

AI employees are the primary entities that carry out enterprise work in NexusDesk. Organizations define each employee's role, responsibilities, scope, and human owner, grant the capabilities and permissions needed for the job, and measure performance through work records and operational metrics. For example, Emma handles customer inquiries and order lookups. A refund outside her permissions can be handed off to an after-sales employee or sent for human approval under team rules.

The current employee and team consoles demonstrate these workflows with static data. This document describes the target behavior and initial acceptance criteria.

## Employee lifecycle

| Stage | Management and runtime behavior |
| --- | --- |
| Onboarding | Create the employee profile, define responsibilities and organizational placement, assign a human owner, bind published capabilities, and grant permissions within the employee's scope. Validate with simulated tasks before activation. |
| Work | Accept directly assigned or team-routed tasks, operate within granted permissions, and record outcomes. Hand off, escalate, or hold work that exceeds capabilities, responsibilities, or permissions. |
| Operations | Review execution history, volume, success rate, latency, and cost by employee. Use failures and handoff records to adjust duties, permissions, or capability versions. |
| Change and retirement | Validate new capability versions before switching, with rollback to an available prior version. In-flight runs use the version recorded at launch. Paused or disabled employees stop accepting new tasks. Business rules determine whether in-flight tasks finish, are canceled, or are handed off. |

## Employee, team, and Agent responsibilities

- **Employees own execution and operational records.** Each employee has an identity and status, together with a role, human owner, scope, permissions, and run history. Multiple employees can reference the same Agent release.
- **Teams coordinate employees.** Teams define member roles, default executors, task allocation, handoff, and escalation. Membership changes must validate that default executors and handoff targets remain eligible members.
- **Agents provide reusable execution capabilities.** An employee binds to a specific published release. Employee managers choose when to adopt a new release. See the [Agent Execution Platform](agent-execution-platform-v2.en.md) for capability definitions and runtime behavior.

## Task execution

1. A task reaches an employee or team. For team routing, allocation rules match the task conditions and select an available employee.
2. The execution layer verifies employee status, resource scope, and effective access. Available capabilities are constrained by both the Agent release and the employee's grants.
3. The system records the task, employee, originating team, capability version, and outcome. A handoff preserves the original task and handoff chain and rechecks the recipient's status and permissions.
4. Completion, failure, or escalation contributes to metrics for the executing employee. Team views aggregate by originating team. Handoffs retain each execution segment, with team task volumes deduplicated by task ID.

## Initial acceptance criteria

- Bind two employees to the same Agent release with different permissions, then verify their access control and individual execution records.
- Publish a new Agent release and verify independent upgrades and rollbacks, with the actual version traceable for each run.
- Submit a team task and verify allocation, handoff, human escalation, and run records. Pause an employee and verify that they stop receiving new tasks.
