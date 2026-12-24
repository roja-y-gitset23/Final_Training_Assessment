from alembic import op

revision = "0004"
down_revision = "0003"

TABLES = ("pending_actions", "audit_log")


def upgrade():
    op.execute(
        """CREATE TABLE pending_actions (
            id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
            run_id text NOT NULL, type text NOT NULL CHECK (type IN ('SEND', 'WRITE')),
            payload jsonb NOT NULL, status text NOT NULL DEFAULT 'PENDING',
            decided_by text, created_at timestamptz DEFAULT now())"""
    )
    op.execute(
        """CREATE TABLE audit_log (
            id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
            run_id text, actor text NOT NULL, action text NOT NULL,
            details jsonb NOT NULL, at timestamptz DEFAULT now())"""
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON pending_actions TO app_user")
    op.execute("GRANT SELECT, INSERT ON audit_log TO app_user")
    op.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user")
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING "
            "(tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int)"
        )


def downgrade():
    for table in TABLES:
        op.execute(f"DROP TABLE {table}")