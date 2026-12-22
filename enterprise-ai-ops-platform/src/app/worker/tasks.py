import asyncio
from pathlib import Path

import requests
from celery import Task
from sqlalchemy import text

from app.connectors.sources import SOURCES
from app.connectors.sync import dead_letter, save_items, tenant_db
from app.ingestion.parsers import PARSERS, chunk
from app.worker.celery_app import celery


class DeadLetterTask(Task):
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        asyncio.run(dead_letter(args[0], self.name, {"args": args}, str(exc)))


@celery.task(
    base=DeadLetterTask,
    autoretry_for=(requests.RequestException,),
    retry_backoff=True,
    max_retries=3,
)
def sync_source(tenant_id: int, source: str):
    return asyncio.run(save_items(tenant_id, source, list(SOURCES[source](tenant_id))))


@celery.task(base=DeadLetterTask)
def process_event(tenant_id: int, record: dict):
    return asyncio.run(save_items(tenant_id, "crm", [record]))


async def set_status(tenant_id: int, doc_id: int, status: str):
    async with tenant_db(tenant_id) as conn:
        await conn.execute(
            text("UPDATE documents SET status = :s WHERE id = :id"), {"s": status, "id": doc_id}
        )


async def store_chunks(tenant_id: int, doc_id: int, parts: list):
    async with tenant_db(tenant_id) as conn:
        await conn.execute(text("DELETE FROM chunks WHERE document_id = :id"), {"id": doc_id})
        for seq, (location, content) in enumerate(parts):
            await conn.execute(
                text(
                    "INSERT INTO chunks (tenant_id, document_id, seq, location, content) "
                    "VALUES (:t, :d, :s, :l, :c)"
                ),
                {"t": tenant_id, "d": doc_id, "s": seq, "l": location, "c": content},
            )
        await conn.execute(
            text("UPDATE documents SET status = 'done' WHERE id = :id"), {"id": doc_id}
        )


@celery.task(base=DeadLetterTask)
def ingest_document(tenant_id: int, doc_id: int, path: str):
    try:
        file = Path(path)
        parts = [
            (location, piece)
            for location, content in PARSERS[file.suffix](file)
            for piece in chunk(content)
        ]
        asyncio.run(store_chunks(tenant_id, doc_id, parts))
    except Exception:
        asyncio.run(set_status(tenant_id, doc_id, "failed"))
        raise
    return len(parts)