"""AI evaluation metrics.

Cheap, deterministic, offline metrics computed per response so quality is
observable without a judge LLM. Stored via `record_metrics` for later analytics.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.services.retrieval import Citation

_WORD = re.compile(r"[a-z0-9]{3,}")


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


@dataclass
class ResponseMetrics:
    citation_count: int
    citation_accuracy: float   # fraction of [n] markers backed by a real citation
    context_relevance: float   # token overlap between answer and cited context
    grounding: float           # fraction of answer tokens present in the context
    tool_success_rate: float
    latency_ms: float

    def as_dict(self) -> dict:
        return asdict(self)


def citation_accuracy(answer: str, citations: list[Citation]) -> float:
    """Every [n] marker in the answer should map to a real citation index."""
    markers = {int(m) for m in re.findall(r"\[(\d+)\]", answer)}
    if not markers:
        return 1.0 if not citations else 0.0
    valid = {i for i in markers if 1 <= i <= len(citations)}
    return round(len(valid) / len(markers), 3)


def context_relevance(context: str, citations: list[Citation]) -> float:
    """How much of the cited passages' content the retrieved context reflects."""
    if not citations:
        return 0.0
    ctx = _tokens(context)
    if not ctx:
        return 0.0
    cited = _tokens(" ".join(c.text for c in citations))
    return round(len(ctx & cited) / max(len(cited), 1), 3)


def grounding(answer: str, context: str) -> float:
    """Fraction of answer content tokens found in the context (hallucination proxy)."""
    ans = _tokens(answer)
    if not ans:
        return 0.0
    ctx = _tokens(context)
    return round(len(ans & ctx) / len(ans), 3)


def evaluate(
    *, answer: str, context: str, citations: list[Citation],
    tool_success_rate: float, latency_ms: float,
) -> ResponseMetrics:
    return ResponseMetrics(
        citation_count=len(citations),
        citation_accuracy=citation_accuracy(answer, citations),
        context_relevance=context_relevance(context, citations),
        grounding=grounding(answer, context),
        tool_success_rate=round(tool_success_rate, 3),
        latency_ms=round(latency_ms, 1),
    )


# --- storage (process-local; swap for a metrics table) -----------------
_metrics_log: list[dict] = []


def record_metrics(agent: str, metrics: ResponseMetrics) -> None:
    # ponytail: in-memory ring buffer, capped. Persist to an `ai_metrics` table
    # when the analytics dashboard needs history across restarts.
    _metrics_log.append({"agent": agent, **metrics.as_dict()})
    if len(_metrics_log) > 1000:
        del _metrics_log[0]


def recent_metrics(limit: int = 50) -> list[dict]:
    return _metrics_log[-limit:]
