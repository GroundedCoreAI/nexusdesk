# Authorization migration allocation register

> Status: Knowledge ACL development revision reserved. Other work keys remain unallocated.
> Updated: 2026-12-05 (Asia/Shanghai); development-head state re-verified 2026-12-06 (Asia/Shanghai).
> Proposed allocation owner: JackChow, to confirm.
> Last verified baseline: integration `db56279`, single head `0084_authorization_grants`.
> Development working tree (verified 2026-12-06): `0085_knowledge_acl` is reserved against `0084_authorization_grants` and is the single head on that tree. It remains uncommitted and has not been merged into integration; the integration baseline above is unchanged.

| Work key | Change | Dependency | Revision / down_revision |
|---|---|---|---|
| M-KNOWLEDGE-ACL | Knowledge-owned ACL, enrollment and revision | Phase 2A design freeze | `0085_knowledge_acl` / `0084_authorization_grants` |
| M-ORG-IDENTITY | Directory projection and sync | Independent identity approval | Unallocated |
| M-ORG-ACL-SUBJECTS | Knowledge subject expansion | M-KNOWLEDGE-ACL and accepted identity sync | Unallocated |
| M-RESOURCE-TYPES | Exact type/action and uniqueness per approved slice | Slice readiness; allocate one row per migration | Unallocated |
| M-DECISION-INDEX | Scoped decision query schema/index | Governance design freeze | Unallocated |

The allocation owner refreshes integration and verifies `alembic heads` before
reserving an ID. Record one unique revision, parent, implementing branch and
allocation date per row before creating files; independent code work does
not reserve a number. Recheck the chain before merging; reconcile an
unmerged reservation if integration advanced, never renumber an applied
migration. Require single-head and clean/populated migration evidence.

## Reservations

- M-KNOWLEDGE-ACL. Reserved 2026-12-05 on
  `feat/authorization-phase-2-knowledge-acl` while addressing the owner's
  development review. Refreshed integration and confirmed the single parent
  head before reservation. This entry records a development revision.
