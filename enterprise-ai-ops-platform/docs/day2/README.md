# Day 2: Enterprise Connectors and Document Ingestion

## Goal

Connect the platform to business systems (CRM, ticketing, drive) and read company documents in the background, without creating duplicates.

## What was built

| Item | What it does |
|---|---|
| Mock SaaS server | A fake CRM, ticket system and drive, so no real accounts are needed |
| OAuth 2.0 | CRM uses a user login; tickets and drive use an app login |
| Token refresh | An expired token (401) is renewed automatically |
| Retry | A rate limit (429) is retried after a wait |
| Pagination | CRM uses offset paging; tickets use cursor paging |
| Idempotent sync | `ON CONFLICT` plus a SHA-256 hash means repeat syncs add nothing |
| Dead-letter queue | Bad records are saved for review instead of stopping the sync |
| Signed webhook | HMAC-SHA256 and a 5-minute time limit prove who sent an event |
| Celery worker | Runs slow jobs in the background |
| Document ingestion | Reads PDF (with OCR), Word, Excel, CSV and HTML into chunks |

## How it works

- **Sync:** API → Redis queue → Celery worker → connector → PostgreSQL
- **Upload:** API saves the file → worker parses and chunks it → PostgreSQL

Every table uses Row Level Security, so tenants stay separate.

## New project structure

```text
src/app/
├── connectors/    OAuth client, data sources, sync logic
├── ingestion/     file parsers, OCR and chunking
├── worker/        Celery app and background tasks
├── mock/          fake SaaS server
└── api/           connector, webhook and document endpoints
alembic/versions/0002_connectors_ingestion.py
tests/test_day2.py
tests/conftest.py
```

## Prerequisites

- Day 1 completed and working
- These lines added to `.env` (also in `.env.example`):

```text
WEBHOOK_SECRET=local-webhook-secret-change-me
OAUTH_CLIENT_ID=demo-client
OAUTH_CLIENT_SECRET=demo-secret
MOCK_URL=http://mock:9000
MOCK_PUBLIC_URL=http://localhost:9000
APP_PUBLIC_URL=http://localhost:8000
UPLOAD_DIR=/data/uploads
```

## Setup and run

```powershell
cd C:\Final_Training_Assessment\enterprise-ai-ops-platform
docker compose up -d --build
docker compose ps -a
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed.py
```

You should see **7 services Up**: api, worker, mock, db, redis, mongo and qdrant.

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/connectors/oauth/login` | Get the CRM authorization URL |
| GET | `/connectors/oauth/callback` | Complete the CRM login |
| POST | `/connectors/{source}/sync` | Sync `crm`, `tickets` or `drive` |
| GET | `/connectors/tasks/{task_id}` | Check a sync task |
| GET | `/connectors/dlq` | View failed records |
| POST | `/webhooks/events` | Receive a signed event |
| POST | `/documents/ingest` | Upload a file (up to 10 MB) |
| GET | `/documents/{id}` | Check ingestion status |

The callback uses a one-time `state` value and the webhook uses a signature. The other endpoints need a JWT or API key.

## How to check it works

```powershell
$h = @{ "X-API-Key" = "key-acme" }

# 1. Connect the CRM (a browser tab opens)
$login = Invoke-RestMethod http://localhost:8000/connectors/oauth/login -Headers $h
Start-Process $login.authorize_url

# 2. Sync and check the result
$task = Invoke-RestMethod -Method Post http://localhost:8000/connectors/crm/sync -Headers $h
Start-Sleep 3
Invoke-RestMethod "http://localhost:8000/connectors/tasks/$($task.task_id)" -Headers $h

# 3. Run it again: "changed" should be 0
# 4. View the bad record
Invoke-RestMethod http://localhost:8000/connectors/dlq -Headers $h

# 5. Upload a document
"name,plan`nAsha,Gold" | Set-Content sample.csv
curl.exe -H "X-API-Key: key-acme" -F "file=@sample.csv" http://localhost:8000/documents/ingest
```

The mock CRM has one record with an empty name, so it appears in the dead-letter queue.

## Run the tests

```powershell
docker compose exec api pytest -v --cov=app
docker compose logs worker --tail 30
```

Expected result: **6 tests pass** (3 from Day 1 and 3 from Day 2).

## Current limitations

- Connectors use mock data, not real Salesforce, HubSpot or Jira accounts.
- `allowed_role` is stored but not yet used to filter search (planned for Day 3).
- Test coverage is about 71%. The goal is 80% or more, which will be reached with extra tests before submission.

## Troubleshooting

| Problem | Fix |
|---|---|
| Worker exits with `VersionMismatch` | Add `kombu==5.4.2` to `requirements.txt` and rebuild |
| `NameError: name 'app' is not defined` | Put the `include_router` lines after `app = FastAPI(...)` |
| Test error "attached to a different loop" | Add `tests/conftest.py` with the NullPool setting, then rebuild |
