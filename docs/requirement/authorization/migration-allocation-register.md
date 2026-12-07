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
| M-RESOURCE-TYPES | Exact type/action and uniqueness per approved slice | Slice readiness; allocate one row per migration | Reserved: `0088` Skill, `0089` Metric, `0090` Application and Tab |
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

- M-RESOURCE-TYPES / Skill. Reserved `0088_skill_use_grants` with parent `0087_knowledge_org_subjects` on `feat/authorization-phase-3-additional-resources` on 2026-12-07 after verifying the single local head and inspecting integration `2a9e1d5`. The migration adds only the `SKILL/USE` pair.

- M-RESOURCE-TYPES / Metric. Reserved `0089_sealed_metric_grants` on the same branch with parent `0088_skill_use_grants`. It adds `METRIC/QUERY` and an immutable synthetic snapshot table.

- M-RESOURCE-TYPES / Application and Tab. Reserved `0090_application_tab_grants` on the same branch with parent `0089_sealed_metric_grants` for the exact `APPLICATION/ACCESS` and `TAB/ACCESS` pairs.
