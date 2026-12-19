"""Separate tenant role identity from workspace assignments and actions."""

from alembic import op

revision = "0111_scoped_assignments"
down_revision = "0110_unified_roles"
branch_labels = depends_on = None

LOCK = """LOCK TABLE enterprise_users, tenant_workspaces, roles, role_memberships,
role_actions, resource_grants, knowledge_acl_bindings IN ACCESS EXCLUSIVE MODE"""
FUNCTIONS = (
    "ensure_builtin_roles(text)",
    "initialize_role_directory()",
    "bind_policy_role()",
    "projected_role(uuid)",
)


def upgrade() -> None:
    op.execute(LOCK)
    op.execute("DROP VIEW business_role_members, business_roles")
    for table, trigger in (
        ("enterprise_users", "legacy_identity"),
        ("enterprise_users", "authz_membership_revision"),
        ("roles", "retire_projection"),
        ("role_memberships", "project_role"),
        ("enterprise_users", "seed_roles"),
        ("tenant_workspaces", "seed_roles"),
        ("knowledge_acl_bindings", "role_subject"),
        ("resource_grants", "role_subject"),
    ):
        op.execute(f"DROP TRIGGER {trigger} ON {table}")
    for fn in FUNCTIONS:
        op.execute(f"ALTER FUNCTION {fn} RENAME TO rollback_{fn.split('(')[0]}")
    op.execute(
        "CREATE TABLE role_cutover_scopes AS SELECT id,business_id,workspace_id FROM roles WHERE code IS NULL"
    )
    op.execute(
        "ALTER TABLE tenant_workspaces ADD CONSTRAINT reserved_scope CHECK (business_id <> '*' AND workspace_id <> '*')"
    )
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM roles r JOIN role_memberships m ON r.id=m.role_id
    WHERE r.code IN ('operator','viewer') AND NOT EXISTS(SELECT FROM tenant_workspaces w WHERE w.tenant_id=r.tenant_id))
    THEN RAISE EXCEPTION 'Reconcile members without a workspace before cutover'; END IF; END $$""")
    for table, pk, key in (
        ("role_memberships", "business_role_members_pkey", "user_id"),
        ("role_actions", "role_actions_pkey", "action_code"),
    ):
        op.execute(
            f"""ALTER TABLE {table} DROP CONSTRAINT {pk}, ADD business_id text, ADD workspace_id text"""
        )
        op.execute(f"""UPDATE {table} t SET business_id=coalesce(r.business_id,'*'),workspace_id=coalesce(r.workspace_id,'*')
            FROM roles r WHERE t.role_id=r.id""")
        op.execute(f"ALTER TABLE {table} ADD PRIMARY KEY(role_id,{key},business_id,workspace_id)")
    op.execute("""WITH previous AS (DELETE FROM role_memberships m USING roles r
        WHERE r.id=m.role_id AND r.code IN ('viewer','operator') RETURNING m.role_id,m.user_id,r.tenant_id)
        INSERT INTO role_memberships(role_id,user_id,business_id,workspace_id)
        SELECT p.role_id,p.user_id,w.business_id,w.workspace_id FROM previous p JOIN tenant_workspaces w USING(tenant_id)""")
    op.execute("""ALTER TABLE roles DROP COLUMN business_id, DROP COLUMN workspace_id, DROP COLUMN scope_type,
        ADD builtin boolean GENERATED ALWAYS AS (code IS NOT NULL) STORED,
        ADD CONSTRAINT protected_code CHECK(code IS NULL OR (code IN ('admin','operator','viewer') AND retired_at IS NULL))""")
    op.execute(
        "CREATE UNIQUE INDEX role_active_name ON roles(tenant_id,lower(name)) WHERE retired_at IS NULL AND code IS NULL"
    )
    op.execute("""CREATE VIEW workspace_roles AS SELECT r.*, w.business_id,w.workspace_id,
        CASE WHEN code='admin' THEN 'TENANT' ELSE 'WORKSPACE' END AS scope_type
        FROM roles r JOIN tenant_workspaces w USING(tenant_id)""")
    op.execute("""CREATE VIEW effective_role_memberships AS SELECT r.tenant_id,r.business_id,r.workspace_id,m.role_id,m.user_id
        FROM role_memberships m JOIN workspace_roles r ON r.id=m.role_id AND r.retired_at IS NULL
        AND (m.business_id='*' OR (m.business_id=r.business_id AND m.workspace_id=r.workspace_id))""")
    op.execute("""CREATE FUNCTION projected_role(uid uuid, biz text DEFAULT NULL, ws text DEFAULT NULL)
        RETURNS text LANGUAGE sql STABLE AS $$
        SELECT coalesce(r.code,'custom') FROM roles r JOIN role_memberships m ON r.id=m.role_id
        WHERE m.user_id=uid AND r.retired_at IS NULL AND ((biz IS NULL AND ws IS NULL) OR m.business_id='*'
        OR (m.business_id=biz AND m.workspace_id=ws))
        ORDER BY CASE r.code WHEN 'admin' THEN 1 WHEN 'operator' THEN 2 WHEN 'viewer' THEN 3 ELSE 4 END LIMIT 1 $$""")
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM enterprise_users WHERE role IS DISTINCT FROM projected_role(id))
        THEN RAISE EXCEPTION 'Role cutover mismatch'; END IF; END $$""")
    op.execute("ALTER TABLE enterprise_users DROP COLUMN role")
    op.execute("""CREATE TRIGGER authz_membership_revision AFTER UPDATE OF enabled ON enterprise_users
        FOR EACH ROW WHEN (OLD.enabled IS DISTINCT FROM NEW.enabled) EXECUTE FUNCTION bump_authorization_revision()""")
    op.execute("""CREATE FUNCTION ensure_builtin_roles(t text) RETURNS void LANGUAGE sql AS $$
        INSERT INTO roles(id,tenant_id,code,name) SELECT gen_random_uuid(),t,c,c
        FROM unnest(ARRAY['admin','operator','viewer']) c ON CONFLICT (tenant_id,code) DO NOTHING $$""")
    op.execute("""CREATE FUNCTION initialize_role_directory() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM ensure_builtin_roles(NEW.tenant_id); RETURN NEW; END $$""")
    op.execute("""CREATE FUNCTION assign_builtin_role(uid uuid, role_code text, biz text DEFAULT NULL, ws text DEFAULT NULL)
        RETURNS void LANGUAGE plpgsql AS $$
        DECLARE rid uuid; t text;
        BEGIN
          SELECT tenant_id INTO STRICT t FROM enterprise_users WHERE id=uid;
          SELECT id INTO STRICT rid FROM roles WHERE tenant_id=t AND code=role_code;
          IF role_code='admin' THEN
            INSERT INTO role_memberships VALUES (rid,uid,'*','*') ON CONFLICT DO NOTHING;
          ELSE
            IF NOT EXISTS (SELECT FROM tenant_workspaces WHERE tenant_id=t AND
              ((biz IS NULL AND ws IS NULL) OR (business_id=biz AND workspace_id=ws)))
              THEN RAISE EXCEPTION 'Missing role workspace'; END IF;
            INSERT INTO role_memberships SELECT rid,uid,business_id,workspace_id FROM tenant_workspaces
              WHERE tenant_id=t AND ((biz IS NULL AND ws IS NULL) OR (business_id=biz AND workspace_id=ws))
              ON CONFLICT DO NOTHING;
          END IF;
        END $$""")
    op.execute("""CREATE FUNCTION validate_role_scope() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE r roles;
        BEGIN
          SELECT * INTO STRICT r FROM roles WHERE id=NEW.role_id AND retired_at IS NULL FOR SHARE;
          IF TG_TABLE_NAME='role_memberships' THEN
            IF NOT EXISTS(SELECT FROM enterprise_users WHERE id=NEW.user_id AND tenant_id=r.tenant_id)
            THEN RAISE EXCEPTION 'Invalid tenant'; END IF;
          ELSIF r.builtin THEN RAISE EXCEPTION 'Protected actions'; END IF;
          IF r.code='admin' THEN
            IF NEW.business_id <> '*' OR NEW.workspace_id <> '*' THEN RAISE EXCEPTION 'Tenant scope required'; END IF;
          ELSE
            PERFORM 1 FROM tenant_workspaces WHERE tenant_id=r.tenant_id AND business_id=NEW.business_id
              AND workspace_id=NEW.workspace_id FOR KEY SHARE;
            IF NOT FOUND THEN RAISE EXCEPTION 'Invalid role workspace'; END IF;
          END IF;
          RETURN NEW;
        END $$""")
    for table in ("role_memberships", "role_actions"):
        op.execute(
            f"CREATE TRIGGER role_scope BEFORE INSERT OR UPDATE ON {table} FOR EACH ROW EXECUTE FUNCTION validate_role_scope()"
        )
    op.execute("""CREATE FUNCTION cleanup_role_scope() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          DELETE FROM role_memberships m USING roles r WHERE r.id=m.role_id AND r.tenant_id=OLD.tenant_id
            AND m.business_id=OLD.business_id AND m.workspace_id=OLD.workspace_id;
          DELETE FROM role_actions a USING roles r WHERE r.id=a.role_id AND r.tenant_id=OLD.tenant_id
            AND a.business_id=OLD.business_id AND a.workspace_id=OLD.workspace_id;
          RETURN OLD;
        END $$""")
    op.execute(
        "CREATE TRIGGER cleanup_scope AFTER DELETE ON tenant_workspaces FOR EACH ROW EXECUTE FUNCTION cleanup_role_scope()"
    )
    op.execute("""CREATE FUNCTION bind_policy_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN IF NEW.subject_type='ROLE' THEN
          SELECT id::text INTO STRICT NEW.subject_id FROM roles WHERE tenant_id=NEW.tenant_id
            AND retired_at IS NULL AND (id::text=NEW.subject_id OR code=NEW.subject_id);
        END IF; RETURN NEW; END $$""")
    triggers()


def triggers() -> None:
    for table in ("enterprise_users", "tenant_workspaces"):
        op.execute(
            f"CREATE TRIGGER seed_roles AFTER INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION initialize_role_directory()"
        )
    for table in ("resource_grants", "knowledge_acl_bindings"):
        op.execute(f"""CREATE TRIGGER role_subject BEFORE INSERT OR UPDATE OF subject_type,subject_id,tenant_id,business_id,workspace_id
          ON {table} FOR EACH ROW EXECUTE FUNCTION bind_policy_role()""")


def downgrade() -> None:
    op.execute(LOCK)
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM roles r LEFT JOIN role_cutover_scopes s USING(id)
      WHERE r.code IS NULL AND (s.id IS NULL OR EXISTS(
      SELECT FROM (SELECT role_id,business_id,workspace_id FROM role_actions UNION ALL
        SELECT role_id,business_id,workspace_id FROM role_memberships UNION ALL
        SELECT subject_id::uuid,business_id,workspace_id FROM resource_grants WHERE subject_type='ROLE' UNION ALL
        SELECT subject_id::uuid,business_id,workspace_id FROM knowledge_acl_bindings WHERE subject_type='ROLE') b
      WHERE b.role_id=r.id AND (b.business_id,b.workspace_id)<>(s.business_id,s.workspace_id))))
      OR EXISTS (SELECT FROM role_memberships m JOIN roles r ON m.role_id=r.id WHERE r.code IN ('viewer','operator')
      GROUP BY m.user_id,m.role_id,r.tenant_id HAVING count(*)<>(SELECT count(*) FROM tenant_workspaces WHERE tenant_id=r.tenant_id))
      THEN RAISE EXCEPTION 'Retain unified roles and restore a verified snapshot'; END IF; END $$""")
    op.execute(
        "ALTER TABLE enterprise_users ADD role text CHECK(role IN ('admin','operator','viewer','custom'))"
    )
    op.execute("UPDATE enterprise_users SET role=projected_role(id)")
    op.execute("DROP VIEW effective_role_memberships,workspace_roles")
    for fn in (
        "cleanup_role_scope()",
        "validate_role_scope()",
        "assign_builtin_role(uuid,text,text,text)",
        *FUNCTIONS,
    ):
        op.execute(
            f"DROP FUNCTION {fn.replace('projected_role(uuid)', 'projected_role(uuid,text,text)')} CASCADE"
        )
    for fn in FUNCTIONS:
        op.execute(f"ALTER FUNCTION rollback_{fn} RENAME TO {fn.split('(')[0]}")
    op.execute("ALTER TABLE tenant_workspaces DROP CONSTRAINT reserved_scope")
    op.execute("DROP INDEX role_active_name")
    op.execute(
        "ALTER TABLE roles DROP CONSTRAINT protected_code,DROP COLUMN builtin,ADD business_id text,ADD workspace_id text,ADD scope_type text NOT NULL DEFAULT 'WORKSPACE'"
    )
    op.execute("UPDATE roles SET scope_type='TENANT' WHERE code IS NOT NULL")
    op.execute(
        "UPDATE roles r SET business_id=s.business_id,workspace_id=s.workspace_id FROM role_cutover_scopes s WHERE r.id=s.id"
    )
    op.execute("DROP TABLE role_cutover_scopes")
    op.execute("""ALTER TABLE roles ADD FOREIGN KEY(tenant_id,business_id,workspace_id) REFERENCES tenant_workspaces ON DELETE CASCADE,
      ADD CHECK ((scope_type='TENANT' AND business_id IS NULL AND workspace_id IS NULL AND code IS NOT NULL AND code IN ('admin','operator','viewer') AND retired_at IS NULL)
      OR (scope_type='WORKSPACE' AND business_id IS NOT NULL AND workspace_id IS NOT NULL AND code IS NULL))""")
    op.execute(
        "CREATE UNIQUE INDEX uq_business_roles_active_name ON roles(tenant_id,business_id,workspace_id,lower(name)) WHERE retired_at IS NULL"
    )
    op.execute(
        "DELETE FROM role_memberships a USING role_memberships b WHERE a.role_id=b.role_id AND a.user_id=b.user_id AND a.ctid<b.ctid"
    )
    op.execute(
        "ALTER TABLE role_memberships DROP COLUMN business_id,DROP COLUMN workspace_id,ADD CONSTRAINT business_role_members_pkey PRIMARY KEY(role_id,user_id)"
    )
    op.execute(
        "ALTER TABLE role_actions DROP COLUMN business_id,DROP COLUMN workspace_id,ADD PRIMARY KEY(role_id,action_code)"
    )
    op.execute(
        "CREATE VIEW business_roles AS SELECT id,tenant_id,business_id,workspace_id,name,retired_at FROM roles WHERE code IS NULL WITH LOCAL CHECK OPTION"
    )
    op.execute(
        "CREATE VIEW business_role_members AS SELECT role_id,user_id FROM role_memberships WHERE role_id IN (SELECT id FROM business_roles) WITH LOCAL CHECK OPTION"
    )
    op.execute("DROP TRIGGER authz_membership_revision ON enterprise_users")
    op.execute(
        "CREATE TRIGGER authz_membership_revision AFTER UPDATE OF role,enabled ON enterprise_users FOR EACH ROW WHEN (OLD.role IS DISTINCT FROM NEW.role OR OLD.enabled IS DISTINCT FROM NEW.enabled) EXECUTE FUNCTION bump_authorization_revision()"
    )
    op.execute(
        "CREATE TRIGGER legacy_identity AFTER UPDATE OF role ON enterprise_users FOR EACH ROW EXECUTE FUNCTION sync_legacy_identity()"
    )
    op.execute(
        "CREATE TRIGGER retire_projection AFTER UPDATE OF retired_at ON roles FOR EACH ROW EXECUTE FUNCTION refresh_retired_role()"
    )
    op.execute(
        "CREATE TRIGGER project_role AFTER INSERT OR DELETE OR UPDATE ON role_memberships FOR EACH ROW EXECUTE FUNCTION refresh_role_member()"
    )
    triggers()
