# Architecture

```
┌────────────┐   REST/SSE   ┌─────────────┐
│  Next.js   │ ───────────► │   FastAPI   │
│  (web:3000)│              │(backend:8000)│
└────────────┘              └──────┬──────┘
                                   │
        ┌──────────┬───────────┬───┴──────┬───────────┬──────────┐
        ▼          ▼           ▼          ▼           ▼          ▼
   PostgreSQL   Redis       MinIO      Neo4j      Qdrant     Celery
   (system of  (cache/     (object    (graph     (vector    (worker)
    record)     queue)      store)     backend)   search)
```

## Backend layering

`routes → services → repositories → models` — routes stay thin, services own business rules, repositories own queries. All tenant data access goes through `OrgScopedRepository` (org filter on every query).

## Key flows

- **Document pipeline**: upload → MinIO + `documents` row → inline text extraction → `analyze` chunks + extracts entities/relationships (line-scoped co-occurrence) → `graph/sync` projects to Neo4j
- **Graph sync**: clears + rebuilds the org projection — document entities **plus live state**: work orders, failure nodes for non-operational equipment, technicians, open violations
- **Compliance engine**: DB-stored rules evaluated on demand and after work-order completion; violations auto-close when their condition clears; board lanes mirror maintenance progress
- **Auth**: JWT access (30 min) + rotating refresh tokens, server-side sessions with instant revocation, account lockout after repeated failed logins

## Data stores — and which is authoritative

| Store | Role | Rebuildable? |
|-------|------|--------------|
| PostgreSQL | System of record (all entities, relationships, state) | No — the source of truth |
| Neo4j | Graph projection for traversal/visualization | Yes — `graph/sync` clears + rebuilds |
| Qdrant | Vector index of document chunks (`kira_chunks`, 384-dim) | Yes — re-embed on re-analyze |
| MinIO | Original uploaded files | Files re-uploadable |
| Redis | Cache + Celery broker/result backend | Ephemeral |

Because everything but Postgres and MinIO is derived, the graph and vector index can be rebuilt at any time without data loss.

## Configuration

All behavior is env-driven (`.env`, defaults in the compose file). Notable groups: **Auth** (`JWT_SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES=30`, `REFRESH_TOKEN_EXPIRE_DAYS=7`), **AI** (`LLM_PROVIDER=none` by default → offline heuristics; `EMBEDDING_DIM=384`), and one connection block per store. Setting `LLM_PROVIDER` + `LLM_API_KEY` upgrades extraction/answers with no code change.

## Deployment

`docker compose -f docker/docker-compose.yml up -d --build` — 8 containers (web, backend, worker, postgres, redis, minio, neo4j, qdrant). Alembic runs `upgrade head` (12 migrations) automatically on backend start. Health probes: `/api/v1/health` (liveness), `/api/v1/ready` (readiness — checks DB + stores).
