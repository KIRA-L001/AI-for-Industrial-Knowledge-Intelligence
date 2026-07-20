"""Built-in tools wired to the existing services/repositories.

Each tool is thin: it calls a service, formats a text block for the LLM, and
carries provenance (citations) + structured data. Register new tools here (or
from a plugin) — agents never change.
"""

from __future__ import annotations

from app.ai.tools import Tool, ToolContext, ToolRegistry, ToolResult


# --- retrieval-backed tools -------------------------------------------
async def _document_search(ctx: ToolContext, *, query: str, limit: int = 6) -> ToolResult:
    result = await ctx.services.retrieval.retrieve(ctx.organization_id, query, limit=limit)
    return ToolResult(
        tool="document_search",
        text=result.context or "(no relevant documents found)",
        citations=result.citations,
        data={"count": len(result.citations)},
    )


async def _compliance_check(ctx: ToolContext, *, query: str) -> ToolResult:
    """Find governing regulation/standard text in indexed documents."""
    q = f"regulation standard compliance requirement {query}"
    result = await ctx.services.retrieval.retrieve(ctx.organization_id, q, limit=5)
    return ToolResult(
        tool="compliance_check",
        text=result.context or "(no governing standards found in indexed documents)",
        citations=result.citations,
    )


async def _compliance_status(ctx: ToolContext, **_: object) -> ToolResult:
    """Live compliance posture from the rules engine: score, open violations, risks."""
    svc = ctx.services.compliance
    if svc is None:
        return ToolResult(tool="compliance_status", text="(compliance engine unavailable)", ok=False)
    a = await svc.analytics(ctx.organization_id)
    lines = [f"Compliance score: {a['score']}/100 ({a['open_count']} open violations)."]
    if a["by_severity"]:
        lines.append("Open by severity: " + ", ".join(f"{k}={v}" for k, v in a["by_severity"].items()))
    if a["by_standard"]:
        lines.append("Open by standard: " + ", ".join(f"{k}={v}" for k, v in a["by_standard"].items()))
    open_v, _total = await svc.list_violations(ctx.organization_id, limit=10, offset=0)
    active = [v for v in open_v if v.status not in ("closed", "dismissed")]
    if active:
        lines.append("Recent violations:")
        lines += [
            f"- {v.code} [{v.severity}/{v.status}] {v.title} ({v.standard})" for v in active[:8]
        ]
    return ToolResult(tool="compliance_status", text="\n".join(lines), data=a)


async def _maintenance_lookup(ctx: ToolContext, *, query: str) -> ToolResult:
    # ponytail: no maintenance-history table yet — retrieve from indexed
    # maintenance reports/work orders. Point at the table when it exists.
    q = f"maintenance repair work order history {query}"
    result = await ctx.services.retrieval.retrieve(ctx.organization_id, q, limit=5)
    return ToolResult(
        tool="maintenance_lookup",
        text=result.context or "(no maintenance records found in indexed documents)",
        citations=result.citations,
    )


# --- structured-data tools --------------------------------------------
async def _equipment_lookup(ctx: ToolContext, *, query: str, limit: int = 5) -> ToolResult:
    rows = await ctx.services.equipment.list_for_org(ctx.organization_id, limit=200, offset=0)
    q = query.lower()
    matches = [
        e for e in rows
        if q in e.name.lower() or q in e.tag.lower() or (e.equipment_type or "").lower() in q
    ] or list(rows)[:limit]
    matches = matches[:limit]
    if not matches:
        return ToolResult(tool="equipment_lookup", text="(no equipment found)", ok=True)
    lines = [
        f"- {e.tag} — {e.name} ({e.equipment_type or 'n/a'}); status={e.status}, "
        f"criticality={e.criticality}"
        for e in matches
    ]
    return ToolResult(
        tool="equipment_lookup",
        text="Equipment records:\n" + "\n".join(lines),
        data={"ids": [str(e.id) for e in matches]},
    )


async def _graph_query(ctx: ToolContext, *, entity_id: str | None = None) -> ToolResult:
    svc = ctx.services.graph
    view = (
        await svc.neighbors(ctx.organization_id, __import__("uuid").UUID(entity_id), depth=2)
        if entity_id
        else await svc.overview(ctx.organization_id, limit=40)
    )
    if not view.nodes:
        return ToolResult(tool="graph_query", text="(knowledge graph is empty)")
    names = {n.id: n.name for n in view.nodes}
    rels = [
        f"- {names.get(e.source, e.source)} —[{e.rel_type}]→ {names.get(e.target, e.target)}"
        for e in view.edges[:20]
    ]
    header = f"{len(view.nodes)} related entities, {len(view.edges)} relationships.\n"
    body = header + "\n".join(rels)
    return ToolResult(
        tool="graph_query",
        text=body,
        data={"nodes": len(view.nodes), "edges": len(view.edges)},
    )


async def _analytics_query(ctx: ToolContext) -> ToolResult:
    overview = await ctx.services.analytics.overview(ctx.organization_id)
    kpis: dict = overview.get("kpis", {})  # type: ignore[assignment]
    crit: dict = overview.get("equipment_criticality", {})  # type: ignore[assignment]
    text = "Plant KPIs: " + ", ".join(f"{k}={v}" for k, v in kpis.items())
    if crit:
        text += "\nEquipment by criticality: " + ", ".join(f"{k}={v}" for k, v in crit.items())
    return ToolResult(tool="analytics_query", text=text, data=dict(overview))


# --- live web search ----------------------------------------------------
async def _web_search(ctx: ToolContext, *, query: str, limit: int = 5) -> ToolResult:
    """Live web lookup for latest/standards/news/external references only."""
    from app.ai.tools.web_search import search_web

    results = await search_web(query, limit=limit)
    if not results:
        return ToolResult(
            tool="web_search",
            text="(no live web results — possibly offline)",
            ok=False,
        )
    lines = [f"{i+1}. {r.title} — {r.url}" for i, r in enumerate(results)]
    lines += ["", "Snippets:"]
    lines += [f"[{i+1}] {r.snippet}" for i, r in enumerate(results) if r.snippet]
    return ToolResult(
        tool="web_search",
        text="Live web findings:\n" + "\n".join(lines),
        citations=[],
        data={"urls": [r.url for r in results], "titles": [r.title for r in results]},
    )


async def _report_generate(ctx: ToolContext, *, query: str) -> ToolResult:
    """Assemble a structured report outline from internal data + the query."""
    svc = ctx.services.reports
    if svc is None:
        return ToolResult(tool="report_generate", text="(report service unavailable)", ok=False)
    q = query.lower()
    rtype = "executive"
    if "incident" in q or "rca" in q or "root cause" in q:
        rtype = "rca"
    elif "maintenance" in q or "work order" in q:
        rtype = "maintenance"
    elif "compliance" in q or "audit" in q:
        rtype = "compliance"
    elif "knowledge" in q:
        rtype = "knowledge"
    overview = await svc.build_sections(ctx.organization_id, rtype)
    text = f"Report outline ({rtype}):\n" + "\n".join(
        f"- {s['heading']}: {s['body']}" for s in overview
    )
    return ToolResult(tool="report_generate", text=text, data={"type": rtype})


# --- registry builder --------------------------------------------------
_BUILTIN = [
    Tool("document_search", "Semantic + keyword search over indexed documents/SOPs/manuals.",
         "documents.view", _document_search),
    Tool("compliance_check", "Find governing regulations/standards for an operation.",
         "compliance.view", _compliance_check),
    Tool("compliance_status", "Live compliance score, open violations, and risk posture.",
         "compliance.view", _compliance_status),
    Tool("maintenance_lookup", "Retrieve maintenance history, repairs, and work orders.",
         "maintenance.view", _maintenance_lookup),
    Tool("equipment_lookup", "Look up equipment metadata, status, and criticality.",
         "equipment.view", _equipment_lookup),
    Tool("graph_query", "Traverse the Neo4j knowledge graph for relationships/dependencies.",
         "graph.view", _graph_query),
    Tool("analytics_query", "Compute plant KPIs and distributions.",
         "analytics.view", _analytics_query),
    Tool("web_search", "Live web search for latest news, standards, and external references.",
         "ai.use", _web_search),
    Tool("report_generate", "Assemble a structured report from internal data.",
         "reports.view", _report_generate),
]


def build_default_registry() -> ToolRegistry:
    """A registry with all built-in tools registered."""
    registry = ToolRegistry()
    for tool in _BUILTIN:
        registry.register(tool)
    return registry
