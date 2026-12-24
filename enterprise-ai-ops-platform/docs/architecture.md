# Architecture
```mermaid
flowchart LR
  U[User / UI] --> API[FastAPI]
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
Every table is protected by Row Level Security, and the app connects as a non-superuser.