import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import urlencode

from celery.result import AsyncResult
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from redis import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.client import ApiClient
from app.connectors.sources import SOURCES
from app.core.config import settings
from app.core.security import current_tenant, tenant_session
from app.worker.celery_app import celery
from app.worker.tasks import process_event, sync_source

router = APIRouter()
redis = Redis.from_url(settings.redis_url, decode_responses=True)
CALLBACK = f"{settings.app_public_url}/connectors/oauth/callback"


@router.get("/connectors/oauth/login")
def oauth_login(tenant_id: int = Depends(current_tenant)):
    state = secrets.token_urlsafe(16)
    redis.setex(f"state:{state}", 300, tenant_id)
    query = urlencode({"redirect_uri": CALLBACK, "state": state})
    return {"authorize_url": f"{settings.mock_public_url}/oauth/authorize?{query}"}


@router.get("/connectors/oauth/callback")
def oauth_callback(code: str, state: str):
    tenant_id = redis.getdel(f"state:{state}")
    if not tenant_id:
        raise HTTPException(400, "Invalid or expired state")
    client = ApiClient(int(tenant_id), "authorization_code")
    client.fetch_token({"grant_type": "authorization_code", "code": code})
    return {"connected": True}


@router.post("/connectors/{source}/sync", status_code=202)
def sync(source: str, tenant_id: int = Depends(current_tenant)):
    if source not in SOURCES:
        raise HTTPException(404, "Unknown source")
    return {"task_id": sync_source.delay(tenant_id, source).id}


@router.get("/connectors/tasks/{task_id}", dependencies=[Depends(current_tenant)])
def task_status(task_id: str):
    task = AsyncResult(task_id, app=celery)
    return {"state": task.state, "result": task.result if task.successful() else None}


@router.get("/connectors/dlq")
async def dlq(s: AsyncSession = Depends(tenant_session)):
    rows = await s.execute(text("SELECT source, payload, error FROM dead_letters ORDER BY id"))
    return [dict(row) for row in rows.mappings()]


def sign(tenant_id: int, timestamp: str, body: bytes) -> str:
    key = hmac.new(settings.webhook_secret.encode(), str(tenant_id).encode(), hashlib.sha256)
    return hmac.new(key.digest(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


@router.post("/webhooks/events", status_code=202)
async def webhook(
    request: Request,
    x_tenant_id: int = Header(),
    x_timestamp: str = Header(),
    x_signature: str = Header(),
):
    body = await request.body()
    expected = sign(x_tenant_id, x_timestamp, body)
    if not hmac.compare_digest(expected.encode(), x_signature.encode()):
        raise HTTPException(401, "Bad signature")
    if not x_timestamp.isdigit() or abs(time.time() - int(x_timestamp)) > 300:
        raise HTTPException(401, "Old timestamp")
    task = process_event.delay(x_tenant_id, json.loads(body))
    return {"task_id": task.id}