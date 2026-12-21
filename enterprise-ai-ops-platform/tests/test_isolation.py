import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app

ACME = {"X-API-Key": "key-acme"}
GLOBEX = {"X-API-Key": "key-globex"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_tenant_isolation(client):
    body = {"external_id": str(uuid.uuid4()), "name": "Secret deal"}
    record_id = client.post("/records", json=body, headers=ACME).json()["id"]
    assert client.get(f"/records/{record_id}", headers=ACME).status_code == 200
    assert client.get(f"/records/{record_id}", headers=GLOBEX).status_code == 404


def test_login_and_auth(client):
    form = {"username": "admin@acme.com", "password": "Passw0rd!"}
    token = client.post("/auth/token", data=form).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/records", headers=headers).status_code == 200
    assert client.get("/records").status_code == 401


def test_health(client):
    assert client.get("/health").status_code == 200