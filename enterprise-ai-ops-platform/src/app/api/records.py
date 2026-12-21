from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import tenant_session
from app.db.models import Record

router = APIRouter(prefix="/records")


class RecordIn(BaseModel):
    external_id: str
    name: str
    data: dict = {}


def to_dict(r: Record) -> dict:
    return {"id": r.id, "external_id": r.external_id, "name": r.name, "data": r.data}


@router.post("", status_code=201)
async def create(body: RecordIn, s: AsyncSession = Depends(tenant_session)):
    record = Record(tenant_id=s.info["tenant_id"], **body.model_dump())
    s.add(record)
    try:
        await s.commit()
    except IntegrityError:
        raise HTTPException(409, "external_id already exists")
    return to_dict(record)


@router.get("")
async def list_records(s: AsyncSession = Depends(tenant_session)):
    return [to_dict(r) for r in await s.scalars(select(Record).order_by(Record.id))]


@router.get("/{record_id}")
async def get_record(record_id: int, s: AsyncSession = Depends(tenant_session)):
    record = await s.get(Record, record_id)
    if not record:
        raise HTTPException(404, "Not found")
    return to_dict(record)