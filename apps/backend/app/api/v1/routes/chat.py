"""KIRA Copilot endpoints.

- GET  /agents          → now returns [] (agents are internal tools; kept for
                          backward compatibility so the UI can drop the selector).
- POST /chat           → legacy single-agent JSON answer (deprecated).
- POST /chat/agentic  → legacy multi-agent JSON answer (deprecated).
- POST /chat/stream    → legacy SSE token stream (deprecated).
- POST /chat/kira      → KIRA structured answer (recommended).
- POST /chat/kira/stream → KIRA progressive thinking + answer SSE stream.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, get_copilot_service, get_rbac_service
from app.schemas.chat import (
    AgenticMetrics,
    AgenticResponse,
    AgentInfo,
    ChatCitation,
    ChatRequest,
    ChatResponse,
    KiraAnswerChunk,
    KiraMeta,
    KiraResponse,
    KiraStep,
)
from app.services.copilot import CopilotService
from app.services.rbac import RbacService

router = APIRouter(tags=["chat"])

Copilot = Annotated[CopilotService, Depends(get_copilot_service)]
Rbac = Annotated[RbacService, Depends(get_rbac_service)]


def _citations(cites: list) -> list[ChatCitation]:
    return [
        ChatCitation(
            index=i + 1,
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            page_number=c.page_number,
            text=c.text,
            score=c.score,
        )
        for i, c in enumerate(cites)
    ]


@router.get("/agents", response_model=list[AgentInfo])
async def list_agents(_: CurrentUser, service: Copilot) -> list[AgentInfo]:
    # Agents are now internal tools — KIRA is the only user-facing assistant.
    return [AgentInfo(**a) for a in service.list_agents()]


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, user: CurrentUser, service: Copilot) -> ChatResponse:
    """(Deprecated) Legacy single-agent answer."""
    result = await service.ask(
        user.organization_id,
        payload.message,
        agent_key=payload.agent,
        history=[(t.role, t.content) for t in payload.history],
    )
    return ChatResponse(
        agent=result.agent,
        answer=result.answer,
        confidence=result.confidence,
        confidence_label=result.confidence_label,
        citations=_citations(result.citations),
    )


@router.post("/chat/agentic", response_model=AgenticResponse)
async def chat_agentic(
    payload: ChatRequest, user: CurrentUser, service: Copilot, rbac: Rbac
) -> AgenticResponse:
    """(Deprecated) Legacy multi-agent orchestration."""

    # Kept working via the legacy path is intentionally removed; route through
    # KIRA's structured answer to avoid dead code while preserving the contract.
    permissions = frozenset(await rbac.effective_permissions(user))
    kira = await service.run_kira(
        user.organization_id, payload.message, permissions=permissions,
        history=[(t.role, t.content) for t in payload.history],
    )
    return AgenticResponse(
        agent="kira",
        answer=kira.answer,
        confidence=kira.confidence,
        confidence_label=kira.confidence_label,
        citations=_citations(kira.citations),
        reasoning=[],
        tools_used=kira.tools_used,
        verified=kira.verified,
        metrics=None,
    )


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest, user: CurrentUser, service: Copilot
) -> StreamingResponse:
    """(Deprecated) Legacy SSE token stream."""

    async def event_source() -> AsyncIterator[str]:
        async for token in service.stream(
            user.organization_id,
            payload.message,
            agent_key=payload.agent,
            history=[(t.role, t.content) for t in payload.history],
        ):
            yield f"data: {token}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")


# --- KIRA (recommended) --------------------------------------------------
@router.post("/chat/kira", response_model=KiraResponse)
async def chat_kira(
    payload: ChatRequest, user: CurrentUser, service: Copilot, rbac: Rbac
) -> KiraResponse:
    """KIRA: a single conversational assistant that orchestrates internal tools."""
    permissions = frozenset(await rbac.effective_permissions(user))
    result = await service.run_kira(
        user.organization_id,
        payload.message,
        permissions=permissions,
        history=[(t.role, t.content) for t in payload.history],
    )
    return KiraResponse(
        answer=result.answer,
        intent=result.intent,
        confidence=result.confidence,
        confidence_label=result.confidence_label,
        citations=_citations(result.citations),
        resources=result.resources,
        verified=result.verified,
    )


@router.post("/chat/kira/stream")
async def chat_kira_stream(
    payload: ChatRequest, user: CurrentUser, service: Copilot, rbac: Rbac
) -> StreamingResponse:
    """KIRA streaming: progressive thinking steps, then the answer tokens.

    SSE format per event:
        data: {"type":"step","step":"Understood your request"}
        data: {"type":"answer","token":"KIRA"}
        data: {"type":"done"}
    """

    async def event_source() -> AsyncIterator[str]:
        permissions = frozenset(await rbac.effective_permissions(user))
        async for ev in service.stream_kira(
            user.organization_id,
            payload.message,
            permissions=permissions,
            history=[(t.role, t.content) for t in payload.history],
        ):
            if ev.type == "step":
                yield f"data: {KiraStep(step=ev.step).model_dump_json()}\n\n"
            elif ev.type == "answer":
                yield f"data: {KiraAnswerChunk(token=ev.answer or '').model_dump_json()}\n\n"
            elif ev.type == "meta":
                yield f"data: {KiraMeta(**(ev.meta or {})).model_dump_json()}\n\n"
            elif ev.type == "done":
                yield "data: [DONE]\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")
