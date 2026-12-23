import time
import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import app
from app.rag import llm, sql_tools


def test_document_permissions(monkeypatch):
    monkeypatch.setattr(
        llm,
        "generate",
        lambda q, chunks: llm.RagAnswer(
            answer="ok", found=True, sources=[c["id"] for c in chunks]
        ),
    )
    code = f"zq{uuid.uuid4().hex}"
    name = f"{code}.html"
    with TestClient(app) as client:
        login = {"username": "admin@acme.com", "password": "Passw0rd!"}
        token = client.post("/auth/token", data=login).json()["access_token"]
        admin = {"Authorization": f"Bearer {token}"}
        doc = client.post(
            "/documents/ingest",
            files={"file": (name, f"<p>The launch codeword is {code}.</p>".encode())},
            data={"allowed_role": "admin"},
            headers=admin,
        ).json()
        for _ in range(60):
            if client.get(f"/documents/{doc['id']}", headers=admin).json()["status"] == "done":
                break
            time.sleep(0.5)

        def seen(headers):
            body = {"question": f"What is the launch codeword {code}?"}
            reply = client.post("/rag/query", json=body, headers=headers).json()
            return name in [s["filename"] for s in reply["sources"]]

        assert seen(admin)
        assert not seen({"X-API-Key": "key-acme"})
        assert not seen({"X-API-Key": "key-globex"})


def test_invalid_json_is_retried(monkeypatch):
    class Out(BaseModel):
        ok: bool

    replies = iter(["not json", '{"ok": true}'])

    def create(**kwargs):
        message = SimpleNamespace(content=next(replies))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(llm, "client", lambda: fake)
    assert llm.ask_json("s", "u", Out).ok


def test_sql_tool(monkeypatch):
    monkeypatch.setattr(sql_tools, "choose_tool", lambda q: ("count_records_by_source", {}))
    with TestClient(app) as client:
        reply = client.post(
            "/rag/sql", json={"question": "Count records"}, headers={"X-API-Key": "key-acme"}
        )
    assert reply.status_code == 200