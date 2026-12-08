# Authorization migration allocation register

> Status: Phase 4 explorer and governance revisions are reserved in the local development branch.
> Updated: 2026-12-08 (Asia/Shanghai).
> Proposed allocation owner: JackChow, to confirm.
> Last verified integration: `6f95a254` (2026-12-08), with single head `0090_application_tab_grants`. The Phase 4 local head is `0095_governance_review`.

| Work key | Change | Dependency | Revision / down_revision |
|---|---|---|---|
| M-KNOWLEDGE-ACL | Knowledge-owned ACL, enrollment and revision | Phase 2A design freeze | `0085_knowledge_acl` / `0084_authorization_grants` |
| M-ORG-IDENTITY | Directory projection and sync | Trusted synthetic-source development | `0086_directory_projection` / `0085_knowledge_acl` |
| M-ORG-ACL-SUBJECTS | Knowledge subject expansion | M-KNOWLEDGE-ACL and verified synthetic identity sync | `0087_knowledge_org_subjects` / `0086_directory_projection` |
| M-RESOURCE-TYPES | Exact type/action and uniqueness per approved slice | Slice readiness; allocate one row per migration | Reserved: `0088` Skill, `0089` Metric, `0090` Application and Tab |
| M-DECISION-INDEX | Scoped decision query schema/index | Governance T0 policies approved | `0091_governance_explorer` / `0090_application_tab_grants` |
| M-GOVERNANCE-BATCH | Atomic preview and commit records | M-DECISION-INDEX | `0092_governance_batch` / `0091_governance_explorer` |
| M-GOVERNANCE-SIMULATION | Immutable observations and alerts | M-GOVERNANCE-BATCH | `0093_governance_simulation` / `0092_governance_batch` |
| M-GOVERNANCE-EMERGENCY | Emergency request and event record | M-GOVERNANCE-SIMULATION | `0094_governance_emergency` / `0093_governance_simulation` |
| M-GOVERNANCE-REVIEW | Rolling quota and single-use guard | M-GOVERNANCE-EMERGENCY | `0095_governance_review` / `0094_governance_emergency` |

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

- M-DECISION-INDEX. Reserved 2026-12-08 on `feat/authorization-phase-4-governance`
  against integration `6f95a2540096ac3079e55a5ff0bc82d08b0e343e` after
  confirming its single Alembic parent `0090_application_tab_grants`.

- M-GOVERNANCE-BATCH. Reserved `0092_governance_batch` on
  `feat/authorization-phase-4-governance` on 2026-12-08 against its local
  governance parent `0091_governance_explorer` for preview and idempotency state.

- M-GOVERNANCE-SIMULATION. Reserved `0093_governance_simulation` on
  `feat/authorization-phase-4-governance` on 2026-12-08 against
  `0092_governance_batch` for immutable revision inputs and alerts.

- M-GOVERNANCE-EMERGENCY. Reserved `0094_governance_emergency` on
  `feat/authorization-phase-4-governance` on 2026-12-08 against
  `0093_governance_simulation` for the append-only emergency ledger.

- M-GOVERNANCE-REVIEW. Reserved `0095_governance_review` on
  `feat/authorization-phase-4-governance` against `0094_governance_emergency`
  on 2026-12-08 (Asia/Shanghai). This incremental revision preserves upgrades
  from a database already migrated for the previous Phase 4 candidate.
