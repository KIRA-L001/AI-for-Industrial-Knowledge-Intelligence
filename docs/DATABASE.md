# Database

PostgreSQL is the system of record; Neo4j (graph projection), Qdrant (vectors), MinIO (files), Redis (cache/queue) are derived stores that can be rebuilt.

## Tables (all org-scoped unless noted)

| Table | Purpose |
|-------|---------|
| `organizations`, `users` | Tenancy + accounts (`is_active`/`is_verified` drive join-approval flow) |
| `roles`, `permissions`, `role_permissions`, `user_roles` | DB-backed RBAC, seeded per org |
| `sessions`, `audit_logs` | Server-side sessions (revocable), append-only audit trail |
| `projects`, `plants`, `departments` | Catalog / grouping |
| `documents`, `document_pages` | Uploads (visibility: public/private, uploaded_by) + extracted page text |
| `chunks`, `entities`, `relationships` | Knowledge store: retrievable text + graph source of truth |
| `equipment` | Assets: tag, type, status, criticality |
| `work_orders`, `work_order_events` | Maintenance lifecycle + append-only history |
| `compliance_rules`, `violations`, `violation_events` | Rules engine config + detected breaches + history |
| `org_settings` | Per-org settings sections |

## Key relationships

```
organization ─┬─ users ─── user_roles ─── roles
              ├─ documents ─── document_pages / chunks / entities
              ├─ equipment ─┬─ work_orders ─── work_order_events
              │             └─ violations ─── violation_events
              └─ compliance_rules
entities ── relationships ── entities     (projected to Neo4j on sync)
```

## Migrations

Alembic, 12 revisions, run automatically on backend container start (`alembic upgrade head`).
