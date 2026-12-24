import csv
import io
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.agents import orchestrator, store
from app.api.rag import current_role
from app.connectors.client import ApiClient
from app.core.config import settings
from app.core.security import bearer, current_tenant, tenant_session
from app.guardrails import guards
from app.rag import llm, retrieval, sql_tools

router = APIRouter(prefix="/agents")
COLUMNS = {"company", "contact_name", "email", "notes"}
PATHS = {"SEND": "/email/send", "WRITE": "/crm/activities"}


def current_actor(token=Depends(bearer), tenant_id: int = Depends(current_tenant)) -> str:
    if not token:
        return "api-key"
    return "user:" + jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["sub"]


class Message(BaseModel):
    message: str = Field(min_length=3, max_length=500)


class Route(BaseModel):
    agent: Literal["rag", "sql", "outreach"]


class Decision(BaseModel):
    body: str | None = Field(None, max_length=3000)


@router.post("/run")
async def run(
    file: UploadFile = File(),
    tenant_id: int = Depends(current_tenant),
    actor: str = Depends(current_actor),
):
    guards.rate_limit(tenant_id, actor)
    content = await file.read(100_001)
    if len(content) > 100_000:
        raise HTTPException(413, "CSV too large")
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        rows = list(reader)
    except (UnicodeDecodeError, csv.Error):
        raise HTTPException(400, "Not a valid UTF-8 CSV")
    if set(reader.fieldnames or []) != COLUMNS or not 1 <= len(rows) <= 10:
        raise HTTPException(400, "Need columns company,contact_name,email,notes and 1-10 rows")
    for row in rows:
        complete = None not in row and all(v is not None for v in row.values())
        if not complete or not guards.EMAIL.fullmatch(row["email"]):
            raise HTTPException(400, "A row is incomplete or has a bad email")
    return await orchestrator.run_outreach(tenant_id, actor, rows)


@router.post("/route")
async def route(
    body: Message,
    actor: str = Depends(current_actor),
    role: str = Depends(current_role),
    s: AsyncSession = Depends(tenant_session),
):
    tenant_id = s.info["tenant_id"]
    guards.rate_limit(tenant_id, actor)
    if guards.has_injection(body.message):
        await store.audit(tenant_id, actor, "blocked_injection")
        raise HTTPException(400, "Request blocked")
    question = guards.mask_pii(body.message)
    system = (
        "Pick an agent: rag (documents and policies), sql (counting or finding records), "
        'outreach (emailing prospects). Reply as JSON: {"agent": "..."}'
    )
    agent = (await run_in_threadpool(llm.ask_json, system, question, Route)).agent
    await store.audit(tenant_id, actor, "routed", agent=agent)
    if agent == "outreach":
        return {"agent": agent, "answer": "Upload a prospect CSV to start outreach."}
    if agent == "sql":
        try:
            name, args = await run_in_threadpool(sql_tools.choose_tool, question)
            rows = await sql_tools.run_tool(s, name, args)
        except ValueError as error:
            raise HTTPException(400, str(error))
        return {"agent": agent, "answer": guards.mask_pii(str(rows))}
    chunks = await retrieval.load_chunks(s, role)
    top = await run_in_threadpool(
        retrieval.retrieve, chunks, tenant_id, question, "hybrid_rerank"
    )
    if not top:
        return {"agent": agent, "answer": "No documents available."}
    result = await run_in_threadpool(llm.generate, question, top)
    return {"agent": agent, "answer": guards.mask_pii(result.answer)}


@router.get("/approvals")
async def approvals(tenant_id: int = Depends(current_tenant)):
    return await store.query(
        tenant_id,
        "SELECT id, run_id, type, payload, status FROM pending_actions "
        "WHERE status IN ('PENDING', 'FAILED') ORDER BY id DESC LIMIT 100",
    )


def admin_only(role: str = Depends(current_role)):
    if role != "admin":
        raise HTTPException(403, "Only an admin can decide")


@router.post("/approvals/{action_id}/approve", dependencies=[Depends(admin_only)])
async def approve(
    action_id: int,
    decision: Decision,
    tenant_id: int = Depends(current_tenant),
    actor: str = Depends(current_actor),
):
    if decision.body and guards.has_pii(decision.body):
        raise HTTPException(400, "Remove personal data from the text")
    claimed = await store.query(  # atomic, so two clicks cannot send twice
        tenant_id,
        "UPDATE pending_actions SET status = 'APPROVED', decided_by = :a "
        "WHERE id = :id AND status IN ('PENDING', 'FAILED') RETURNING type, payload, run_id",
        a=actor, id=action_id,
    )
    if not claimed:
        raise HTTPException(409, "Action not found or already decided")
    action = claimed[0]
    payload = action["payload"]
    if decision.body and action["type"] == "SEND":
        payload = payload | {"body": decision.body}
    try:
        client = ApiClient(tenant_id, "client_credentials")
        key = f"action-{tenant_id}-{action_id}"
        await run_in_threadpool(client.post, PATHS[action["type"]], payload, key)
        status = "EXECUTED"
    except Exception:
        status = "FAILED"
    await store.query(
        tenant_id,
        "UPDATE pending_actions SET status = :s WHERE id = :id",
        s=status, id=action_id,
    )
    await store.audit(tenant_id, actor, status.lower(), action["run_id"], action_id=action_id)
    return {"id": action_id, "status": status}


@router.post("/approvals/{action_id}/reject", dependencies=[Depends(admin_only)])
async def reject(
    action_id: int,
    tenant_id: int = Depends(current_tenant),
    actor: str = Depends(current_actor),
):
    done = await store.query(
        tenant_id,
        "UPDATE pending_actions SET status = 'REJECTED', decided_by = :a "
        "WHERE id = :id AND status IN ('PENDING', 'FAILED') RETURNING run_id",
        a=actor, id=action_id,
    )
    if not done:
        raise HTTPException(409, "Action not found or already decided")
    await store.audit(tenant_id, actor, "rejected", done[0]["run_id"], action_id=action_id)
    return {"id": action_id, "status": "REJECTED"}


@router.get("/audit", dependencies=[Depends(admin_only)])
async def audit_trail(tenant_id: int = Depends(current_tenant)):
    return await store.query(
        tenant_id,
        "SELECT run_id, actor, action, details, at FROM audit_log ORDER BY id DESC LIMIT 100",
    )