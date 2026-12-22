# Day 1: Foundation

## Goal

Build a secure, multi-tenant API that runs with one command. Each tenant (company) can see only its own data.

## What was built

| Item | What it does |
|---|---|
| Docker Compose stack | Runs the API, PostgreSQL (pgvector), Redis, MongoDB and Qdrant |
| FastAPI app | Login, record endpoints and a health check |
| Async SQLAlchemy | Database access with a connection pool |
| Alembic migration | Creates the tables and the security policy |
| Row Level Security | The database itself blocks access to another tenant's rows |
| JWT and API-key login | Two ways to prove who you are |
| Seed script | Creates two sample tenants and users |
| Tests | Check isolation, login and health |

## How tenant isolation works

1. The user sends a JWT or an API key.
2. The API finds the tenant ID from it.
3. The API sets `app.tenant_id` for that database transaction.
4. PostgreSQL Row Level Security returns only that tenant's rows.

The API connects as `app_user`, which is not a superuser, so it cannot bypass the policy.

## Project structure

```text
enterprise-ai-ops-platform/
├── src/app/
│   ├── main.py            FastAPI app and health check
│   ├── core/              settings and security (JWT, API key)
│   ├── api/               login and record endpoints
│   └── db/                models and database session
├── alembic/               database migrations
├── scripts/seed.py        sample tenants and users
├── tests/                 automated tests
├── Dockerfile             multi-stage, non-root image
├── docker-compose.yml     all services
├── requirements.txt       Python packages
└── .env.example           example settings
```

## Prerequisites

- Docker Desktop (running)
- Git
- Windows PowerShell

## Setup and run

```powershell
cd C:\Final_Training_Assessment\enterprise-ai-ops-platform
copy .env.example .env
docker compose up -d --build
docker compose ps -a
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed.py
```

Run the migration before the seed script. All services should show **Up**.

## API endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | None | Check database, Redis, MongoDB and Qdrant |
| POST | `/auth/token` | Email and password | Get a JWT |
| POST | `/records` | JWT or API key | Create a record |
| GET | `/records` | JWT or API key | List your tenant's records |
| GET | `/records/{id}` | JWT or API key | Get one record |

Swagger UI: http://localhost:8000/docs

## Demo accounts (local development only)

| Tenant | Email | Password | API key |
|---|---|---|---|
| acme | admin@acme.com | Passw0rd! | key-acme |
| globex | admin@globex.com | Passw0rd! | key-globex |

## How to check it works

```powershell
curl.exe http://localhost:8000/health

$body = @{ external_id = "demo-1"; name = "Acme deal" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/records -Headers @{ "X-API-Key" = "key-acme" } -ContentType "application/json" -Body $body

# Acme sees the record
Invoke-RestMethod -Uri http://localhost:8000/records -Headers @{ "X-API-Key" = "key-acme" }

# Globex gets an empty list
Invoke-RestMethod -Uri http://localhost:8000/records -Headers @{ "X-API-Key" = "key-globex" }
```

## Run the tests

```powershell
docker compose exec api pytest -v --cov=app
```

Expected result for Day 1 alone: 3 tests pass (tenant isolation, login and auth, health).

## Stop the project

```powershell
docker compose down
```

Use `docker compose down -v` only to delete all data.



