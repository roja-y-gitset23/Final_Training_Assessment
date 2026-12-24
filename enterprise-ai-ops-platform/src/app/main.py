import httpx
from fastapi import FastAPI, Response
from pymongo import AsyncMongoClient
from redis.asyncio import Redis
from sqlalchemy import text

from app.api import auth, connectors, documents, rag, records
from app.core.config import settings
from app.db.session import engine

from fastapi.responses import FileResponse

from app.api import agents, auth, connectors, documents, rag, records


app = FastAPI(title="Enterprise AI Ops Platform")

app.include_router(auth.router)
app.include_router(records.router)
app.include_router(connectors.router)
app.include_router(documents.router)
app.include_router(rag.router)
app.include_router(agents.router)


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
    return status