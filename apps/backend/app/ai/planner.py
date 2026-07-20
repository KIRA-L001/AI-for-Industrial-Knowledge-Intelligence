"""KIRA intent planner — the brain that decides which internal tools to use.

Replaces the old agent-keyword router. KIRA exposes ONE assistant; the user
never picks an agent. Instead the planner classifies the user's intent and
selects a permission-filtered set of internal *tools* (not user-facing agents).

The planner is intentionally rule-based and explainable (so we can log exactly
why each tool was chosen). It never exposes raw reasoning to the user — that is
the orchestrator's job to keep hidden while surfacing only friendly "thinking"
steps.

Tools are the single extension point: register a new tool in
`app.ai.tools.builtin` and add its selection rules here. No UI changes needed.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger("kira.planner")

# --- intent taxonomy ------------------------------------------------------
GREETING = "greeting"
GENERAL_KNOWLEDGE = "general_knowledge"
COMPANY_KNOWLEDGE = "company_knowledge"
EQUIPMENT = "equipment"
MAINTENANCE = "maintenance"
COMPLIANCE = "compliance"
ANALYTICS = "analytics"
REPORT = "report"
WEB_RESEARCH = "web_research"
MIXED = "mixed"

ALL_INTENTS = {
    GREETING, GENERAL_KNOWLEDGE, COMPANY_KNOWLEDGE, EQUIPMENT, MAINTENANCE,
    COMPLIANCE, ANALYTICS, REPORT, WEB_RESEARCH, MIXED,
}


@dataclass(frozen=True)
class ToolStep:
    """One tool the planner decided to call, and how it should run."""

    tool: str
    run: str = "parallel"  # "parallel" | "sequential"
    label: str = ""        # friendly thinking-step text (UI only)
    requires_query: bool = True


@dataclass
class PlannerDecision:
    """A fully-explained planner decision (internal; never sent raw to UI)."""

    intent: str
    tools: list[ToolStep] = field(default_factory=list)
    requires_web: bool = False
    reasoning: list[str] = field(default_factory=list)

    def tool_names(self) -> list[str]:
        return [t.tool for t in self.tools]

    def log(self) -> None:
        logger.info(
            "PLANNER intent=%s web=%s tools=%s",
            self.intent, self.requires_web, self.tool_names(),
        )
        for line in self.reasoning:
            logger.debug("PLANNER · %s", line)


# Casual, conversational cues — no tools at all.
_GREETING = (
    r"\b(hi|hey|hello|yo|sup|good morning|good afternoon|good evening|"
    r"thanks|thank you|thx|cheers|who are you|what are you|your name|"
    r"howdy|hiya|greetings|appreciate it|nice)\b"
)

# Explicit, unambiguous triggers for a live web lookup.
_WEB_TRIGGERS = (
    r"\b(latest|newest|recent|today|current|now|this year|this week|"
    r"news|new regulation|new standard|recent update|vendor (doc|documentation|site|website)|"
    r"industry update|industry news|external reference|external source|"
    r"osha update|api update|recent (change|revision)|just released|"
    r"what's new|whats new|trending|announcement)\b"
)

# Definitional / explanatory phrasing → general engineering knowledge by default
# (optionally augmented with documents, never forced). This must be checked
# BEFORE the bare equipment-type noun match so "what is pump cavitation?" is
# treated as general knowledge, not an equipment lookup.
_DEFINITIONAL = (
    r"\b(what is|what are|what's|whats|explain|define|definition of|"
    r"how does|how do|describe|tell me about the concept of|meaning of)\b"
)

# Company-context cues: when present alongside an equipment noun, the question is
# about OUR asset (history/status/specs), not a generic definition.
_COMPANY_CTX = (
    r"\b(our|history|status|maintenance|repair|overhaul|work order|"
    r"inspection|last|previous|spec|tag|criticality|running|failed|"
    r"breakdown|spare|downtime|shutdown|show|list|find|for p-|for c-|for m-)\b"
)

# Domain cues that map to specific internal tools when used with company context.
_EQUIPMENT_KW = (
    r"\b(equipment|asset|pump|motor|valve|compressor|turbine|tag|p-\d+|c-\d+|"
    r"m-\d+|machine|spec|specification|status of|running|running status|"
    r"criticality|tag number)\b"
)
_MAINTENANCE_KW = (
    r"\b(maintenance|repair|overhaul|work order|wo|breakdown|failure|fault|"
    r"spare|spares|downtime|shutdown|predict|inspection history|"
    r"service record|corrective|preventive|pm|cm)\b"
)
_COMPLIANCE_KW = (
    r"\b(compliance|compliant|oisd|peso|factory act|osha|api \d+|"
    r"regulation|regulatory|standard|audit|violation|gap|non-conform|"
    r"statute|code requirement)\b"
)
_ANALYTICS_KW = (
    r"\b(kpi|trend|trends|statistics|metric|metrics|how many|average|"
    r"distribution|dashboard|uptime|availability|mtbf|mttr|reliability|"
    r"oee|performance|chart|graph of)\b"
)
_REPORT_KW = (
    r"\b(report|executive summary|summary|incident report|inspection report|"
    r"write a|generate a|create a|produce a|export|memo|briefing)\b"
)
_GRAPH_KW = (
    r"\b(relationship|related to|connected|depends on|dependency|impact of|"
    r"link|links|association|correlation|cause|root cause|causal)\b"
)
_DOC_KW = (
    r"\b(sop|procedure|manual|document|documents|drawing|datasheet|"
    r"spec sheet|p&id|pid|msds|o&m|operation manual|record|records|"
    r"history|find|show me|list|what do we have|our)\b"
)


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


class Planner:
    """Classifies intent from the query text and selects internal tools.

    The planner is deterministic and fully logged (for debugging) but its raw
    reasoning is never surfaced to users — only friendly thinking steps derived
    from the chosen `ToolStep.label`s.
    """

    def plan(self, query: str) -> PlannerDecision:
        q = f" {query.lower().strip()} "

        # 1) Greetings / pure chit-chat → General LLM only, no tools.
        if _is_greeting(q):
            d = PlannerDecision(intent=GREETING, tools=[], reasoning=[
                "Detected casual conversation; using General LLM only.",
                "No document retrieval, no RAG, no web.",
            ])
            d.log()
            return d

        # 2) Decide whether live web is required.
        requires_web = _has(_WEB_TRIGGERS, q)
        web_step = ToolStep(
            tool="web_search", run="parallel", label="Browsed the web for latest info",
            requires_query=True,
        ) if requires_web else None

        intent = GENERAL_KNOWLEDGE
        tools: list[ToolStep] = []
        reasoning: list[str] = []

        equipment = _has(_EQUIPMENT_KW, q)
        maintenance = _has(_MAINTENANCE_KW, q)
        compliance = _has(_COMPLIANCE_KW, q)
        analytics = _has(_ANALYTICS_KW, q)
        report = _has(_REPORT_KW, q)
        graph = _has(_GRAPH_KW, q)
        doc = _has(_DOC_KW, q)

        # 3) Build an explicit, intent-driven tool plan.
        if compliance:
            intent = COMPLIANCE
            reasoning.append("Compliance intent: company docs + compliance db + (web if external).")
            tools += [
                ToolStep("document_search", "parallel", "Searched company knowledge", True),
                ToolStep("compliance_status", "parallel", "Checked compliance posture", False),
            ]
            if report:
                tools.append(ToolStep("report_generate", "sequential", "Generated comparison report", True))
        elif analytics:
            intent = ANALYTICS
            reasoning.append("Analytics intent: analytics engine + equipment/maintenance data.")
            tools += [
                ToolStep("analytics_query", "parallel", "Ran analytics engine", False),
                ToolStep("equipment_lookup", "parallel", "Queried equipment database", True),
                ToolStep("maintenance_lookup", "parallel", "Checked maintenance history", True),
            ]
        elif report:
            intent = REPORT
            reasoning.append("Report intent: report generator + documents/maintenance/equipment.")
            tools += [
                ToolStep("report_generate", "sequential", "Generated report", True),
                ToolStep("document_search", "parallel", "Searched company knowledge", True),
                ToolStep("maintenance_lookup", "parallel", "Checked maintenance history", True),
                ToolStep("equipment_lookup", "parallel", "Queried equipment database", True),
            ]
        elif maintenance:
            intent = MAINTENANCE
            reasoning.append("Maintenance intent: maintenance db + equipment + docs + graph.")
            tools += [
                ToolStep("maintenance_lookup", "parallel", "Checked maintenance history", True),
                ToolStep("equipment_lookup", "parallel", "Queried equipment database", True),
                ToolStep("document_search", "parallel", "Searched company knowledge", True),
            ]
            if graph:
                tools.append(ToolStep("graph_query", "parallel", "Explored knowledge graph", False))
        elif equipment:
            # A bare equipment noun in a definitional question is general
            # knowledge (e.g. "what is pump cavitation?"), not a lookup of OUR
            # asset. Only treat it as an equipment lookup when there is company
            # context (history/status/our/tag) or a specific tag like P-101.
            if _has(_DEFINITIONAL, q) and not _has(_COMPANY_CTX, q) and "tag" not in q:
                intent = GENERAL_KNOWLEDGE
                reasoning.append(
                    "Definitional equipment question; answering from general knowledge "
                    "(optionally augmented with documents if relevant)."
                )
                if _has(_DOC_KW, q):
                    tools.append(ToolStep("document_search", "parallel", "Searched company knowledge", True))
            else:
                intent = EQUIPMENT
                reasoning.append("Equipment intent: equipment db + docs + graph.")
                tools += [
                    ToolStep("equipment_lookup", "parallel", "Queried equipment database", True),
                    ToolStep("document_search", "parallel", "Searched company knowledge", True),
                ]
                if graph:
                    tools.append(ToolStep("graph_query", "parallel", "Explored knowledge graph", False))
        elif graph:
            intent = COMPANY_KNOWLEDGE
            reasoning.append("Relationship intent: knowledge graph + documents.")
            tools += [
                ToolStep("graph_query", "parallel", "Explored knowledge graph", False),
                ToolStep("document_search", "parallel", "Searched company knowledge", True),
            ]
        elif doc:
            intent = COMPANY_KNOWLEDGE
            reasoning.append("Company-knowledge intent: document search + (graph if relationships).")
            tools.append(ToolStep("document_search", "parallel", "Searched company knowledge", True))
            if graph:
                tools.append(ToolStep("graph_query", "parallel", "Explored knowledge graph", False))
        else:
            # General engineering knowledge (e.g. "what is pump cavitation?").
            intent = GENERAL_KNOWLEDGE
            reasoning.append("General engineering knowledge; LLM only by default.")

        # 4) Web research either overrides to WEB_RESEARCH or augments an intent.
        if requires_web:
            if intent == GENERAL_KNOWLEDGE:
                intent = WEB_RESEARCH
                reasoning.append("Web intent: live web search + LLM (optional company docs).")
                tools.append(ToolStep("document_search", "parallel",
                                      "Checked company knowledge", True))
            else:
                reasoning.append("Augmenting intent with live web search.")
            # keep web_search first so its results are available to later steps
            tools = ([web_step] if web_step else []) + tools
        elif web_step:
            tools = [web_step] + tools

        # 5) If nothing was selected, fall back to a light document search only
        #    when the query looks like it wants internal info; otherwise pure LLM.
        if not tools and intent == GENERAL_KNOWLEDGE:
            reasoning.append("No internal tool needed; answering from general knowledge.")

        decision = PlannerDecision(
            intent=intent, tools=tools, requires_web=requires_web, reasoning=reasoning,
        )
        decision.log()
        return decision


def _is_greeting(q: str) -> bool:
    # Pure greeting only when the whole message is short and conversational.
    stripped = q.strip()
    if len(stripped) > 40:
        return False
    return bool(re.fullmatch(_GREETING, stripped)) or _has(_GREETING, q)
