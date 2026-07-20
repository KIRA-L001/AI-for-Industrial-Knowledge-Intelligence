"""Chat / AI Copilot schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    agent: str | None = None  # force a specific agent; otherwise auto-routed
    history: list[ChatTurn] = []


class ChatCitation(BaseModel):
    index: int
    chunk_id: str
    document_id: str
    page_number: int | None
    text: str
    score: float


class ChatResponse(BaseModel):
    agent: str
    answer: str
    confidence: float
    confidence_label: str
    citations: list[ChatCitation]


class AgentInfo(BaseModel):
    key: str
    title: str


class AgenticMetrics(BaseModel):
    citation_count: int
    citation_accuracy: float
    context_relevance: float
    grounding: float
    tool_success_rate: float
    latency_ms: float


class AgenticResponse(BaseModel):
    """Explainable multi-agent response."""

    agent: str
    answer: str
    confidence: float
    confidence_label: str
    citations: list[ChatCitation]
    reasoning: list[str]
    tools_used: list[str]
    verified: bool
    metrics: AgenticMetrics | None = None


class KiraResponse(BaseModel):
    """Single-assistant KIRA response (no user-facing agent)."""

    answer: str
    intent: str
    confidence: float
    confidence_label: str
    citations: list[ChatCitation]
    resources: list[str] = []   # UI chips, e.g. ["Documents", "Web"]
    verified: bool = True


class KiraStep(BaseModel):
    """One progressive thinking step streamed before the answer (UI only)."""

    type: str = "step"
    step: str


class KiraAnswerChunk(BaseModel):
    """A streamed answer token."""

    type: str = "answer"
    token: str


class KiraMeta(BaseModel):
    """Final metadata emitted after the answer stream (resources, citations, confidence)."""

    type: str = "meta"
    intent: str
    confidence: float
    confidence_label: str
    resources: list[str] = []
    citations: list[ChatCitation] = []
