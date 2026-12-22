import json
import time
import uuid
from urllib.parse import urlsplit

import pytest
import requests
from fastapi.testclient import TestClient

from app.api.connectors import sign
from app.core.config import settings
from app.main import app

ACME = {"X-API-Key": "key-acme"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def wait(check):
    for _ in range(60):
        if result := check():
            return result
        time.sleep(0.5)
    raise AssertionError("Timed out")


def run_sync(client, source):
    task = client.post(f"/connectors/{source}/sync", headers=ACME).json()["task_id"]

    def done():
        body = client.get(f"/connectors/tasks/{task}", headers=ACME).json()
        assert body["state"] != "FAILURE"
        return body["result"]

    return wait(done)


def test_sync_is_idempotent(client):
    url = client.get("/connectors/oauth/login", headers=ACME).json()["authorize_url"]
    url = url.replace(settings.mock_public_url, settings.mock_url)
    target = urlsplit(requests.get(url, allow_redirects=False, timeout=10).headers["location"])
    assert client.get(f"{target.path}?{target.query}").status_code == 200
    for source in ("crm", "tickets", "drive"):
        run_sync(client, source)
        assert run_sync(client, source)["changed"] == 0
    assert client.get("/connectors/dlq", headers=ACME).json()


def test_webhook_signature(client):
    login = {"username": "admin@acme.com", "password": "Passw0rd!"}
    token = client.post("/auth/token", data=login).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    import jwt

    tenant = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])["tenant_id"]
    body = json.dumps({"id": 900, "name": "Webhook lead"}).encode()
    now = str(int(time.time()))
    headers = {"X-Tenant-ID": str(tenant), "X-Timestamp": now}
    good = headers | {"X-Signature": sign(tenant, now, body)}
    bad = headers | {"X-Signature": "wrong"}
    assert client.post("/webhooks/events", content=body, headers=good).status_code == 202
    assert client.post("/webhooks/events", content=body, headers=bad).status_code == 401


def test_ingest_skips_unchanged_file(client):
    name = f"{uuid.uuid4()}.html"
    files = {"file": (name, f"<h1>Policy</h1><p>{name}</p>".encode())}
    first = client.post("/documents/ingest", files=files, headers=ACME).json()
    url = f"/documents/{first['id']}"
    wait(lambda: client.get(url, headers=ACME).json()["status"] == "done")
    second = client.post("/documents/ingest", files=files, headers=ACME).json()
    assert second["status"] == "unchanged"