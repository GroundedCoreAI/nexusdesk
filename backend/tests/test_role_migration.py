"""Upgrade, reconcile, downgrade and retry only in the disposable migration DB."""

from uuid import uuid4

import pytest
from test_execution_migration import migration_database as _migration_database
from test_ticket_migrations import migrate, query

migration_database = _migration_database


@pytest.mark.postgres
@pytest.mark.parametrize(
    "start", ["0109_role_actions", "0107_workspace_delivery", "0101_menu_access"]
)
def test_unified_role_cutover(migration_database, start):
    db = migration_database
    migrate(db, start)
    member, role = uuid4(), uuid4()
    query(
        db,
        "INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix) VALUES ('test','b','Test','/')",
    )
    query(
        db,
        "INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name) VALUES ('test','b','w','Test')",
    )
    query(
        db,
        "INSERT INTO enterprise_users(id,tenant_id,name,role) VALUES ($1,'test','Person','viewer')",
        member,
    )
    query(
        db,
        "INSERT INTO business_roles(id,tenant_id,business_id,workspace_id,name) VALUES ($1,'test','b','w','Custom')",
        role,
    )
    query(db, "INSERT INTO business_role_members(role_id,user_id) VALUES ($1,$2)", role, member)
    for kind, subject in [("ROLE", "viewer"), ("BUSINESS_ROLE", str(role))]:
        query(
            db,
            """INSERT INTO resource_grants(id,tenant_id,business_id,workspace_id,subject_type,subject_id,
                resource_id,resource_version,effect,policy_version,reason,created_by,updated_by)
                VALUES ($1,'test','b','w',$2,$3,'example','v1','ALLOW',1,'TEST','test','test')""",
            uuid4(),
            kind,
            subject,
        )
    migrate(db, "head")
    assert len(query(db, "SELECT id FROM roles WHERE tenant_id='test'")) == 4
    matched = query(
        db,
        """SELECT g.subject_type,r.id FROM resource_grants g JOIN roles r ON r.id::text=g.subject_id
           JOIN role_memberships m ON m.role_id=r.id WHERE m.user_id=$1""",
        member,
    )
    assert len(matched) == 2 and all(r["subject_type"] == "ROLE" for r in matched)
    assert role in {r["id"] for r in matched}
    migrate(db, "0109_role_actions", "downgrade")
    assert {
        r["subject_id"]
        for r in query(db, "SELECT subject_id FROM resource_grants WHERE tenant_id='test'")
    } == {"viewer", str(role)}
    migrate(db, "head")
    query(
        db,
        "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) SELECT id,$1,'b','w' FROM roles WHERE tenant_id='test' AND code='operator'",
        member,
    )
    assert "Retain unified roles" in migrate(db, "0109_role_actions", "downgrade", False).stderr
    assert query(db, "SELECT projected_role($1) AS code", member)[0]["code"] == "operator"


@pytest.mark.postgres
def test_orphan_policy_aborts_conversion(migration_database):
    db = migration_database
    migrate(db, "0109_role_actions")
    query(
        db,
        """INSERT INTO resource_grants(id,tenant_id,business_id,workspace_id,subject_type,subject_id,
               resource_id,resource_version,effect,policy_version,reason,created_by,updated_by)
               VALUES ($1,'test','b','w','BUSINESS_ROLE',$2,'example','v1','DENY',1,'TEST','test','test')""",
        uuid4(),
        str(uuid4()),
    )
    assert "Unresolved resource_grants role subject" in migrate(db, "head", success=False).stderr
    assert (
        query(db, "SELECT version_num FROM alembic_version")[0]["version_num"]
        == "0109_role_actions"
    )
    assert (
        query(db, "SELECT subject_type FROM resource_grants WHERE tenant_id='test'")[0][
            "subject_type"
        ]
        == "BUSINESS_ROLE"
    )


@pytest.mark.postgres
@pytest.mark.parametrize("start", ["0107_workspace_delivery", "0109_role_actions"])
def test_policy_timeline_and_scope_reversal(migration_database, start):
    """Compare identities, rule provenance and allow/deny results at both time edges."""
    db = migration_database
    migrate(db, start)
    member, role = uuid4(), uuid4()
    query(
        db,
        "INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix) VALUES ('test','b','Demo','/')",
    )
    query(
        db,
        "INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name) VALUES ('test','b','a','A'),('test','b','b','B')",
    )
    query(
        db,
        "INSERT INTO enterprise_users(id,tenant_id,name,role) VALUES ($1,'test','Member','viewer')",
        member,
    )
    query(
        db,
        "INSERT INTO business_roles(id,tenant_id,business_id,workspace_id,name) VALUES ($1,'test','b','a','viewer')",
        role,
    )
    query(db, "INSERT INTO business_role_members(role_id,user_id) VALUES ($1,$2)", role, member)
    query(
        db,
        """INSERT INTO resource_grants(id,tenant_id,business_id,workspace_id,subject_type,subject_id,
        resource_id,resource_version,effect,status,policy_version,reason,created_by,updated_by,effective_at,expires_at)
        SELECT gen_random_uuid(),'test','b','a',kind,subject,target,'v1',effect,status,1,'TEST','test','test',
          '2026-01-01 UTC'::timestamptz + starts * interval '1 hour',
          '2026-01-01 UTC'::timestamptz + ends * interval '1 hour'
        FROM (VALUES ('ROLE','viewer','X','ALLOW','ACTIVE',0,5),
            ('BUSINESS_ROLE',$1::text,'X','DENY','ACTIVE',1,3),
            ('ROLE','viewer','Y','ALLOW','ACTIVE',0,5),
            ('BUSINESS_ROLE',$1::text,'Y','DENY','DISABLED',0,5),
            ('BUSINESS_ROLE',$1::text,'Y','DENY','EXPIRED',0,1),
            ('BUSINESS_ROLE',$1::text,'Y','DENY','REVOKED',0,5)) AS
            g(kind,subject,target,effect,status,starts,ends)""",
        str(role),
    )

    def snapshot(modern):
        match = (
            """JOIN effective_role_memberships m ON m.role_id::text=g.subject_id AND m.user_id=$1
            AND (m.tenant_id,m.business_id,m.workspace_id)=(g.tenant_id,g.business_id,g.workspace_id)"""
            if modern
            else """
            JOIN enterprise_users u ON u.id=$1 AND u.tenant_id=g.tenant_id AND
              ((g.subject_type='ROLE' AND g.subject_id=u.role) OR (g.subject_type='BUSINESS_ROLE' AND EXISTS
                (SELECT FROM business_role_members m JOIN business_roles b ON b.id=m.role_id
                 WHERE m.user_id=u.id AND b.id::text=g.subject_id AND b.workspace_id=g.workspace_id
                   AND b.tenant_id=g.tenant_id AND b.business_id=g.business_id)))"""
        )
        return query(
            db,
            f"""WITH matches AS (SELECT g.* FROM resource_grants g {match})
            SELECT resource_id,resource_version,action,step,
              array_agg(id ORDER BY id) AS provenance,
              coalesce(bool_or(effect='ALLOW') FILTER (WHERE active),false)
                AND NOT coalesce(bool_or(effect='DENY') FILTER (WHERE active),false) AS allowed
            FROM matches CROSS JOIN generate_series(-1,5) step
            CROSS JOIN LATERAL (SELECT '2026-01-01 UTC'::timestamptz + step*interval '1 hour' AS at_time) t
            CROSS JOIN LATERAL (SELECT status='ACTIVE' AND effective_at<=at_time AND expires_at>at_time AS active) a
            GROUP BY 1,2,3,4 ORDER BY 1,4""",
            member,
        )

    original = snapshot(False)
    assert [r["allowed"] for r in original] == [
        False,
        True,
        False,
        False,
        True,
        True,
        False,
        False,
        True,
        True,
        True,
        True,
        True,
        False,
    ]
    migrate(db, "head")
    assert snapshot(True) == original
    assert len(query(db, "SELECT id FROM roles WHERE name='viewer' AND tenant_id='test'")) == 2
    assert not query(db, "SELECT FROM role_actions WHERE role_id=$1", role)
    assert not query(
        db, "SELECT FROM effective_role_memberships WHERE role_id=$1 AND workspace_id='b'", role
    )
    migrate(db, "0109_role_actions", "downgrade")
    assert snapshot(False) == original
    migrate(db, "head")
    assert snapshot(True) == original
    query(
        db,
        "INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id) VALUES ($1,$2,'b','b')",
        role,
        member,
    )
    assert "Retain unified roles" in migrate(db, "0110_unified_roles", "downgrade", False).stderr
    assert len(query(db, "SELECT FROM role_memberships WHERE role_id=$1", role)) == 2


@pytest.mark.postgres
def test_pending_custom_membership_requires_reconciliation(migration_database):
    db = migration_database
    migrate(db, "0109_role_actions")
    uid, rid = uuid4(), uuid4()
    query(
        db,
        "INSERT INTO tenant_businesses(tenant_id,business_id,name,route_prefix) VALUES ('test','b','Test','/')",
    )
    query(
        db,
        "INSERT INTO tenant_workspaces(tenant_id,business_id,workspace_id,name) VALUES ('test','b','w','Test')",
    )
    query(
        db,
        "INSERT INTO enterprise_users(id,tenant_id,name,role) VALUES ($1,'test','Pending',NULL)",
        uid,
    )
    query(
        db,
        "INSERT INTO business_roles(id,tenant_id,business_id,workspace_id,name) VALUES ($1,'test','b','w','Member')",
        rid,
    )
    query(db, "INSERT INTO business_role_members(role_id,user_id) VALUES($1,$2)", rid, uid)
    assert "pending memberships" in migrate(db, "head", success=False).stderr
    assert query(db, "SELECT version_num FROM alembic_version")[0][0] == "0109_role_actions"
    assert query(db, "SELECT role FROM enterprise_users WHERE id=$1", uid)[0][0] is None
