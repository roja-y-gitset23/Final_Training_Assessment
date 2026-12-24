# Day 5: Testing, Deployment and Handoff

## Goal

Prove the platform works, prepare it for deployment, and hand it over to the client with clear documents.

## What was built

| Item | What it does |
|---|---|
| Extra tests | 20 tests in total, with 92% code coverage (the target was 80%) |
| MongoDB raw store | Original connector payloads are also saved in MongoDB |
| Request logging | Every request is logged as one JSON line with a request ID |
| Health check | `/health` also reports whether the LLM is reachable |
| Demo scenarios | 5 scenarios, each tested 10 times |
| Cold-start script | Times a build and start from nothing |
| AWS files | Production logging config, deploy script, S3 presigned-URL script and a runbook |
| Client documents | Discovery, data audit, architecture, solution proposals, risk register, presentation outline |
| Code quality | black and ruff run automatically through pre-commit |

## Results

| Check | Result |
|---|---|
| Automated tests | 20 passed |
| Code coverage | 92% (target 80% or more) |
| Tenant isolation demo | 10/10 |
| Repeat sync without duplicates | 10/10 |
| Grounded answer with a source | 10/10 |
| Human approval flow | 10/10 |
| Injection blocked | 10/10 |
| RAGAS best variant (Day 3) | `hybrid_rerank` |
| Cold start (build and start) | _fill in: ___ minutes_ |
| Until `/health` works | _fill in: ___ minutes_ |

The demo counts come from `docs/demo_results.md`. These runs create real rows, so database counts are higher than a single manual run.

## New and changed files

```text
src/app/core/request_logging.py   JSON request logging
src/app/main.py                   (changed) logging and LLM health status
src/app/connectors/sync.py        (changed) raw payloads saved to MongoDB
tests/test_day5.py                tests that raise coverage
scripts/run_demos.py              runs the 5 demo scenarios
scripts/cold_start.ps1            times a clean build and start
scripts/deploy.sh                 deploys on a server
scripts/s3_upload.py              uploads to S3 and prints a 10-minute link
docker-compose.prod.yml           sends logs to AWS CloudWatch
.env.example                      complete list of settings, no secrets
.pre-commit-config.yaml           (changed) ruff fixes simple problems
docs/runbook.md                   AWS deployment steps
docs/discovery.md                 problem, users, metrics and constraints
docs/data_audit.md                the data sources and their quality
docs/architecture.md              architecture diagram
docs/proposals.md                 which technique fits which task
docs/risk_register.md             risks and how they are reduced
docs/presentation.md              30-minute talk outline and answers to objections
docs/demo_scenarios.md            the 5 demo scenarios
docs/demo_results.md              results of the demo runs
```

## Prerequisites

- Days 1 to 4 completed
- `.env` created from `.env.example`, with a working `LLM_API_KEY`
- For repeated demo runs, set `AGENT_RATE_LIMIT=1000` in `.env`, then run `docker compose up -d --force-recreate api worker`

## Setup and run

```powershell
cd C:\Final_Training_Assessment\enterprise-ai-ops-platform
docker compose up -d --build
docker compose ps -a
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed.py
docker compose exec api python scripts/seed_docs.py
```

## How to check it works

### 1. Tests and coverage

```powershell
docker compose exec api pytest --cov=app --cov-report=term-missing --cov-fail-under=80
```

Expected: **20 passed** and `Required test coverage of 80% reached`. The tests call the background task functions directly, because code running inside the Celery worker process is not counted by the coverage tool.

Result:
Required test coverage of 80% reached. Total coverage: 92.14%
================= 20 passed =================

### 2. Demo scenarios

```powershell
docker compose exec -e DEMO_RUNS=2 api python scripts/run_demos.py
docker compose exec api python scripts/run_demos.py
docker compose cp api:/app/docs/demo_results.md docs/demo_results.md
```

Expected: every scenario shows `10/10`. Start with the 2-run practice round. The full run uses about 30 LLM requests.

### 3. Request logs and health

```powershell
curl.exe -i http://localhost:8000/health
docker compose logs api --tail 5
```

Expected: an `X-Request-ID` header, a status for `db`, `redis`, `mongo`, `qdrant` and `llm`, and one JSON log line per request. A problem with the LLM shows `"llm": "down"` but does not make the whole service unhealthy.

### 4. Raw payloads in MongoDB

```powershell
docker compose exec mongo mongosh --quiet --eval "db.getSiblingDB('platform').raw_payloads.countDocuments()"
```

Expected: a number above 0 after a sync has run.
Result:8

### 5. Cold start

```powershell
powershell -ExecutionPolicy Bypass -File scripts\cold_start.ps1
```
Result:
Build and start: 5.8 minutes
Until /health works: 6.0 minutes (ready: True)

**Warning:** this deletes all containers, images and data volumes of this project. It then rebuilds, migrates, waits for `/health` and reseeds the data. Run it last, then run `docker compose exec api pytest -q` once to confirm everything works. Write both printed times in the Results table above.

A fresh build installs large Python packages and downloads the search models, so it may take more than 10 minutes. Report the measured time honestly. To get under 10 minutes on a new server, build the image once, push it to Docker Hub or AWS ECR, and run `docker compose pull` on the server.

### 6. Code quality

```powershell
pre-commit run --all-files
```

Expected: every hook says `Passed`. The first run may reformat files and report `Failed`, so run it again until it passes.

Result:
All done! \u2728 \U0001f370 \u2728
37 files reformatted, 5 files left unchanged.

ruff.....................................................................Passed
(.venv) PS C:\Final_Training_Assessment\enterprise-ai-ops-platform> pre-commit run --all-files
black....................................................................Passed
ruff.....................................................................Passed

## AWS deployment

The files are ready, but the runbook has **not been carried out on a live AWS account**. Steps are in `docs/runbook.md`: EC2, a private S3 bucket with 10-minute presigned links, a least-privilege IAM role, Multi-AZ RDS, CloudWatch logs and a $50 billing alarm.

## Handoff documents

| Document | Purpose |
|---|---|
| `docs/discovery.md` | The client's problem, users and success metrics |
| `docs/data_audit.md` | What data exists and how complete it is |
| `docs/architecture.md` | How the parts connect |
| `docs/proposals.md` | Why each task uses SQL, ML, embeddings, RAG or agents |
| `docs/risk_register.md` | What can go wrong and what is done about it |
| `docs/presentation.md` | The 30-minute talk, the 3-phase roadmap and answers to objections |

The client in these documents is fictional, and the numeric targets are proposals, not measured results.

## Current limitations

- Connectors and email are mocks, not real Salesforce, HubSpot or SMTP accounts.
- The AWS runbook is written but not yet run on a live account.
- The slide deck and the backup video are separate deliverables.
- Cold-start time depends on the machine and the internet speed.
- Test coverage ignores code that only runs inside the Celery worker.
- The UI is plain HTML, which is enough for the assessment and needs no build step.

## Troubleshooting

| Problem | Fix |
|---|---|
| `test_health` fails with 503 after another test calls `/health` | Use a different endpoint in the other test; a pooled database connection from an earlier test loop is the cause |
| Pre-commit reports `Failed` and edits files | Run it again until every hook passes |
| PowerShell blocks `Activate.ps1` | Run `Set-ExecutionPolicy -Scope Process Bypass` |
| Demo run returns 429 | Raise `AGENT_RATE_LIMIT` in `.env`, then recreate the containers |
| LLM error 429 or 503 | The model's daily quota is used up or it is busy; wait or switch the model in `.env` |
| Cold start takes more than 10 minutes | Report the measured time, or use a prebuilt image |
| GitHub blocks the push because of a secret | Remove the key from the commit history, replace the key and never type it into code |
| `.env` change has no effect | Run `docker compose up -d --force-recreate api worker` |

## Security note

Keep API keys only in `.env`, which Git ignores. Before every push, search the code and history for a pasted key, and replace any key that was ever committed.