import hashlib
import json
import logging
from contextlib import asynccontextmanager

from pymongo import AsyncMongoClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings

logger = logging.getLogger("app")

UPSERT = text(
    """INSERT INTO records (tenant_id, external_id, name, data, content_hash)
    VALUES (:tenant_id, :external_id, :name, CAST(:data AS jsonb), :hash)
    ON CONFLICT (tenant_id, external_id) DO UPDATE
    SET name = EXCLUDED.name, data = EXCLUDED.data, content_hash = EXCLUDED.content_hash
    WHERE records.content_hash IS DISTINCT FROM EXCLUDED.content_hash"""
)
DEAD = text(
    """INSERT INTO dead_letters (tenant_id, source, payload, payload_hash, error)
    VALUES (:tenant_id, :source, CAST(:payload AS jsonb), :hash, :error)
    ON CONFLICT (tenant_id, source, payload_hash) DO NOTHING"""
)


def digest(payload: str) -> str:
    return hashlib.sha256(payload.encode()).hexdigest()


@asynccontextmanager
async def tenant_db(tenant_id: int):
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)}
            )
            yield conn
    finally:
        await engine.dispose()


async def dead_letter(tenant_id: int, source: str, item, error: str):
    payload = json.dumps(item, sort_keys=True)
    async with tenant_db(tenant_id) as conn:
        await conn.execute(
            DEAD,
            {
                "tenant_id": tenant_id,
                "source": source,
                "payload": payload,
                "hash": digest(payload),
                "error": error,
            },
        )


async def save_raw(mongo, tenant_id: int, external_id: str, item: dict):
    """Keep the original payload in MongoDB. A MongoDB problem must not stop the sync."""
    try:
        await mongo.platform.raw_payloads.update_one(
            {"tenant_id": tenant_id, "external_id": external_id},
            {"$set": {"payload": item}},
            upsert=True,
        )
    except Exception as error:
        logger.warning("raw payload not saved: %s", type(error).__name__)


async def save_items(tenant_id: int, source: str, items: list) -> dict:
    result = {"changed": 0, "unchanged": 0, "dead": 0}
    async with AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=2000) as mongo:
        for item in items:
            if not item.get("id") or not item.get("name"):
                await dead_letter(tenant_id, source, item, "missing id or name")
                result["dead"] += 1
                continue
            payload = json.dumps(item, sort_keys=True)
            async with tenant_db(tenant_id) as conn:
                done = await conn.execute(
                    UPSERT,
                    {
                        "tenant_id": tenant_id,
                        "external_id": f"{source}:{item['id']}",
                        "name": item["name"],
                        "data": payload,
                        "hash": digest(payload),
                    },
                )
            await save_raw(mongo, tenant_id, f"{source}:{item['id']}", item)
            result["changed" if done.rowcount else "unchanged"] += 1
    return result
