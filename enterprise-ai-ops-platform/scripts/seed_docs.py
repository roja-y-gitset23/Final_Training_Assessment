from pathlib import Path

import httpx

with httpx.Client(base_url="http://localhost:8000", headers={"X-API-Key": "key-acme"}) as api:
    for path in Path("data/sample_files").iterdir():
        response = api.post("/documents/ingest", files={"file": (path.name, path.read_bytes())})
        response.raise_for_status()
        print(path.name, response.json()["status"])