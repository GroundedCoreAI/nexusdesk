# M4 · acceptance report

> Local verification · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Decision
Local developer acceptance passed. Codex, 2026-12-23, fix/m4-runtime-recovery based on 99365695. See [test report](06-test-report.md).

| Item | Decision | Evidence |
|---|---|---|
| A1 | Pass | P4-UT-01 auxiliary service does not start an execution host |
| A2 | Pass | P4-IT-01 heartbeat and run lease protections |
| A3 | Pass | P4-IT-02 exclusive claim, identity check, reason projection |
| C1 | Pass | P4-CM-01 reversible migration and static checks |

No known open P0/P1 in tested scope. Deployment owner must drain old services before rollout and verify a live delegated CLI run after deployment. No change to conversation attachments, model round budgets or deployment authorization.
