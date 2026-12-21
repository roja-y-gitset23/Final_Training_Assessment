from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.core.security import create_token, verify_password
from app.db.models import User
from app.db.session import Session

router = APIRouter()


@router.post("/auth/token")
async def login(form: OAuth2PasswordRequestForm = Depends()):
    async with Session() as s:
        user = await s.scalar(select(User).where(User.email == form.username))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": create_token(user.id, user.tenant_id), "token_type": "bearer"}