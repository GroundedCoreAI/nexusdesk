# M3 · test plan

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Scope and environment
Use Docker PostgreSQL 17 and synthetic tenants. Use mocked workspace APIs in Chromium.
| ID | Scenario | Expected | Trace |
|---|---|---|---|
| P3-IT-01 | PostgreSQL owner, lifetime, literal filter and pagination | Only matching metadata | FR-1 |
| P3-IT-02 | Desktop and mobile library | Preview, retry, cancel, delete, empty state | FR-2 |
| P3-CM-01 | Build, lint, prior attachment tests | No regression | AC-1, AC-2 |

No new independent unit layer. Block acceptance on failure, isolation defects or unresolved P0/P1.
