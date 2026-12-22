from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.session import Session

# Tests only: open a new connection each time instead of reusing a pooled one
Session.configure(bind=create_async_engine(settings.database_url, poolclass=NullPool))