# KIRA — Project Spec

**Knowledge Intelligence for Rapid Analysis** — an industrial AI operating system that turns plant documents and live operational data into decisions: citation-backed Q&A, a live knowledge graph, predictive maintenance, and automated compliance.

## What it does

| Module | Capability |
|--------|-----------|
| **Documents** | Upload PDF/DOCX/XLSX/CSV/images → auto text extraction → entity extraction into the graph |
| **Knowledge Graph** | 3D force graph of equipment, standards, failures, work orders, technicians, violations — document entities + live plant state |
| **Maintenance** | Work-order kanban with full lifecycle state machine, engineer assignment, MTTR/cost analytics |
| **Compliance** | Configurable rules engine → auto-detects violations, syncs lanes with maintenance progress, auto-closes when conditions clear |
| **Analytics** | Executive dashboard: plant health, availability, compliance score, AI quality metrics, per-minute violation trend |
| **AI Copilot (KIRA)** | Streaming chat orchestrating retrieval, graph, analytics, and compliance tools with citations + confidence |
| **Simulation** | Standalone control page (`/sim-control.html`) drives a live plant simulation: degradation, failures, repairs |

## Roles

- **Lead** (org owner): full control, approves engineer join requests, sees all data
- **Engineer**: joins an existing org (lead approval required), works assigned orders, sees own private docs
- RBAC is DB-backed and permission-granular (`<resource>.<action>`); default roles seeded per org

## Tenancy

Every table is organization-scoped. An engineer registering with an existing org name joins that org (pending approval) instead of creating a new one.

## State machines

**Work order** — `draft → pending_approval → approved → assigned → scheduled → in_progress → (waiting_parts | waiting_approval) → completed → closed` (or `cancelled`). Illegal transitions return 409. Completing a corrective/emergency order restores its equipment and re-runs compliance.

**Violation** — `detected → assigned → in_progress → resolved → verified → closed` (or `dismissed`). Lanes mirror maintenance progress; a violation auto-closes when its underlying condition clears.

**Maintenance types** — `preventive`, `corrective`, `predictive`, `emergency`, `shutdown`, `inspection`, `calibration`.

**Equipment status** — `operational`, `degraded`, `offline`, `decommissioned`.

## Roles & permissions

Default roles seeded per org: **owner** (lead), **engineer**, plus **admin**/**viewer** templates. RBAC is DB-backed with 30+ granular permissions of the form `<resource>.<action>` — e.g. `maintenance.approve`, `documents.delete`, `compliance.manage`, `users.create`, `analytics.export`. Every API route re-checks server-side; the UI only hides what the user can't reach.

## The daily loop

An asset goes offline → compliance detects a violation → a work order is raised and assigned to the least-loaded engineer → on completion the asset is restored and the violation auto-closes → the graph, analytics, and dashboard all reflect it on next refresh. No manual reconciliation.

## Stack

Next.js 15 + TypeScript + Tailwind · FastAPI + SQLAlchemy (async) + Alembic (12 migrations) · PostgreSQL · Redis · Celery · Neo4j · Qdrant · MinIO · Docker Compose
