import hashlib
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select, text

from app.core.config import settings
from app.db.models import Tenant
from app.db.session import Session

bearer = OAuth2PasswordBearer(tokenUrl="auth/token", auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: int, tenant_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    claims = {"sub": str(user_id), "tenant_id": tenant_id, "exp": expires}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


async def current_tenant(token=Depends(bearer), api_key=Depends(api_key_header)) -> int:
    if token:
        try:
            return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["tenant_id"]
        except jwt.PyJWTError:
            raise HTTPException(401, "Invalid or expired token")
    if api_key:
        async with Session() as s:
            query = select(Tenant.id).where(Tenant.api_key_hash == hash_key(api_key))
            tenant_id = await s.scalar(query)
        if tenant_id:
            return tenant_id
    raise HTTPException(401, "Not authenticated")


async def tenant_session(tenant_id: int = Depends(current_tenant)):
    async with Session() as s, s.begin():
        await s.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        s.info["tenant_id"] = tenant_id
        yield s