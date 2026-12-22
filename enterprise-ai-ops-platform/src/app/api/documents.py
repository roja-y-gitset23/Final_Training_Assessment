import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import tenant_session
from app.ingestion.parsers import PARSERS
from app.worker.tasks import ingest_document

router = APIRouter(prefix="/documents")
MAX_BYTES = 10 * 1024 * 1024


@router.post("/ingest", status_code=202)
async def ingest(
    file: UploadFile = File(),
    allowed_role: str = Form("all"),
    s: AsyncSession = Depends(tenant_session),
):
    tenant_id = s.info["tenant_id"]
    name = Path(file.filename).name
    suffix = Path(name).suffix.lower()
    if suffix not in PARSERS:
        raise HTTPException(415, "Unsupported file type")
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "File too large")
    sha = hashlib.sha256(content).hexdigest()
    params = {"t": tenant_id, "f": name, "h": sha, "r": allowed_role}
    existing = await s.scalar(
        text(
            "SELECT id FROM documents WHERE filename = :f AND sha256 = :h "
            "AND allowed_role = :r AND status = 'done'"
        ),
        params,
    )
    if existing:
        return {"id": existing, "status": "unchanged"}
    doc_id = await s.scalar(
        text(
            "INSERT INTO documents (tenant_id, filename, sha256, status, allowed_role) "
            "VALUES (:t, :f, :h, 'queued', :r) ON CONFLICT (tenant_id, filename) DO UPDATE "
            "SET sha256 = :h, status = 'queued', allowed_role = :r RETURNING id"
        ),
        params,
    )
    folder = Path(settings.upload_dir) / str(tenant_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha}{suffix}"
    path.write_bytes(content)
    await s.commit()  # the worker must be able to see the row
    ingest_document.delay(tenant_id, doc_id, str(path))
    return {"id": doc_id, "status": "queued"}


@router.get("/{doc_id}")
async def status(doc_id: int, s: AsyncSession = Depends(tenant_session)):
    row = await s.execute(
        text("SELECT id, filename, status FROM documents WHERE id = :id"), {"id": doc_id}
    )
    if not (found := row.mappings().first()):
        raise HTTPException(404, "Not found")
    return dict(found)