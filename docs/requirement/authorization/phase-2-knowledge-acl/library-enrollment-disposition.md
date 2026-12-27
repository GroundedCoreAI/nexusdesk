# Proposed per-library enrollment disposition

> Template, 2026-12-05. No production library enrolled or seeded.

Record each library independently. Require scoped identifiers, current
behavior snapshot, target lane, reviewed grants, eligible principals, owner
and rollback plan. A missing row cannot convert a library or authorize a
protected request. Enrolled libraries with empty ACL deny. Approved pilot principal policy:
trusted local/SSO USER binding only, with live role resolution. Service,
channel, unbound and runtime-only pseudoprincipals have no protected access
unless a separate server identity contract is approved.

| Library/scope | Current posture | Proposed lane | Initial ACL / principals | Reviewer | Rollback |
|---|---|---|---|---|---|
| Synthetic KB A / T1/B1/W1 | Legacy | Legacy unchanged | None; original policy | Fixture | Compare before and after |
| Synthetic KB B / T1/B1/W1 | Legacy | Protected after readiness | One USER grant; reject service principals | Fixture | Stop protected reads, retain ACL and audit |

Populate and approve this artifact before migration enrollment. Audit each
applied disposition and demonstrate P2-IT-06 from populated legacy data.

Production inventory owner proposed: JackChow to identify the Knowledge owner.
Obtain scoped inventory from an authorized environment, record candidate SHA
and comparison evidence, and attach the signed disposition before migration
activation. Current production disposition remains unpopulated and blocks
enrollment; synthetic rows are not substitutes.
