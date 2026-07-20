# AI Agents

KIRA uses a single orchestrator (`KiraOrchestrator`) with a tool registry — not separate agent processes. The copilot streams progress steps, then the answer, then metadata (citations, confidence, resources used) over SSE.

## Tool registry

| Tool | What it answers |
|------|----------------|
| `document_search` | Citation-backed retrieval over uploaded document chunks (hybrid: vector + rerank) |
| `equipment_lookup` | Asset status, criticality, type queries |
| `graph_query` | Knowledge-graph traversal (what connects to what) |
| `analytics_query` | KPIs: MTTR, cost, availability, work-order counts |
| `compliance_check` | Violations by severity/standard, compliance score |
| `maintenance_lookup` | Work-order history and status |
| `web_search` | Optional live external lookup (DuckDuckGo, no key) |

## Flow

1. User message → orchestrator plans which tools to call (intent + keyword routing)
2. Tools run against org-scoped services — same repositories the REST API uses
3. Answer composed with inline citations `[n]`, confidence score, and resource chips

## Offline-first

Default build has no LLM key: extraction is heuristic (regex tags/standards), summaries deterministic, embeddings hash-based. Set `LLM_PROVIDER` + `LLM_API_KEY` in `.env` to upgrade answers without code changes.

## Copilot SSE contract

`POST /api/v1/chat/kira/stream` streams three event kinds in order:

1. `step` — planning/progress lines ("Searching documents…", "Querying graph…") for the thinking indicator
2. `answer` — answer tokens, streamed as they generate
3. `meta` — final payload: `citations[]`, `confidence`, `confidence_label`, `resources[]` (which tools/sources were used)

The frontend renders the answer as markdown + LaTeX and shows citations, a confidence pill, and resource chips.

## Providers

`LLM_PROVIDER` selects the backend: `none` (default, fully offline) or a hosted provider via `LLM_MODEL` + `LLM_API_KEY` (+ optional `LLM_BASE_URL` for self-hosted/compatible endpoints). Embeddings default to a 384-dim model; swap via `EMBEDDING_MODEL` + `EMBEDDING_DIM`. No code changes — restart the backend to pick up new env.

## Quality metrics

Every AI response records citation accuracy, grounding, context relevance, tool success, and latency into an in-memory ring buffer — surfaced in Analytics → AI tab. Resets on backend restart.
