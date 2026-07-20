"""KIRA orchestrator — one invisible assistant, intelligent tool orchestration.

KIRA never exposes agents to the user. The flow is:

    User → Intent understanding → Planning layer → Dynamic tool selection → Answer

The planner (`app.ai.planner`) classifies the query and selects internal tools.
Tools run (in parallel where possible, sequentially when a step depends on
earlier output), their results are fused, and the LLM composes a single natural
answer. A progressive "thinking" stream of friendly steps is emitted for the UI
while raw reasoning stays internal (logged, never shown to users).

Existing agents in `app.ai.agents` remain available as reusable backend specs
but are no longer user-facing — KIRA is the only assistant.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from app.ai.evaluators import ResponseMetrics, evaluate, record_metrics
from app.ai.llm.base import LLMProvider, Message
from app.ai.memory import WorkingMemory, to_history
from app.ai.planner import Planner, PlannerDecision, ToolStep
from app.ai.tools import AgentServices, ToolContext, ToolRegistry, ToolResult
from app.services.retrieval import Citation

logger = logging.getLogger("kira.orchestrator")


@dataclass
class KiraAnswer:
    """A single, conversational KIRA response (no user-facing agent labels)."""

    answer: str
    intent: str
    confidence: float
    confidence_label: str
    citations: list[Citation] = field(default_factory=list)
    resources: list[str] = field(default_factory=list)   # UI chips (documents, web, ...)
    tools_used: list[str] = field(default_factory=list)
    verified: bool = True
    metrics: ResponseMetrics | None = None


@dataclass
class KiraStreamEvent:
    """One event in the progressive thinking/answer stream sent to the UI."""

    type: str            # "step" | "answer" | "meta" | "done" | "error"
    step: str | None = None
    answer: str | None = None
    meta: dict | None = None


# Map internal tool names → friendly UI resource chips.
RESOURCE_LABELS: dict[str, str] = {
    "document_search": "Documents",
    "compliance_status": "Compliance",
    "compliance_check": "Compliance",
    "maintenance_lookup": "Maintenance",
    "equipment_lookup": "Equipment",
    "graph_query": "Knowledge Graph",
    "analytics_query": "Analytics",
    "web_search": "Web",
    "report_generate": "Reports",
}

RESOURCE_ICONS: dict[str, str] = {
    "document_search": "📄",
    "compliance_status": "🛡",
    "compliance_check": "🛡",
    "maintenance_lookup": "🔧",
    "equipment_lookup": "🛠",
    "graph_query": "🧠",
    "analytics_query": "📊",
    "web_search": "🌐",
    "report_generate": "📝",
}


def friendlier(label: str) -> str:
    return RESOURCE_ICONS.get(label, "•") + " " + RESOURCE_LABELS.get(label, label.title())


_SYSTEM_PROMPT = (
    "You are KIRA, an Industrial Intelligence Assistant. You help engineers, "
    "maintainers, and compliance officers with equipment, maintenance, compliance, "
    "engineering knowledge, internal documents, and live industry information.\n\n"
    "Answer naturally and conversationally, like a knowledgeable colleague. When "
    "you use provided context, cite supporting passages as [n]. If the context is "
    "insufficient, say so clearly and, when relevant, suggest what internal data "
    "or a web search could add. Always end with concrete, actionable next steps "
    "when the question implies a task.\n\n"
    "Do NOT mention 'agents', 'tools', 'planner', or internal system details."
)


class KiraOrchestrator:
    """The single assistant users interact with. Plans, orchestrates, answers."""

    def __init__(
        self,
        llm: LLMProvider,
        tools: ToolRegistry,
        services: AgentServices,
        planner: Planner | None = None,
    ) -> None:
        self.llm = llm
        self.tools = tools
        self.services = services
        self.planner = planner or Planner()

    # --- public: structured (non-streaming) ------------------------------
    async def run(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        permissions: frozenset[str],
        history: list[tuple[str, str]] | None = None,
        limit: int = 6,
    ) -> KiraAnswer:
        decision = self.planner.plan(query)
        results, resources, _steps = await self._execute(decision, organization_id, permissions, query)

        work = WorkingMemory(query=query)
        for r in results:
            work.record(r)
        citations = _dedupe(work.all_citations())[:limit]
        context = work.fused_context()

        # Greetings / pure chat → answer directly, no context, no citations.
        if decision.intent == "greeting" or not context:
            answer = await self._compose(query, "", to_history(history))
        else:
            answer = await self._compose(query, context, to_history(history))

        verified = _verify(answer, context, citations)
        confidence = compute_confidence(citations, decision.intent)
        confidence_lbl = confidence_label(confidence)

        tool_success = sum(1 for r in results if r.ok) / len(results) if results else 1.0
        latency_ms = 0.0  # non-streaming latency tracked by caller if needed
        metrics = evaluate(
            answer=answer, context=context, citations=citations,
            tool_success_rate=tool_success, latency_ms=latency_ms,
        )
        record_metrics(decision.intent, metrics)

        return KiraAnswer(
            answer=answer,
            intent=decision.intent,
            confidence=confidence,
            confidence_label=confidence_lbl,
            citations=citations,
            resources=sorted(set(resources)),
            tools_used=[r.tool for r in results if r.ok],
            verified=verified,
            metrics=metrics,
        )

    # --- public: progressive thinking + streaming answer -----------------
    async def stream(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        permissions: frozenset[str],
        history: list[tuple[str, str]] | None = None,
        limit: int = 6,
    ) -> AsyncIterator[KiraStreamEvent]:
        started = time.perf_counter()
        decision = self.planner.plan(query)

        # Friendly, progressive thinking steps (UI only — not raw reasoning).
        yield KiraStreamEvent(type="step", step="Understood your request")
        yield KiraStreamEvent(type="step", step="Planned how to help")

        results, resources, steps = await self._execute(
            decision, organization_id, permissions, query, emit_steps=True,
        )
        for s in steps:
            yield KiraStreamEvent(type="step", step=s)

        work = WorkingMemory(query=query)
        for r in results:
            work.record(r)
        citations = _dedupe(work.all_citations())[:limit]
        context = work.fused_context()

        system = _SYSTEM_PROMPT
        if context:
            system += f"\n\nRelevant context:\n{context}"

        # Stream the LLM answer token-by-token.
        collected: list[str] = []
        async for token in self.llm.stream(
            [Message(role="system", content=system), *to_history(history),
             Message(role="user", content=query)]
        ):
            collected.append(token)
            yield KiraStreamEvent(type="answer", answer=token)
        yield KiraStreamEvent(type="done")

        latency_ms = (time.perf_counter() - started) * 1000
        answer = "".join(collected)
        tool_success = sum(1 for r in results if r.ok) / len(results) if results else 1.0
        metrics = evaluate(
            answer=answer, context=context, citations=citations,
            tool_success_rate=tool_success, latency_ms=latency_ms,
        )
        record_metrics(decision.intent, metrics)

        confidence = compute_confidence(citations, decision.intent)
        yield KiraStreamEvent(type="meta", meta={
            "intent": decision.intent,
            "confidence": confidence,
            "confidence_label": confidence_label(confidence),
            "resources": sorted(set(resources)),
            "citations": [
                {
                    "index": i + 1,
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "page_number": c.page_number,
                    "text": c.text,
                    "score": c.score,
                }
                for i, c in enumerate(citations)
            ],
        })

    # --- internal: tool execution (parallel + sequential) ----------------
    async def _execute(
        self,
        decision: PlannerDecision,
        organization_id: uuid.UUID,
        permissions: frozenset[str],
        query: str,
        *,
        emit_steps: bool = False,
    ) -> tuple[list[ToolResult], list[str], list[str]]:
        """Run selected tools, respecting parallel/sequential ordering.

        Tools whose `run == "sequential"` run after all parallel ones (e.g. a
        report that should be built once context exists). Returns the list of
        results, the resource chips, and the friendly step labels.
        """
        ctx = ToolContext(
            organization_id=organization_id,
            permissions=permissions,
            services=self.services,
        )
        selected = [t for t in decision.tools if self.tools.allowed(t.tool, permissions)]
        if not selected:
            return [], [], []

        parallel = [t for t in selected if t.run == "parallel"]
        sequential = [t for t in selected if t.run == "sequential"]

        results: list[ToolResult] = []
        steps: list[str] = []
        resources: list[str] = []

        async def _call(step: ToolStep) -> ToolResult:
            if step.requires_query:
                return await self.tools.run(step.tool, ctx, query=query)
            return await self.tools.run(step.tool, ctx)

        if parallel:
            batch = await asyncio.gather(*(_call(t) for t in parallel))
            for step, res in zip(parallel, batch):
                results.append(res)
                if res.ok:
                    resources.append(step.tool)
                    steps.append(step.label or friendlier(step.tool))

        if sequential:
            for step in sequential:
                res = await _call(step)
                results.append(res)
                if res.ok:
                    resources.append(step.tool)
                    steps.append(step.label or friendlier(step.tool))

        return results, resources, steps

    async def _compose(
        self, query: str, context: str, history: list[Message]
    ) -> str:
        system = _SYSTEM_PROMPT
        if context:
            system += f"\n\nRelevant context:\n{context}"
        messages = [Message(role="system", content=system), *history,
                    Message(role="user", content=query)]
        return await self.llm.complete(messages)


def _dedupe(citations: list[Citation]) -> list[Citation]:
    seen: set[str] = set()
    out: list[Citation] = []
    for c in citations:
        if c.chunk_id not in seen:
            seen.add(c.chunk_id)
            out.append(c)
    return out


def compute_confidence(citations: list[Citation], intent: str | None = None) -> float:
    """Confidence from evidence. Greetings/general chat with no citations still
    read as confident (we have everything we need to answer)."""
    from app.ai.os.confidence import compute_confidence as _cc

    if not citations and intent in (None, "greeting", "general_knowledge", "web_research"):
        return 0.9 if intent == "greeting" else 0.7
    return _cc(citations)


def confidence_label(score: float) -> str:
    from app.ai.os.confidence import confidence_label as _cl

    return _cl(score)


def _verify(answer: str, context: str, citations: list[Citation]) -> bool:
    """Lightweight anti-hallucination check (only when context exists)."""
    if not context:
        return True
    if not citations:
        return False
    from app.ai.evaluators import grounding

    return grounding(answer, context) >= 0.15
