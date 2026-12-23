# M4 · acceptance plan

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Developer verification
A single owner records local results in 07.
| Step | Criterion | Evidence |
|---|---|---|
| A1 / AC1 | Only execution roles start recovery | P4-UT-01 |
| A2 / AC2 | Live owner or lease prevents cleanup | P4-IT-01 |
| A3 / AC3 | Serialized and identity-checked recovery | P4-IT-02 |
| C1 | Reversible schema, no changes to credentials | P4-CM-01 |

No server restart or deployment in scope. Keep operating-system test limitations explicit.
