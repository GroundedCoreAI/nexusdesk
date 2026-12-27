"""Apply rolling discovery quota and single-use emergency approval."""

from alembic import op

revision = "0095_governance_review"
down_revision = "0094_governance_emergency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE authorization_governance_rate
            ADD COLUMN accepted_at timestamptz[] NOT NULL DEFAULT '{}',
            ADD CONSTRAINT authorization_governance_rate_bound CHECK (cardinality(accepted_at)<=30)
    """)
    # Legacy buckets have no individual timestamps. Conservatively age their
    # available counts from the end of the bucket or migration time.
    op.execute("""
        UPDATE authorization_governance_rate
        SET accepted_at = array_fill(
            LEAST(statement_timestamp(), window_start + interval '1 minute'),
            ARRAY[greatest(0, least(calls, 30))]
        )
        WHERE window_start + interval '2 minutes' > statement_timestamp()
    """)
    op.drop_column("authorization_governance_rate", "calls")
    op.drop_column("authorization_governance_rate", "window_start")
    op.execute("""
        CREATE FUNCTION guard_emergency_approval_use() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            -- Serialize on the same parent row as the service and retain all
            -- historical use evidence from before the single-use rule.
            PERFORM id FROM authorization_emergency_requests WHERE id=NEW.request_id FOR UPDATE;
            IF EXISTS (
                SELECT 1 FROM authorization_emergency_events
                WHERE request_id=NEW.request_id AND kind='used'
            ) THEN
                RAISE unique_violation USING MESSAGE='Emergency approval already used';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER guard_emergency_approval_use BEFORE INSERT ON authorization_emergency_events
        FOR EACH ROW WHEN (NEW.kind='used') EXECUTE FUNCTION guard_emergency_approval_use()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER guard_emergency_approval_use ON authorization_emergency_events")
    op.execute("DROP FUNCTION guard_emergency_approval_use()")
    op.execute("""
        ALTER TABLE authorization_governance_rate
            ADD COLUMN window_start timestamptz, ADD COLUMN calls integer
    """)
    op.execute("""
        UPDATE authorization_governance_rate SET
            window_start=date_trunc('minute', COALESCE(accepted_at[cardinality(accepted_at)], now())),
            calls=cardinality(accepted_at)
    """)
    op.execute("""
        ALTER TABLE authorization_governance_rate
            ALTER COLUMN window_start SET NOT NULL, ALTER COLUMN calls SET NOT NULL,
            DROP CONSTRAINT authorization_governance_rate_bound
    """)
    op.drop_column("authorization_governance_rate", "accepted_at")
