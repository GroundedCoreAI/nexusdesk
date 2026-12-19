"""Unify human role definitions, membership and scoped policy subjects."""

from alembic import op

revision = "0110_unified_roles"
down_revision = "0109_role_actions"
branch_labels = None
depends_on = None

POLICIES = {
    "resource_grants": "'USER','ROLE'",
    "knowledge_acl_bindings": "'USER','ROLE','DEPARTMENT','ORGANIZATION'",
}


def upgrade() -> None:
    op.execute(
        "LOCK TABLE enterprise_users, business_roles, business_role_members, resource_grants, knowledge_acl_bindings IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("ALTER TABLE business_roles RENAME TO roles")
    op.execute("ALTER TABLE business_role_members RENAME TO role_memberships")
    op.execute("""ALTER TABLE roles ALTER COLUMN business_id DROP NOT NULL,
        ALTER COLUMN workspace_id DROP NOT NULL,
        ADD COLUMN code text,
        ADD COLUMN scope_type text NOT NULL DEFAULT 'WORKSPACE',
        ADD UNIQUE(tenant_id,code),
        ADD CHECK ((scope_type='TENANT' AND business_id IS NULL AND workspace_id IS NULL
          AND code IS NOT NULL AND code IN ('admin','operator','viewer') AND retired_at IS NULL)
          OR (scope_type='WORKSPACE' AND business_id IS NOT NULL AND workspace_id IS NOT NULL AND code IS NULL))""")
    op.execute(
        "ALTER TABLE enterprise_users DROP CONSTRAINT enterprise_users_role_check, ADD CHECK (role IN ('admin','operator','viewer','custom'))"
    )
    op.execute("""CREATE FUNCTION ensure_builtin_roles(t text) RETURNS void LANGUAGE sql AS $$
        INSERT INTO roles(id,tenant_id,code,name,scope_type)
        SELECT gen_random_uuid(),t,c,c,'TENANT' FROM unnest(ARRAY['admin','operator','viewer']) c
        ON CONFLICT (tenant_id,code) DO NOTHING
    $$""")
    op.execute("""SELECT ensure_builtin_roles(tenant_id) FROM (
        SELECT tenant_id FROM tenant_workspaces UNION SELECT tenant_id FROM enterprise_users
        UNION SELECT tenant_id FROM resource_grants UNION SELECT tenant_id FROM knowledge_acl_bindings
    ) tenants""")
    op.execute("""DO $$ BEGIN
        IF EXISTS(SELECT FROM role_memberships m JOIN roles r ON r.id=m.role_id
          JOIN enterprise_users u ON u.id=m.user_id WHERE u.tenant_id<>r.tenant_id
          OR (u.role IS NULL AND r.retired_at IS NULL))
        THEN RAISE EXCEPTION 'Reconcile cross-tenant or pending memberships before upgrade'; END IF;
    END $$""")
    op.execute("""INSERT INTO role_memberships(role_id,user_id)
        SELECT r.id,u.id FROM enterprise_users u JOIN roles r ON r.tenant_id=u.tenant_id AND r.code=u.role""")
    op.execute("""CREATE FUNCTION projected_role(uid uuid) RETURNS text LANGUAGE sql STABLE AS $$
        SELECT coalesce(r.code,'custom') FROM roles r JOIN role_memberships m ON m.role_id=r.id
        WHERE m.user_id=uid AND r.retired_at IS NULL
        ORDER BY CASE r.code WHEN 'admin' THEN 1 WHEN 'operator' THEN 2 WHEN 'viewer' THEN 3 ELSE 4 END LIMIT 1
    $$""")
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM enterprise_users WHERE role IS DISTINCT FROM projected_role(id))
         THEN RAISE EXCEPTION 'Role projection mismatch'; END IF; END $$""")
    for table, subjects in POLICIES.items():
        op.execute(f"""DO $$ BEGIN IF EXISTS(SELECT FROM {table} g WHERE g.subject_type IN ('ROLE','BUSINESS_ROLE')
            AND NOT EXISTS(SELECT FROM roles r WHERE r.tenant_id=g.tenant_id AND
            ((g.subject_type='ROLE' AND g.subject_id=r.code) OR
             (g.subject_type='BUSINESS_ROLE' AND g.subject_id=r.id::text AND
              r.workspace_id=g.workspace_id AND r.business_id=g.business_id))))
            THEN RAISE EXCEPTION 'Unresolved {table} role subject'; END IF; END $$""")
        op.execute(f"""UPDATE {table} g SET subject_type='ROLE',subject_id=r.id::text
           FROM roles r WHERE r.tenant_id=g.tenant_id AND ((g.subject_type='ROLE' AND g.subject_id=r.code)
           OR (g.subject_type='BUSINESS_ROLE' AND g.subject_id=r.id::text))""")
        op.drop_constraint(table + "_subject_type_check", table, type_="check")
        op.create_check_constraint(
            table + "_subject_type_check", table, f"subject_type IN ({subjects})"
        )
    op.execute("""CREATE FUNCTION bind_policy_role() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE rid uuid;
        BEGIN
          IF NEW.subject_type IN ('ROLE','BUSINESS_ROLE') THEN
            SELECT id INTO STRICT rid FROM roles WHERE tenant_id=NEW.tenant_id
              AND (scope_type='TENANT' OR (workspace_id=NEW.workspace_id AND business_id=NEW.business_id))
              AND (id::text=NEW.subject_id OR (NEW.subject_type='ROLE' AND code=NEW.subject_id))
              AND (NEW.subject_type='ROLE' OR code IS NULL);
            NEW.subject_type='ROLE'; NEW.subject_id=rid::text;
          END IF;
          RETURN NEW;
        END $$""")
    for table in POLICIES:
        op.execute(f"""CREATE TRIGGER role_subject BEFORE INSERT OR UPDATE OF subject_type,subject_id,tenant_id,business_id,workspace_id
            ON {table} FOR EACH ROW EXECUTE FUNCTION bind_policy_role()""")
    op.execute("""CREATE FUNCTION initialize_role_directory() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          PERFORM ensure_builtin_roles(NEW.tenant_id);
          IF TG_TABLE_NAME='enterprise_users' THEN
            IF NEW.role='custom' THEN RAISE EXCEPTION 'Custom identity requires a role assignment'; END IF;
            INSERT INTO role_memberships(role_id,user_id) SELECT id,NEW.id FROM roles
                WHERE tenant_id=NEW.tenant_id AND code=NEW.role;
          END IF;
          RETURN NEW;
        END $$""")
    for table in ("enterprise_users", "tenant_workspaces"):
        op.execute(
            f"CREATE TRIGGER seed_roles AFTER INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION initialize_role_directory()"
        )
    op.execute("""CREATE FUNCTION refresh_role_member() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE uid uuid;
        BEGIN
          IF TG_OP='UPDATE' THEN RAISE EXCEPTION 'Replace memberships by delete and insert'; END IF;
          IF TG_OP='INSERT' THEN
            uid=NEW.user_id;
            IF NOT EXISTS(SELECT FROM enterprise_users u JOIN roles r ON r.tenant_id=u.tenant_id
               WHERE u.id=uid AND r.id=NEW.role_id AND r.retired_at IS NULL)
            THEN RAISE EXCEPTION 'Invalid role scope'; END IF;
          ELSE uid=OLD.user_id; END IF;
          UPDATE enterprise_users SET role=projected_role(uid) WHERE id=uid AND role IS DISTINCT FROM projected_role(uid);
          RETURN NULL;
        END $$""")
    op.execute(
        "CREATE TRIGGER project_role AFTER INSERT OR DELETE OR UPDATE ON role_memberships FOR EACH ROW EXECUTE FUNCTION refresh_role_member()"
    )
    op.execute("""CREATE FUNCTION refresh_retired_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          UPDATE enterprise_users SET role=projected_role(id)
            WHERE id IN (SELECT user_id FROM role_memberships WHERE role_id=NEW.id)
            AND role IS DISTINCT FROM projected_role(id);
          RETURN NULL;
        END $$""")
    op.execute(
        "CREATE TRIGGER retire_projection AFTER UPDATE OF retired_at ON roles FOR EACH ROW EXECUTE FUNCTION refresh_retired_role()"
    )
    op.execute("""CREATE FUNCTION sync_legacy_identity() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.role IS NOT DISTINCT FROM projected_role(NEW.id) THEN RETURN NULL; END IF;
          IF NEW.role='custom' OR (SELECT count(*) FROM role_memberships m JOIN roles r ON r.id=m.role_id
            WHERE m.user_id=NEW.id AND r.retired_at IS NULL)>1 OR OLD.role='custom'
          THEN RAISE EXCEPTION 'Use explicit role deltas'; END IF;
          DELETE FROM role_memberships WHERE user_id=NEW.id AND role_id IN
            (SELECT id FROM roles WHERE code=OLD.role AND tenant_id=NEW.tenant_id);
          INSERT INTO role_memberships(role_id,user_id) SELECT id,NEW.id FROM roles
            WHERE tenant_id=NEW.tenant_id AND code=NEW.role;
          RETURN NULL;
        END $$""")
    op.execute(
        "CREATE TRIGGER legacy_identity AFTER UPDATE OF role ON enterprise_users FOR EACH ROW EXECUTE FUNCTION sync_legacy_identity()"
    )
    op.execute(
        "CREATE VIEW business_roles AS SELECT id,tenant_id,business_id,workspace_id,name,retired_at FROM roles WHERE code IS NULL WITH LOCAL CHECK OPTION"
    )
    op.execute(
        "CREATE VIEW business_role_members AS SELECT role_id,user_id FROM role_memberships WHERE role_id IN (SELECT id FROM business_roles) WITH LOCAL CHECK OPTION"
    )


def downgrade() -> None:
    op.execute(
        "LOCK TABLE enterprise_users, roles, role_memberships, resource_grants, knowledge_acl_bindings IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""DO $$ BEGIN IF EXISTS(SELECT FROM enterprise_users WHERE role='custom')
      OR EXISTS(SELECT user_id FROM role_memberships m JOIN roles r ON r.id=m.role_id WHERE r.code IS NOT NULL GROUP BY user_id HAVING count(*)>1)
      OR EXISTS(SELECT FROM role_change_receipts)
      THEN RAISE EXCEPTION 'Retain unified roles and restore a verified snapshot'; END IF; END $$""")
    for table, subjects in POLICIES.items():
        op.execute(f"DROP TRIGGER role_subject ON {table}")
        op.drop_constraint(table + "_subject_type_check", table, type_="check")
        op.create_check_constraint(
            table + "_subject_type_check", table, f"subject_type IN ({subjects},'BUSINESS_ROLE')"
        )
        op.execute(f"""UPDATE {table} g SET subject_type=CASE WHEN r.code IS NULL THEN 'BUSINESS_ROLE' ELSE 'ROLE' END,
         subject_id=coalesce(r.code,g.subject_id) FROM roles r WHERE g.subject_type='ROLE' AND g.subject_id=r.id::text""")
    op.execute("DROP VIEW business_role_members, business_roles")
    for fn in (
        "initialize_role_directory",
        "sync_legacy_identity",
        "refresh_role_member",
        "refresh_retired_role",
        "bind_policy_role",
        "projected_role",
        "ensure_builtin_roles",
    ):
        op.execute(f"DROP FUNCTION {fn} CASCADE")
    op.execute("DELETE FROM roles WHERE code IS NOT NULL")
    op.execute(
        "ALTER TABLE roles DROP COLUMN code, DROP COLUMN scope_type, ALTER COLUMN business_id SET NOT NULL, ALTER COLUMN workspace_id SET NOT NULL"
    )
    op.execute("ALTER TABLE roles RENAME TO business_roles")
    op.execute("ALTER TABLE role_memberships RENAME TO business_role_members")
    op.execute(
        "ALTER TABLE enterprise_users DROP CONSTRAINT enterprise_users_role_check, ADD CHECK (role IN ('admin','operator','viewer'))"
    )
