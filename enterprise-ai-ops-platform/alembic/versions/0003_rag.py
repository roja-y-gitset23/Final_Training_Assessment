from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("ALTER TABLE users ADD COLUMN role text NOT NULL DEFAULT 'user'")
    op.execute("ALTER TABLE records ADD COLUMN embedding vector(384)")
    op.execute("CREATE INDEX ix_records_data ON records USING gin (data)")
    op.execute("CREATE INDEX ix_chunks_document ON chunks (document_id)")
    op.execute(
        """CREATE FUNCTION clear_embedding() RETURNS trigger AS $$
        BEGIN NEW.embedding := NULL; RETURN NEW; END $$ LANGUAGE plpgsql"""
    )
    op.execute(
        """CREATE TRIGGER records_name_changed BEFORE UPDATE OF name ON records
        FOR EACH ROW WHEN (OLD.name IS DISTINCT FROM NEW.name)
        EXECUTE FUNCTION clear_embedding()"""
    )


def downgrade():
    op.execute("DROP TRIGGER records_name_changed ON records")
    op.execute("DROP FUNCTION clear_embedding")
    op.execute("DROP INDEX ix_records_data")
    op.execute("DROP INDEX ix_chunks_document")
    op.execute("ALTER TABLE records DROP COLUMN embedding")
    op.execute("ALTER TABLE users DROP COLUMN role")