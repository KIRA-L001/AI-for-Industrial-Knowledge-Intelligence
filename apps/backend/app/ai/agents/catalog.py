"""Full specialized-agent catalog and the tools each agent may use.

Extends the original 6 agents (registry.py) to the 12 in the AI OS spec. Each
agent declares the tools it draws on; the Manager runs those tools (permission-
filtered) and fuses their output. Agents never call each other or other tools
directly — the Manager mediates everything.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.agents.registry import AGENTS as BASE_AGENTS
from app.ai.os.orchestrator import AgentSpec


@dataclass(frozen=True)
class AgentPlan:
    """An agent plus the ordered tools the Manager should run for it."""

    spec: AgentSpec
    tools: tuple[str, ...]


def _spec(key: str, title: str, prompt: str) -> AgentSpec:
    return AgentSpec(key=key, title=title, system_prompt=prompt)


# New agents beyond the original six (knowledge/document/maintenance/compliance/rca/lessons).
_EXTRA_SPECS = {
    "search": _spec(
        "search", "Search Agent",
        "You are the Search Agent. Perform hybrid retrieval and rank the most "
        "relevant passages for the user's question.",
    ),
    "graph": _spec(
        "graph", "Knowledge Graph Agent",
        "You are the Knowledge Graph Agent. Explain relationships, dependency "
        "chains, and multi-hop connections between equipment, failures, and SOPs.",
    ),
    "equipment": _spec(
        "equipment", "Equipment Agent",
        "You are the Equipment Agent. Report equipment metadata, specifications, "
        "current status, and maintenance schedules from the provided records.",
    ),
    "analytics": _spec(
        "analytics", "Analytics Agent",
        "You are the Analytics Agent. Compute KPIs, summarize trends, and surface "
        "performance insights from the provided metrics.",
    ),
    "recommendation": _spec(
        "recommendation", "Recommendation Agent",
        "You are the Recommendation Agent. Propose next-best maintenance actions, "
        "prioritize equipment by risk, and justify each recommendation.",
    ),
    "report": _spec(
        "report", "Report Generation Agent",
        "You are the Report Generation Agent. Produce a concise, well-structured "
        "summary suitable for an executive or maintenance report.",
    ),
}

# Merge base + extra into the full catalog.
ALL_SPECS: dict[str, AgentSpec] = {**BASE_AGENTS, **_EXTRA_SPECS}

# Which tools each agent draws on (the Manager runs them, permission-filtered).
_AGENT_TOOLS: dict[str, tuple[str, ...]] = {
    "knowledge": ("document_search", "graph_query"),
    "search": ("document_search",),
    "document": ("document_search",),
    "graph": ("graph_query", "document_search"),
    "equipment": ("equipment_lookup", "graph_query"),
    "maintenance": ("maintenance_lookup", "equipment_lookup", "document_search"),
    "compliance": ("compliance_status", "compliance_check", "document_search"),
    "analytics": ("analytics_query",),
    "recommendation": ("maintenance_lookup", "analytics_query", "equipment_lookup"),
    "rca": ("maintenance_lookup", "graph_query", "document_search"),
    "lessons": ("document_search", "maintenance_lookup"),
    "report": ("analytics_query", "document_search"),
}


def tools_for(agent_key: str) -> tuple[str, ...]:
    return _AGENT_TOOLS.get(agent_key, ("document_search",))


def plan_for(agent_key: str) -> AgentPlan:
    spec = ALL_SPECS.get(agent_key, ALL_SPECS["knowledge"])
    return AgentPlan(spec=spec, tools=tools_for(spec.key))
