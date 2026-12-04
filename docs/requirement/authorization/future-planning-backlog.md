# Deferred authorization documentation tasks

> Status: Backlog only; not approved for implementation.
> Created: 2026-12-04
> Basis: Architecture §14; current delivery excludes document content and operational actions.

| Phase | Requirements tasks | Design tasks | Test / acceptance tasks | Entry decision |
|---|---|---|---|---|
| 2 | Define KB/document subjects and inheritance, revocation and history handling | Decide Collection/folder mapping and Knowledge-owned ACL schema; specify pgvector/Milvus prefilter and PostgreSQL recheck | Specify deny/inheritance, multi-KB membership, revoked history and projection lag cases; require no unauthorized content reaches model | Explicitly approve document-content scope; confirm Knowledge owner |
| 2b | Define organization, department and membership lifecycle | Model membership synchronization and version invalidation before enabling subjects | Specify moved/removed memberships, stale cache and cross-organization denial | Separate identity project approved |
| 3 | Write separate stories for each actually available resource | Define immutable identities and enforcement adapters for Skill, Metric and Application/Tab | Specify disabled resources, missing runtimes, metric disclosure and scope tests | Runtime and controlled query path exist; query-only boundary reconsidered explicitly if needed |
| 4 | Define grant administration UX, simulation, audit search and recovery | Reuse existing management audit; specify bounded, authenticated break-glass workflow | Specify simulation consistency, recovery audit and expiry, revoke and administrative access cases | Administrative operations separately approved |

For each activated phase, create a dedicated phase directory with 01–05 and 08 following the lifecycle templates, concrete source paths and migration allocation. Maintain G → US/FR → AC → UT/IT/CM → A/C traceability. Create 06/07 only from actual execution. Write operations and sandbox credentials remain an additional future initiative requiring a separate scope decision.
