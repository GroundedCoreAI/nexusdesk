# Phase 5 · Authorization console lifecycle — Test plan

> Status: Pending execution. Created 2026-12-12. Basis: 02 and 03.

Use standard Quickstart with the existing protected Knowledge opt-in and a dedicated Compose project. Drive acceptance mutations through the browser and use independent authenticated browser contexts. Use PostgreSQL integration tests to verify live revocation and scope isolation.

| ID | Test | Expected | Trace |
|---|---|---|---|
| P5-IT-01 | Invite members and manage a business role in the console | Independent test roles alongside loaded samples, persistent assignment, removal and retirement | AC-1, AC-4 |
| P5-IT-02 | Create library and documents, enable protection, configure allow and deny | Permitted control succeeds, denied content absent from direct reads and protected retrieval | AC-2 |
| P5-IT-03 | Provision exact Tool and Skill grants from the console and exercise the runtime | Both grants permit the supported execution path. Revoke Skill access or use an explicit Tool deny to verify independent enforcement in the presence of built-in demo grants. | AC-3 |
| P5-IT-04 | Revoke rule and remove role from an active session | Next decision rechecks live membership. Existing audit history remains. | AC-4 |
| P5-CM-01 | Send requests from a different workspace and from a non-admin member | List and mutation endpoints preserve administrative and workspace boundaries. | FR-5 |
| P5-CM-02 | Upgrade a populated database and test existing policies | Existing identities, grants and ACL behavior survive migration. | FR-5 |

Run backend lint, architecture checks, scoped integration tests, frontend type and locale checks, and the frontend build. Exit requires each acceptance scenario to have reproducible evidence and no blocking authorization defects.

> Revision: 2026-12-12, registered workspace selector and independent Connector grants.

## Workspace and connector refinement

| ID | Test | Expected | Trace |
|---|---|---|---|
| P5-IT-05 | Navigate resource tabs and manage a Connector grant in the browser | Workspace catalog populated, independent Connector rule creation and revocation | AC-5 |
| P5-IT-06 | Run a reviewed Skill using Connector and Tool rules with live changes | Both allow, Connector deny, revoked last allow still denies, and Tool denial prevails | AC-6 |
| P5-CM-03 | Apply revision 0100 and check scoped Connector evaluation | Connector grants remain workspace-scoped and earlier Tool grants still work before connector policy activation | FR-6, FR-7 |
