import os

from alembic import op

from app.db.models import Base

revision = "0001"
down_revision = None


def upgrade():
    Base.metadata.create_all(op.get_bind())
    password = os.environ["APP_DB_PASSWORD"]
    op.execute(f"CREATE ROLE app_user LOGIN PASSWORD '{password}'")
    op.execute("GRANT SELECT ON tenants, users TO app_user")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON records TO app_user")
    op.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user")
    op.execute("ALTER TABLE records ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE records FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON records USING "
        "(tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int)"
    )


def downgrade():
    Base.metadata.drop_all(op.get_bind())
    op.execute("DROP ROLE app_user")