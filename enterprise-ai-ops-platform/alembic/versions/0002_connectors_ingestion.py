from alembic import op

revision = "0002"
down_revision = "0001"

TABLES = ("dead_letters", "documents", "chunks")


def upgrade():
    op.execute("ALTER TABLE records ADD COLUMN content_hash text")
    op.execute(
        """CREATE TABLE dead_letters (
            id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
            source text NOT NULL, payload jsonb NOT NULL, payload_hash text NOT NULL,
            error text NOT NULL, created_at timestamptz DEFAULT now(),
            UNIQUE (tenant_id, source, payload_hash))"""
    )
    op.execute(
        """CREATE TABLE documents (
            id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
            filename text NOT NULL, sha256 text NOT NULL, status text NOT NULL,
            allowed_role text NOT NULL DEFAULT 'all', UNIQUE (tenant_id, filename))"""
    )
    op.execute(
        """CREATE TABLE chunks (
            id serial PRIMARY KEY, tenant_id int NOT NULL REFERENCES tenants(id),
            document_id int NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            seq int NOT NULL, location text NOT NULL, content text NOT NULL)"""
    )
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO app_user")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} USING "
            "(tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int)"
        )
    op.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user")


def downgrade():
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE {table}")
    op.execute("ALTER TABLE records DROP COLUMN content_hash")