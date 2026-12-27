# M4 · requirements

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## User stories and acceptance
| Story | Requirement | Acceptance |
|---|---|---|
| US1 / G1 Auxiliary services must coexist | FR1 Explicit execution ownership | AC1 Only embedded and standalone runtime workers supervise processes |
| US2 / G2 A delegated task must survive peer scans | FR2 Register each boot, refresh every 5 seconds, protect for 30 seconds and honor run leases independently | AC2 No signal or revocation while protected |
| US3 / G3 Operators need safe recovery | FR3 Serialize claims, verify group identity and persist reason | AC3 One recoverer, no signal on mismatch or database failure |
## Constraints
Use database time and host scope. Preserve existing cancellation and timeout paths.
