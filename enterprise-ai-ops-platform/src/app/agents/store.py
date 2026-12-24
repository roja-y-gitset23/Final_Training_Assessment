import json

from sqlalchemy import text

from app.connectors.sync import tenant_db


async def query(tenant_id: int, sql: str, **params) -> list[dict]:
    async with tenant_db(tenant_id) as conn:
        result = await conn.execute(text(sql), params)
        return [dict(r) for r in result.mappings()] if result.returns_rows else []


async def audit(tenant_id: int, actor: str, action: str, run_id=None, **details):
    await query(
        tenant_id,
        "INSERT INTO audit_log (tenant_id, run_id, actor, action, details) "
        "VALUES (:t, :r, :a, :x, CAST(:d AS jsonb))",
        t=tenant_id, r=run_id, a=actor, x=action, d=json.dumps(details),
    )


async def add_action(tenant_id: int, run_id: str, kind: str, payload: dict):
    await query(
        tenant_id,
        "INSERT INTO pending_actions (tenant_id, run_id, type, payload) "
        "VALUES (:t, :r, :k, CAST(:p AS jsonb))",
        t=tenant_id, r=run_id, k=kind, p=json.dumps(payload),
    )