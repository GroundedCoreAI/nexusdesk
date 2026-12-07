"""Migration tests for the additional exact authorization resource/action pairs."""

import asyncpg
import pytest
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate, query

migration_database = _migration_database
_PARENT = "0087_knowledge_org_subjects"

_INSERT_GRANT = """
    INSERT INTO resource_grants(
        id,tenant_id,business_id,workspace_id,subject_type,subject_id,
        resource_type,resource_id,resource_version,action,effect,policy_version,
        reason,created_by,updated_by
    ) VALUES (gen_random_uuid(),'fixture','customer-service','default','ROLE','operator',
              $1,$2,'v1',$3,'ALLOW',1,'FIXTURE','fixture','fixture')
"""


@pytest.mark.postgres
def test_phase_three_upgrade_retains_legacy_tool_grant(migration_database):
    migrate(migration_database, _PARENT)
    query(migration_database, _INSERT_GRANT, "TOOL", "tool:customer.ticket.lookup", "INVOKE")
    migrate(migration_database, "head")
    assert query(migration_database, "SELECT resource_type,action FROM resource_grants")[0][:] == (
        "TOOL",
        "INVOKE",
    )
    with pytest.raises(asyncpg.CheckViolationError):
        query(migration_database, _INSERT_GRANT, "TAB", "tab:fixture.experience", "QUERY")
    migrate(migration_database, _PARENT, "downgrade")
    assert query(migration_database, "SELECT count(*) FROM resource_grants")[0][0] == 1


@pytest.mark.postgres
@pytest.mark.parametrize(
    "revision, parent, kind, action",
    [
        ("0088_skill_use_grants", _PARENT, "SKILL", "USE"),
        ("0089_sealed_metric_grants", "0088_skill_use_grants", "METRIC", "QUERY"),
        ("0090_application_tab_grants", "0089_sealed_metric_grants", "TAB", "ACCESS"),
    ],
)
def test_phase_three_downgrade_retains_populated_grant(
    migration_database, revision, parent, kind, action
):
    migrate(migration_database, revision)
    query(migration_database, _INSERT_GRANT, kind, "fixture", action)
    failure = migrate(migration_database, parent, "downgrade", success=False)
    assert "must be retained" in failure.stderr
    assert query(migration_database, "SELECT count(*) FROM resource_grants")[0][0] == 1


@pytest.mark.postgres
def test_sealed_snapshot_survives_rejected_mutation_and_downgrade(migration_database):
    migrate(migration_database, "0089_sealed_metric_grants")
    query(
        migration_database,
        """INSERT INTO sealed_run_count_snapshots VALUES
           ('fixture','customer-service','default','2026-12-07','{"completed":5,"failed":3}')""",
    )
    mutations = (
        "UPDATE sealed_run_count_snapshots SET counts='{}'",
        "DELETE FROM sealed_run_count_snapshots",
    )
    for statement in mutations:
        with pytest.raises(asyncpg.RaiseError, match="Sealed Metric snapshots are immutable"):
            query(migration_database, statement)
    failure = migrate(migration_database, "0088_skill_use_grants", "downgrade", success=False)
    assert "snapshots must be retained" in failure.stderr
    assert (
        query(migration_database, "SELECT counts->>'failed' FROM sealed_run_count_snapshots")[0][0]
        == "3"
    )
