from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.security import bearer, tenant_session
from app.rag import llm, retrieval, sql_tools

router = APIRouter(prefix="/rag")


class Query(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    variant: Literal["vector", "hybrid", "hybrid_rerank"] = "hybrid_rerank"


async def current_role(token=Depends(bearer), s: AsyncSession = Depends(tenant_session)) -> str:
    if not token:  # API keys get the lowest role
        return "user"
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    query = text("SELECT role FROM users WHERE id = :id")
    return await s.scalar(query, {"id": int(claims["sub"])}) or "user"


@router.post("/query")
async def query(
    body: Query, role: str = Depends(current_role), s: AsyncSession = Depends(tenant_session)
):
    chunks = await retrieval.load_chunks(s, role)
    top = await run_in_threadpool(
        retrieval.retrieve, chunks, s.info["tenant_id"], body.question, body.variant
    )
    if not top:
        return {"answer": "No documents available.", "found": False, "sources": []}
    result = await run_in_threadpool(llm.generate, body.question, top)
    sources = [
        {"id": c["id"], "filename": c["filename"], "location": c["location"]}
        for c in top
        if c["id"] in result.sources
    ]
    return {"answer": result.answer, "found": result.found, "sources": sources}


@router.post("/sql")
async def sql(body: Query, s: AsyncSession = Depends(tenant_session)):
    try:
        name, args = await run_in_threadpool(sql_tools.choose_tool, body.question)
        return {"tool": name, "rows": await sql_tools.run_tool(s, name, args)}
    except ValueError as error:
        raise HTTPException(400, str(error))


@router.get("/duplicates")
async def duplicates(s: AsyncSession = Depends(tenant_session)):
    rows = (await s.execute(text("SELECT id, name FROM records WHERE embedding IS NULL"))).all()
    if rows:
        vectors = await run_in_threadpool(retrieval.embed, [r.name for r in rows])
        for row, vector in zip(rows, vectors):
            await s.execute(
                text("UPDATE records SET embedding = CAST(:v AS vector) WHERE id = :id"),
                {"v": str(vector), "id": row.id},
            )
    pairs = await s.execute(
        text(
            "WITH pairs AS (SELECT a.name AS first, b.name AS second, "
            "a.embedding <=> b.embedding AS distance FROM records a "
            "JOIN records b ON a.id < b.id) "
            "SELECT * FROM pairs WHERE distance < 0.1 ORDER BY distance LIMIT 20"
        )
    )
    return [dict(row) for row in pairs.mappings()]