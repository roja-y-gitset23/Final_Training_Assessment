import httpx
from fastapi import FastAPI, Response
from fastapi.responses import FileResponse
from pymongo import AsyncMongoClient
from redis.asyncio import Redis
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app.api import agents, auth, connectors, documents, rag, records
from app.core.config import settings
from app.core.request_logging import log_requests
from app.db.session import engine
from app.rag import llm

app = FastAPI(title="Enterprise AI Ops Platform")
app.middleware("http")(log_requests)

for module in (auth, records, connectors, documents, rag, agents):
    app.include_router(module.router)


@app.get("/ui")
def ui():
    return FileResponse("ui/index.html")


async def check_db():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))


async def check_redis():
    async with Redis.from_url(settings.redis_url) as client:
        await client.ping()


async def check_mongo():
    async with AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=2000) as client:
        await client.admin.command("ping")


async def check_qdrant():
    async with httpx.AsyncClient(timeout=2) as client:
        (await client.get(f"{settings.qdrant_url}/readyz")).raise_for_status()


@app.get("/health")
async def health(response: Response):
    status = {}
    checks = {"db": check_db, "redis": check_redis, "mongo": check_mongo, "qdrant": check_qdrant}
    for name, check in checks.items():
        try:
            await check()
            status[name] = "ok"
        except Exception:
            status[name] = "down"
            response.status_code = 503
    try:  # an LLM outage is reported but does not fail the whole service
        client = llm.client().with_options(timeout=5, max_retries=0)
        await run_in_threadpool(client.models.list)
        status["llm"] = "ok"
    except Exception:
        status["llm"] = "down"
    return status
