# Phase 5 · Authorization console lifecycle — Local acceptance record

> Status: Technical verification complete for the local feature branch. Executed 2026-12-12 against integration 778510b plus the workspace authorization changes.

| Check | Local result | Evidence |
|---|---|---|
| A1 | Pass | Standard Quickstart loaded its normal examples and protected Knowledge demo. The tests invited members and assigned a newly created business role alongside the existing samples. |
| A2 | Pass | Playwright created and published a library, enrolled it and configured policies. The assigned Operator saw the allowed document, the explicitly denied document stayed hidden and the unassigned Operator received no results. HTTP verification also checked direct READ rules. |
| A3 | Pass | Playwright published the reviewed query Skill and created its exact Skill and Tool rules. A member run invoked the Tool when both rules were active. An explicit Tool deny overrode the built-in Operator allow and revoking that deny restored invocation. A PostgreSQL integration case separately verified actual handler execution with a supplied typed Tool result. |
| A4 | Pass | Removing a business role assignment withdrew Knowledge access in the original member session. Revoking the Skill rule blocked the next Skill run in the original member session. Revoked rules remained visible in policy history. |
| C1 | Pass | Management APIs denied a non-admin and rejected an unknown workspace. Ordinary access remained subject to the platform role and exact resource scope. |
| C2 | Pass | Migration succeeded on a fresh database and on revision 0098 with an active existing grant. |

The runtime browser scenario provisions its demo model and AI employee through the fixture harness. The browser operations under test are business role creation and assignment, Skill publication, resource rule configuration and authorized member execution. The manual walkthrough uses the standard Quickstart and its existing protected Knowledge opt-in. The verification data was created in a separate Compose project. See the [test report](06-test-report.md) and [manual walkthrough](quickstart.md).

> Revision: 2026-12-12, workspace and Connector refinement.

| Check | Local result | Evidence |
|---|---|---|
| A5 | Pass with browser and API integration evidence | The browser displayed the registered workspace and four dedicated tabs. The API returned workspace-scoped policies, including library and document names on Knowledge bindings. |
| A6 | Pass with PostgreSQL runtime evidence | Both grants were required after Connector policy activation. Explicit denial and revoking the final allow prevented dispatch. A Tool deny still prevented dispatch with Connector allow. Protected Knowledge was withheld when Connector access was withdrawn before disclosure. |

The reviewed connector is the platform built-in connector for ticket lookup and knowledge search. Other connectors appear in inventory and require reviewed Tool integration before they can receive runtime grants. Local technical verification covered the feature branch. The retained Quickstart QA instance was outside this verification run.
