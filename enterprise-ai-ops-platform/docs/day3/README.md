# Day 3: Hybrid RAG, SQL Tools and Evaluation

## Goal

Let users ask questions about company documents and get answers that cite their sources. Then measure which search method works best.

## What was built

| Item | What it does |
|---|---|
| Vector search (Qdrant) | Finds text with a similar meaning |
| BM25 keyword search | Finds exact words |
| Reranker | Reorders the top results more carefully |
| Permission filter | PostgreSQL decides which chunks each tenant and role may see |
| Gemini answers | Answers use only retrieved text and are validated with Pydantic |
| Retry and fallback model | Bad JSON is retried; a busy or limited model switches to a backup |
| Versioned prompt | `config/prompts/rag_v1.txt` is tracked in Git |
| SQL tools | The model picks a fixed, read-only query and never writes SQL |
| Duplicate finder | pgvector flags records with very similar names |
| JSONB index | A GIN index on `records.data`, checked with `EXPLAIN ANALYZE` |
| RAGAS evaluation | Scores three search variants on 20 golden questions |

## How a question is answered

1. PostgreSQL returns only the chunks this tenant and role may see.
2. Vector search and BM25 each rank them, and the two rankings are combined.
3. The reranker picks the best 3.
4. Gemini answers using only those 3 chunks and lists the chunk IDs it used.
5. The API checks the JSON, removes any invented source IDs and returns the answer.

Retrieved text is treated as data, so instructions hidden inside a document are ignored. If the documents don't contain the answer, the reply is `found: false`.

## New and changed files

```text
alembic/versions/0003_rag.py     roles, pgvector column, JSONB index
config/prompts/rag_v1.txt        answer prompt (version 1)
src/app/rag/                     retrieval.py, llm.py, sql_tools.py
src/app/api/rag.py               /rag endpoints
data/sample_files/               4 sample documents
data/golden.jsonl                20 questions with correct answers
scripts/seed.py                  (changed) gives seeded admins the admin role
scripts/seed_docs.py             uploads the sample documents
scripts/run_ragas.py             runs the evaluation
tests/test_day3.py               Day 3 tests
docs/ragas_report.md             evaluation results
docs/day3/                       this README and index evidence
```

## Prerequisites

- Days 1 and 2 completed
- A Gemini API key. Add these to `.env`:

```text
LLM_API_KEY=your-gemini-key
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.1-flash-lite
LLM_FALLBACK_MODEL=gemini-3.8-flash
```

Use any two models that your key can call. Free quotas are counted per model per day. Never commit `.env`, and keep `LLM_API_KEY=` empty in `.env.example`.

## Setup and run

```powershell
cd C:\Final_Training_Assessment\enterprise-ai-ops-platform
docker compose up -d --build
docker compose ps -a
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed.py
docker compose exec api python scripts/seed_docs.py
```

- Run the migration **before** the seed script, because the `role` column comes from the migration.
- The first build is slow because it downloads the search models.
- After editing `.env`, run `docker compose up -d --force-recreate api worker`. `docker compose exec` does not re-read `.env`.

## API endpoints

All need a JWT or an API key.

| Method | Path | Purpose |
|---|---|---|
| POST | `/rag/query` | Ask a question about documents |
| POST | `/rag/sql` | Ask a question about records |
| GET | `/rag/duplicates` | Find likely duplicate records |

`/rag/query` has a `variant` field: `vector`, `hybrid` or `hybrid_rerank` (default).

## How to check it works (browser)

In the browser, open http://localhost:8000/docs, click **Authorize**, enter `key-acme`, click **Authorize** in the pop-up, then **Close**. Swagger forgets this login when the page is refreshed.

### 1. Grounded answer (documents)

Run `POST /rag/query` with:

```json
{"question": "What is the refund window?"}
```

Expected: `found` is true, the answer mentions 14 days, and `sources` lists `support_policy.html`.

### 2. SQL tool (records)

Run `POST /rag/sql` with:

```json
{"question": "How many records do we have for each source?"}
```

Expected: status 200 and `"tool": "count_records_by_source"` with a list of counts in `rows`.

The model only chooses one of three fixed, read-only queries and never writes SQL. If `rows` is empty, run the CRM, tickets and drive syncs from Day 2 first.

### 3. Duplicate finder (pgvector)

First create two records with similar names, using `POST /records`:

```json
{"external_id": "d1", "name": "Northwind Traders"}
```
```json
{"external_id": "d2", "name": "Northwind Traders Ltd"}
```

Then run `GET /rag/duplicates`.

Expected: status 200. If the two names are similar enough (distance below 0.1), they appear as a pair with a `distance` value. An empty list is also a valid result, because it only means no pair passed the threshold, so report whatever you get.

If `POST /records` returns 409, those `external_id` values already exist, so use `d3` and `d4`.

### 4. Permissions

A document uploaded with `allowed_role = admin` is visible to the admin login but not to the API key or to other tenants.

### 5. Stored data

```powershell
docker compose exec db psql -U postgres -d platform -P pager=off -c "SELECT d.filename, d.status, count(c.id) AS chunks FROM documents d LEFT JOIN chunks c ON c.document_id = d.id GROUP BY d.id ORDER BY d.filename;"
```

Expected: 4 documents with status `done`.

## Index evidence (EXPLAIN ANALYZE)

The migration creates a GIN index on the JSONB column:

```sql
CREATE INDEX ix_records_data ON records USING gin (data);
```

Run this to see the index used:

```powershell
@'
SET enable_seqscan=off;
EXPLAIN ANALYZE SELECT * FROM records WHERE data @> '{"name": "Asha"}';
'@ | docker compose exec -T db psql -U postgres -d platform -P pager=off
```

Result:

```text
Bitmap Heap Scan on records  (actual time=9.144..9.700 rows=1 loops=1)
  Recheck Cond: (data @> '{"name": "Asha"}'::jsonb)
  ->  Bitmap Index Scan on ix_records_data
```

PostgreSQL used `ix_records_data` to find the row instead of reading the whole table. The table is tiny, so PostgreSQL would normally choose a full scan because it is cheaper. `SET enable_seqscan=off` forces the planner to show the index plan, and the index matters as the data grows.

## Run the tests

```powershell
docker compose exec api pytest -v --cov=app
```

Expected result: **9 tests pass** (3 from Day 1, 3 from Day 2, 3 from Day 3). The Day 3 tests use fake model replies, so they need no API key. They check document permissions, JSON retry and the SQL tool. `tests/conftest.py` (from Day 2) stops "different event loop" errors.

Coverage is about 70%. The final target is 80% or more, which Day 5 addresses.

## Evaluation results (RAGAS, 20 questions)

```powershell
docker compose exec api python scripts/run_ragas.py
docker compose cp api:/app/docs/ragas_report.md docs/ragas_report.md
```

| Variant | Faithfulness | Answer relevancy | Context recall | Context precision |
|---|---|---|---|---|
| vector | 1.000 | 0.912 | 1.000 | 0.917 |
| hybrid | 1.000 | 0.928 | 1.000 | 0.967 |
| hybrid_rerank | 1.000 | 0.935 | 1.000 | 1.000 |

**Result:** `hybrid_rerank` scored best, so it is the default.

**Honest notes:**
- The dataset is small (20 questions, 4 short documents), so the differences amount to about one or two questions.
- In the `vector` and `hybrid` runs, 1 of 80 RAGAS jobs failed with a `StringIO` error. RAGAS leaves failed jobs out of the average.
- A full run takes about 45 minutes and hundreds of model requests. Free-tier daily limits can stop it, so don't rerun it unless needed.

## Current limitations

- API-key users always get the `user` role. Only logged-in admins see admin-only documents.
- Old vectors stay in Qdrant after a document changes, but search ignores them.
- Embeddings and the reranker run on CPU.
- Test coverage is below the 80% target until Day 5.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'fastembed'` | Update `requirements.txt`, then `docker compose build --no-cache api worker` |
| `Pillow` conflict during build | Use `Pillow==10.4.0` |
| `pyarrow requires NumPy 2.0` | Pin `pyarrow==17.0.0` and `datasets==3.2.0`, then rebuild |

