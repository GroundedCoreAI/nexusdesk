# Phase 5 · Authorization console lifecycle — Requirements

> Status: Scope agreed. Created 2026-12-12. Basis: 01 and the existing exact-resource authorization contracts.

## User stories

**US-1.** An administrator can create an audience, invite members and assign the audience from the workspace console.

**US-2.** A tester can control one resource at a time and use independent member sessions to observe an effective decision.

## Functional requirements

| ID | Requirement |
|---|---|
| FR-1 | Reuse standard Quickstart, including its existing examples and PostgreSQL migrations. An administrator can create independent members, business roles and policies alongside the examples. |
| FR-2 | List, create, rename and retire scoped business roles. Assign and remove active members. Show assignments and retain the existing platform role on the member. |
| FR-3 | On an eligible workspace, enroll a newly created Knowledge library and manage scoped READ and SEARCH bindings for its library and documents. Show active and revoked rules. |
| FR-4 | Manage scoped Tool INVOKE and Skill USE rules over the supported, exact published resources. Show the relevant version and applicable workspace capability. |
| FR-5 | Apply existing precedence and underlying platform permission gates. Recheck current membership and rules on the next operation. Identify when an operation is unavailable for the active workspace. |

## Acceptance criteria

| ID | Scenario | Expected result |
|---|---|---|
| AC-1 | Browser opens standard Quickstart. Administrator invites two members and assigns only one to a new role. | Business role and assignment persist and the role has zero resource grants. |
| AC-2 | Administrator creates and enrolls a library and adds a library allow and document deny. | Member sees permitted content only. Other member receives no protected content. |
| AC-3 | Administrator provisions Tool and Skill grants and uses the supported execution path. | Exact Tool and Skill grants determine execution with the existing platform and release gates. |
| AC-4 | Administrator revokes a rule or removes an assignment. Member retries in the same session. | Next operation reflects withdrawal. Earlier authorization decisions and audit records remain traceable. |

> Revision: 2026-12-12, registered workspace selector and independent Connector grants.

## Workspace and connector refinement

- FR-6. Select a registered workspace within the active business. Show Knowledge, Tool, Skill, and Connector rules separately with their member or role subjects.
- FR-7. Allow administrators to grant and revoke CONNECTOR INVOKE for each reviewed connector in the workspace. A reviewed call requires both the Tool and the configured Connector to allow it. An explicit Connector deny takes precedence. Once configured, revoking the last allow continues to deny invocation. Existing workspace behavior is preserved until Connector policy is configured.
- AC-5. The four tabs show their respective bindings. The switcher lists registered workspaces, including a single default workspace when applicable.
- AC-6. A reviewed connector permits a caller with both grants and denies the next invocation after revoke or explicit deny. A Connector allow alone cannot authorize a Tool invocation.
