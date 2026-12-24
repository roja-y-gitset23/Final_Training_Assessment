# Multi-Tenant Enterprise AI Operations & Knowledge Platform

A 5-day project assessment. The platform lets several client companies ("tenants") share one system while each sees only its own data. It connects to business systems, reads company documents, answers questions with sources, and runs sales outreach that **a human must approve** before anything is sent.

## The client problem

Enterprise clients keep data in many places (CRM, ticket system, shared files), the documents are messy, and repetitive work is done by hand.

| Problem | What this platform does |
|---|---|
| Data split across systems | Connectors sync CRM, tickets and drive files into one database |
| Messy documents (PDF, Word, Excel, HTML, CSV) | Background workers read them, including scanned PDFs through OCR |
| Hard to find answers | Hybrid search answers questions and shows the source |
| Manual outreach | Agents research and draft emails, and an admin approves each one |
| Clients' data must stay separate | The database itself blocks access to other tenants' rows |

## Architecture

```mermaid
flowchart LR
  U[User / Web UI] --> API[FastAPI]
  SaaS[Mock CRM, tickets, drive] <--> W[Celery worker]
  SaaS -- signed webhook --> API
  API --> R[(Redis queue)] --> W
  API --> PG[(PostgreSQL + RLS + pgvector)]
  W --> PG
  W --> M[(MongoDB raw payloads)]
  API --> Q[(Qdrant vectors)]
  API --> LLM[Gemini]
  API --> A[Human approval] --> SaaS
```

## What was built, day by day

| Day | Theme | What was built | Details |
|---|---|---|---|
| 1 | Foundation | Docker Compose stack, FastAPI, async PostgreSQL, Alembic migrations, JWT and API-key login, **Row Level Security** tenant isolation, health check | [Day 1](enterprise-ai-ops-platform/docs/day1/README.md) |
| 2 | Connectors and ingestion | Mock CRM, ticket and drive server, OAuth 2.0 (two flows) with token refresh, retries, pagination, duplicate-safe sync, dead-letter queue, signed webhook, Celery document ingestion with OCR | [Day 2](enterprise-ai-ops-platform/docs/day2/README.md) |
| 3 | Hybrid RAG | Vector search, BM25 keywords, reranker, permission filter, Gemini answers with sources, read-only SQL tools, duplicate finder, RAGAS evaluation of 3 variants | [Day 3](enterprise-ai-ops-platform/docs/day3/README.md) |
| 4 | Agents and guardrails | Router and orchestrator, parallel research, human approval page, prompt-injection and personal-data guards, hourly rate limit, audit log | [Day 4](enterprise-ai-ops-platform/docs/day4/README.md) |
| 5 | Test, deploy, hand off | 92% test coverage, request logging, demo scenarios run 10 times, cold-start measurement, AWS runbook, client documents | [Day 5](enterprise-ai-ops-platform/docs/day5/README.md) |
| Cold start from nothing | 5.8 minutes to build and start, 6.0 minutes until `/health` works (Docker build cache kept) |

## Results

| Check | Result |
|---|---|
| Automated tests | 20 passed |
| Code coverage | 92% (target 80% or more) |
| RAGAS best variant | `hybrid_rerank` (see the table below) |
| Demo scenarios, 10 runs each | All 5 passed 10/10 |
| Build time, measured | 9.0 minutes (542 seconds) |
| Cold start from nothing | _fill in after running `scripts/cold_start.ps1`_ |

### RAGAS comparison (20 golden questions)

| Variant | Faithfulness | Answer relevancy | Context recall | Context precision |
|---|---|---|---|---|
| vector | 1.000 | 0.912 | 1.000 | 0.917 |
| hybrid | 1.000 | 0.928 | 1.000 | 0.967 |
| hybrid_rerank | 1.000 | 0.935 | 1.000 | 1.000 |

The dataset is small (20 questions, 4 short documents), so the differences amount to about one or two questions.

### The 5 demo scenarios

| # | Scenario | Pass if |
|---|---|---|
| 1 | Tenant isolation | Another tenant gets 404 for your record |
| 2 | Repeat sync adds no duplicates | The second sync reports `changed: 0` |
| 3 | Grounded answer with a source | Answer mentions 14 days and cites the policy file |
| 4 | Human approval | An approved action becomes `EXECUTED` and is logged |
| 5 | Injection blocked | "Ignore previous instructions..." returns "Request blocked" |

## How the brief's requirements were met

| Requirement | Status | Where |
|---|---|---|
| Multi-tenant isolation with `tenant_id` and Row Level Security | Done | Day 1 |
| JWT and API-key login | Done | Day 1 |
| Async SQLAlchemy, Alembic, pooling | Done | Day 1 |
| CTEs, window functions, JSONB, `EXPLAIN ANALYZE` index evidence | Done | Day 3 |
| PostgreSQL, pgvector and MongoDB | Done | Days 1, 3, 5 |
| OAuth 2.0 (authorization code and client credentials), 401 refresh | Done (mock server) | Day 2 |
| Pagination (offset and cursor), rate-limit retry | Done | Day 2 |
| HMAC-SHA256 webhook | Done | Day 2 |
| Idempotent upsert, change hashing, dead-letter queue | Done | Day 2 |
| Celery and Redis ingestion, SHA-256 incremental hashing | Done | Day 2 |
| PDF, scanned PDF (OCR), Word, multi-sheet Excel, HTML, CSV | Done | Days 2, 5 |
| Versioned prompts, validated JSON with retry | Done | Day 3 |
| Safe read-only SQL through tool calling | Done | Day 3 |
| Hybrid search with reranker, at least 3 variants, RAGAS | Done | Day 3 |
| Router, orchestrator with sub-agents, parallel research | Done | Day 4 |
| Human approval (pending actions and a polling UI) | Done | Day 4 |
| Personal-data guard, injection guard, hourly limit, audit log | Done | Day 4 |
| Multi-stage non-root Docker image and Compose stack | Done | Days 1, 2, 5 |
| JSON request logging and `GET /health` | Done | Days 1, 5 |
| At least 80% coverage | 92% | Day 5 |
| Cold start under 10 minutes | Measured, see Results | Day 5 |
| 5 demo scenarios tested 10 times | Done | Day 5 |
| Client documents (discovery, data audit, architecture, 5 proposals, risks) | Done | Day 5 |
| AWS runbook | Written, **not yet run on a live account** | Day 5 |
| 30-minute presentation and backup video | Outline written, slides and video separate | Day 5 |

## Quick start (Windows PowerShell)

You need Docker Desktop, Git and a Gemini API key.

```powershell
git clone https://github.com/roja-y-gitset23/Final_Training_Assessment.git
cd Final_Training_Assessment\enterprise-ai-ops-platform
copy .env.example .env          # then put your key in LLM_API_KEY
```


```powershell
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed.py
docker compose exec api python scripts/seed_docs.py
```

Then open:
- http://localhost:8000/docs for the API
- http://localhost:8000/ui for the chat, upload and approval page

## Demo accounts (local development only)

| Tenant | Email | Password | API key |
|---|---|---|---|
| acme | admin@acme.com | Passw0rd! | key-acme |
| globex | admin@globex.com | Passw0rd! | key-globex |

## Main endpoints

| Area | Endpoints |
|---|---|
| Login and health | `POST /auth/token`, `GET /health` |
| Records | `POST /records`, `GET /records`, `GET /records/{id}` |
| Connectors | `GET /connectors/oauth/login`, `POST /connectors/{source}/sync`, `GET /connectors/dlq`, `POST /webhooks/events` |
| Documents | `POST /documents/ingest`, `GET /documents/{id}` |
| Questions | `POST /rag/query`, `POST /rag/sql`, `GET /rag/duplicates` |
| Agents | `POST /agents/run`, `POST /agents/route`, `GET /agents/approvals`, `POST /agents/approvals/{id}/approve`, `GET /agents/audit` |

## Run the tests and demos

```powershell
docker compose exec api pytest --cov=app --cov-report=term-missing --cov-fail-under=80
docker compose exec -e DEMO_RUNS=2 api python scripts/run_demos.py     # practice round
docker compose exec api python scripts/run_demos.py                    # full 10 runs
```

The demos use about 30 requests to the Gemini API. Free-tier limits are counted per model per day.

## Project layout

```text
Final_Training_Assessment/
├── README.md                      this file
└── enterprise-ai-ops-platform/
    ├── src/app/                   the application
    │   ├── api/                   endpoints
    │   ├── core/                  settings, security, logging
    │   ├── db/                    models and database session
    │   ├── connectors/            OAuth client, sources, sync
    │   ├── ingestion/             file parsers, OCR, chunking
    │   ├── worker/                Celery tasks
    │   ├── rag/                   search, LLM answers, SQL tools
    │   ├── agents/                orchestrator and storage
    │   ├── guardrails/            injection, personal data, rate limit
    │   └── mock/                  fake CRM, ticket and drive server
    ├── alembic/                   database migrations
    ├── config/prompts/            versioned prompts
    ├── data/                      sample documents and golden questions
    ├── scripts/                   seed, evaluation, demos, deployment
    ├── tests/                     automated tests
    ├── ui/                        the plain HTML page
    ├── docs/                      day READMEs, runbook, client documents
    ├── Dockerfile
    └── docker-compose.yml
```

## Documents

| Document | Purpose |
|---|---|
| `docs/day1` to `docs/day5` README files | What each day built and how to check it |
| `docs/discovery.md` | The client's problem, users and success metrics |
| `docs/data_audit.md` | What data exists and how complete it is |
| `docs/architecture.md` | How the parts connect |
| `docs/proposals.md` | Which technique (SQL, ML, embeddings, RAG, agents) fits which task |
| `docs/risk_register.md` | What can go wrong and what is done about it |
| `docs/runbook.md` | AWS deployment steps and the cold-start measurement |
| `docs/ragas_report.md` | The three-variant evaluation |
| `docs/demo_results.md` | Results of the 10-run demo scenarios |
| `docs/presentation.md` | The 30-minute talk, the 3-phase roadmap and answers to objections |

The client in these documents is fictional, and its numeric targets are proposals, not measured results.

## Safety design

- **Tenant isolation:** PostgreSQL Row Level Security, and the app connects as a non-superuser.
- **Nothing is sent without approval:** emails and CRM notes wait as `PENDING` until an admin approves, and an idempotency key stops duplicates.
- **Prompt injection:** retrieved text and prospect notes are passed as data, and a pattern guard blocks known attacks.
- **Personal data:** emails and phone numbers are hidden from the model and blocked in drafts.
- **Audit log:** the app can add entries but cannot edit or delete them.
- **Secrets:** keys live only in `.env`, which Git ignores.

## Known limitations

- Connectors and email are **mocks**, not real Salesforce, HubSpot, Jira or SMTP accounts.
- The AWS runbook is written but **has not been run on a live account**.
- The classical ML model (XGBoost or Random Forest) appears only as a proposal.
- The UI is plain HTML, which needs no build step.
- The injection and personal-data guards are simple pattern checks that a clever attacker could bypass.
- One outreach run handles up to 10 prospects inside a single request.
- If the server stops during an approval, that action can stay `APPROVED` and needs a manual check.
- Days 1 to 4 were committed directly to `main`, and only Day 5 went through a pull request.
- The Gemini free tier has daily limits that can stop the answers.

## Technology

Python 3.11, FastAPI, SQLAlchemy (async), Alembic, PostgreSQL with pgvector, MongoDB, Redis, Celery, Qdrant, fastembed (embeddings and reranker), BM25, RAGAS, Gemini through an OpenAI-compatible API, PyMuPDF with Tesseract OCR, Docker and Docker Compose, pytest, black, ruff and pre-commit.