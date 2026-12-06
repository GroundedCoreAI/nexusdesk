# Authorization migration allocation register

> Status: Knowledge ACL merged. Directory projection and Knowledge subject expansion reserved on their development branch.
> Updated: 2026-12-05 (Asia/Shanghai); development-head state re-verified 2026-12-06 (Asia/Shanghai).
> Proposed allocation owner: JackChow, to confirm.
> Last verified integration: `fcc0d05` (2026-12-06), with single head `0085_knowledge_acl`. The development branch was cut at `ebf0d12`.

| Work key | Change | Dependency | Revision / down_revision |
|---|---|---|---|
| M-KNOWLEDGE-ACL | Knowledge-owned ACL, enrollment and revision | Phase 2A design freeze | `0085_knowledge_acl` / `0084_authorization_grants` |
| M-ORG-IDENTITY | Directory projection and sync | Trusted synthetic-source development | `0086_directory_projection` / `0085_knowledge_acl` |
| M-ORG-ACL-SUBJECTS | Knowledge subject expansion | M-KNOWLEDGE-ACL and verified synthetic identity sync | `0087_knowledge_org_subjects` / `0086_directory_projection` |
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

- M-ORG-IDENTITY. Reserved 2026-12-06 on
  `feat/authorization-phase-2b-organization-department` against integration
  `ebf0d12`, after verifying its single Alembic head.

- M-ORG-ACL-SUBJECTS. Reserved 2026-12-06 for the default-off review
  remediation on `feat/authorization-phase-2b-organization-department`.
  Creation of the schema is independent of production activation.

Both M-ORG-IDENTITY and M-ORG-ACL-SUBJECTS revisions are part of the Phase 2b
candidate fully accepted by owner JackChow on 2026-12-06. They remain
uncommitted on the development branch; the verdict does not grant production
activation.
