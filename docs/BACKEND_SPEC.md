# Backend Spec

FastAPI (async) · SQLAlchemy 2 + Alembic · Pydantic v2 · JWT + server-side sessions · Celery (optional heavy jobs).

## Layout

```
apps/backend/app/
├── api/v1/routes/     # thin route handlers (17 routers)
├── services/          # business rules: auth, document, processing, intelligence,
│                      # graph, maintenance, compliance, analytics, copilot, rbac…
├── repositories/      # data access; OrgScopedRepository enforces tenancy
├── models/            # SQLAlchemy ORM (org-scoped mixins, enums, state machines)
├── ai/                # extraction, chunking, embeddings, llm providers, tools,
│                      # orchestrator, graph backend (Neo4j + in-memory for tests)
├── core/              # config, security, errors, permissions catalog, logging
└── db/                # engine, session factory, base mixins
```

## Rules that matter

- **Tenancy**: every query through `OrgScopedRepository` — no cross-org reads possible
- **State machines**: work orders and violations have validated transition maps in `models/enums.py`; illegal jumps → 409
- **Auth**: `require_permission("<resource>.<action>")` guards; permissions resolved from DB roles with legacy-role fallback
- **Idempotency**: compliance detection is keyed by (rule, subject); graph sync clears + rebuilds; analyze dedups relationships
- **Offline-first AI**: no LLM key needed — heuristic extractor, deterministic summaries; pluggable via `LLM_PROVIDER`

## Permissions catalog

30+ granular permissions, all `<resource>.<action>`. Assigned to roles, resolved per request:

```
ai.use  ai.configure  ai.admin
analytics.view  analytics.export
audit.view
compliance.view  compliance.manage
documents.view  documents.upload  documents.edit  documents.delete
equipment.view  equipment.create  equipment.update  equipment.delete
graph.view  graph.edit  graph.export
maintenance.view  maintenance.create  maintenance.approve  maintenance.delete
roles.manage  sessions.manage  settings.view  settings.edit
users.read  users.create  users.delete
```

Guard a route with `require_permission("maintenance.approve")`; the resolver reads the user's DB roles (with a legacy single-role fallback). The frontend hides items the user lacks, but the backend is the enforcement point.

## State machines (in `models/enums.py`)

- **Work order**: `draft → pending_approval → approved → assigned → scheduled → in_progress → (waiting_parts | waiting_approval) → completed → closed`, plus `cancelled`
- **Violation**: `detected → assigned → in_progress → resolved → verified → closed`, plus `dismissed`

Each has an explicit allowed-transition map; anything else raises `ConflictError` (409).

## Testing

`python -m pytest tests/` — 19 suites over auth, RBAC, documents, maintenance, compliance, graph, analytics, copilot, retrieval. In-memory SQLite + in-memory storage/graph backends, no containers needed. Frontend: `npx tsc --noEmit`.
