"""Upgrade preserves connector rules. Even revoked MENU history blocks rollback."""

import asyncpg
import pytest
from test_authorization_phase_3_grant_migrations import _INSERT_GRANT
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate, query

migration_database = _migration_database


@pytest.mark.postgres
def test_menu_migration_preserves_history(migration_database: str) -> None:
    prior = "0100_connector_grants"
    revision = "0101_menu_access"
    migrate(migration_database, prior)
    query(migration_database, _INSERT_GRANT, "CONNECTOR", "connector:fixture", "INVOKE")
    migrate(migration_database, revision)
    migrate(migration_database, prior, "downgrade")
    assert (
        query(migration_database, "SELECT resource_type FROM resource_grants")[0][0] == "CONNECTOR"
    )
    migrate(migration_database, revision)
    with pytest.raises(asyncpg.CheckViolationError):
        query(migration_database, _INSERT_GRANT, "MENU", "menu:tools", "INVOKE")
    query(migration_database, _INSERT_GRANT, "MENU", "menu:tools", "ACCESS")
    query(
        migration_database, "UPDATE resource_grants SET status='REVOKED' WHERE resource_type='MENU'"
    )
    result = migrate(migration_database, prior, "downgrade", success=False)
    assert "Menu grants must be retained" in result.stderr
    assert query(migration_database, "SELECT count(*) FROM resource_grants")[0][0] == 2


@pytest.mark.postgres
@pytest.mark.parametrize("parent", ["0101_menu_access", "0099_engine_sessions"])
def test_workspace_authorization_and_engine_sessions_share_one_head(
    migration_database: str, parent: str
) -> None:
    migrate(migration_database, parent)
    migrate(migration_database, "head")
    # The head moves as new merge revisions are added (e.g. system settings).
    # Assert a single head that is a descendant of both merge parents, rather
    # than pinning a specific revision id.
    versions = query(migration_database, "SELECT version_num FROM alembic_version")
    assert len(versions) == 1
    assert versions[0][0] != "base"
    # A workspace creates the tenant's built-in role directory on the unified schema.
    query(
        migration_database,
        """INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix)
        VALUES ('fixture','customer-service','Fixture','/')""",
    )
    query(
        migration_database,
        """INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name)
        VALUES ('fixture','customer-service','default','Fixture')""",
    )
    query(migration_database, _INSERT_GRANT, "MENU", "menu:tools", "ACCESS")
    assert query(
        migration_database,
        """SELECT g.subject_id=r.id::text FROM resource_grants g JOIN roles r
        ON r.tenant_id=g.tenant_id AND r.code='operator' WHERE g.resource_id='menu:tools'""",
    )[0][0]
    assert query(
        migration_database,
        "SELECT to_regclass('runtime_engine_sessions') IS NOT NULL",
    )[0][0]
