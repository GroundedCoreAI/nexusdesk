# Phase 0 — Coordination log

> Created: 2026-12-04
> Status: Four rounds recorded. Local acceptance is documented in [07](07-acceptance-report.md).

Maximum: five rounds across requirements, development, testing and validation. A round is a coordinated change of contract/test expectations, not a routine message or a targeted bug fix. After round five, prefer disabling unsafe optional paths and tracking low-priority work; never waive identity/scope/ledger hard gates.

| Round | Participants | Decision / evidence | Follow-up |
|---|---|---|---|
| 1 | Requirements agent; developer/test handoff | Correct L3; reject enforce throughout Phase 0; preserve non-executing simulation; inspect seven actual entry functions; built-in mappings need not have DB UUID; conservative historical ownership | Developer chooses gate/disable and provides actual function/test references; testing verifies real dispatch, no duplicate full reruns |
| 2 | Implementation | Added durable ownership, protected query dispatch and the mode/decision ledger. Disabled live HTTP paths without a reviewed, scoped resource. | Confirm the query and each disabled path in local PostgreSQL and API tests. |
| 3 | Implementation and code review | Closed alternate access, admission transaction ordering, worker terminal hook and compatibility findings. | Re-run ownership, trace, retry, Skill and SSE cases. |
| 4 | Test and acceptance | Completed the Phase 0 case matrix and selected regression. | Owner JackChow signed full acceptance on 2026-12-05; Phase 1 and production approvals are separate. |

Only affected failing tests and regressions are rerun after changes. Reports must distinguish passed, failed, blocked, not applicable and deferred. Optional seed/quickstart automation can be tracked after core acceptance; it is not an authorization safety waiver.
