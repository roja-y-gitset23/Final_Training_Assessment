import asyncio
import os

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.security import hash_key, hash_password
from app.db.models import Tenant, User


async def main():
    engine = create_async_engine(os.environ["MIGRATION_DATABASE_URL"])
    async with async_sessionmaker(engine)() as s, s.begin():
        for name in ("acme", "globex"):
            if await s.scalar(select(Tenant).where(Tenant.name == name)):
                continue
            tenant = Tenant(name=name, api_key_hash=hash_key(f"key-{name}"))
            s.add(tenant)
            await s.flush()
            s.add(
                User(
                    tenant_id=tenant.id,
                    email=f"admin@{name}.com",
                    password_hash=hash_password("Passw0rd!"),
                )
            )
        await s.flush()
        await s.execute(text("UPDATE users SET role = 'admin' WHERE email LIKE 'admin@%'"))
    await engine.dispose()
    print("Seeded")


asyncio.run(main())