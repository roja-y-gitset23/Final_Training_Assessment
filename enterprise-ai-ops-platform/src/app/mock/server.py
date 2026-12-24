import secrets
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Header, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

app = FastAPI(title="Mock SaaS")
tokens: set[str] = set()
state = {"limited": False}

CONTACTS = [{"id": 1, "name": "Asha"}, {"id": 2, "name": "Ravi"}, {"id": 3, "name": ""}]
TICKETS = [{"id": i, "name": f"Ticket {i}"} for i in range(1, 4)]
FILES = [{"id": 1, "name": "contract.pdf"}, {"id": 2, "name": "pricing.xlsx"}]


def check(authorization: str):
    if authorization.removeprefix("Bearer ") not in tokens:
        raise HTTPException(401, "Invalid token")


@app.get("/oauth/authorize")
def authorize(redirect_uri: str, state: str):
    return RedirectResponse(f"{redirect_uri}?{urlencode({'code': 'demo-code', 'state': state})}")


@app.post("/oauth/token")
def token(grant_type: str = Form(), client_id: str = Form(), client_secret: str = Form()):
    if not client_id or not client_secret:
        raise HTTPException(401, "Bad client")
    access = secrets.token_hex(16)
    tokens.add(access)
    body = {"access_token": access}
    if grant_type != "client_credentials":
        body["refresh_token"] = f"refresh-{secrets.token_hex(8)}"
    return body


@app.get("/crm/contacts")
def contacts(offset: int = 0, limit: int = 2, authorization: str = Header("")):
    check(authorization)
    return {"items": CONTACTS[offset : offset + limit]}


@app.get("/tickets")
def tickets(cursor: int = 0, authorization: str = Header("")):
    check(authorization)
    if not state["limited"]:
        state["limited"] = True
        return JSONResponse({"error": "slow down"}, 429, headers={"Retry-After": "1"})
    following = cursor + 2 if cursor + 2 < len(TICKETS) else None
    return {"items": TICKETS[cursor : cursor + 2], "next_cursor": following}


@app.get("/drive/files")
def files(authorization: str = Header("")):
    check(authorization)
    return {"items": FILES}


sent: dict[str, dict] = {}


@app.post("/crm/activities")
@app.post("/email/send")
def write(body: dict, authorization: str = Header(""), idempotency_key: str = Header()):
    check(authorization)
    sent.setdefault(idempotency_key, body)  # the same key is stored only once
    return {"ok": True}