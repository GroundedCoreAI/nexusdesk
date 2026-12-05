# Authorization migration allocation register

> Status: Unallocated; maintainer approval pending.
> Updated: 2026-12-05 (Asia/Shanghai)
> Proposed allocation owner: JackChow, to confirm.
> Last verified baseline: integration `c2adbd3`, single head `0084_authorization_grants`.

| Work key | Change | Dependency | Revision / down_revision |
|---|---|---|---|
| M-KNOWLEDGE-ACL | Knowledge-owned ACL, enrollment and revision | Phase 2A design freeze | Unallocated |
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
