"""KIRA Copilot service — the single user-facing assistant.

Routes a question through the KIRA orchestrator (intent → plan → tools → answer).
The old multi-agent `ManagerAgent` and `Planner`-by-agent-keyword logic are
replaced: KIRA decides tools internally and never exposes agents to the user.

Backward-compatible `ask`/`stream` (single agent) paths are kept for the legacy
`/chat` and `/chat/stream` endpoints; the new `/chat/kira` endpoint is the
recommended entrypoint.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

from app.ai.llm.base import Message
from app.ai.os.manager import KiraAnswer, KiraOrchestrator, KiraStreamEvent
from app.ai.os.orchestrator import AgentAnswer, AgentSpec, AIOrchestrator


class CopilotService:
    """Public entrypoint for KIRA used by the chat API."""

    def __init__(
        self,
        orchestrator: AIOrchestrator,
        kira: KiraOrchestrator | None = None,
    ) -> None:
        self.orchestrator = orchestrator
        self.kira = kira

    # --- KIRA (recommended) ----------------------------------------------
    async def run_kira(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        permissions: frozenset[str],
        history: list[tuple[str, str]] | None = None,
    ) -> KiraAnswer:
        if self.kira is None:
            raise RuntimeError("KIRA orchestrator is not configured.")
        return await self.kira.run(
            organization_id, query, permissions=permissions, history=history,
        )

    async def stream_kira(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        permissions: frozenset[str],
        history: list[tuple[str, str]] | None = None,
    ) -> AsyncIterator[KiraStreamEvent]:
        if self.kira is None:
            raise RuntimeError("KIRA orchestrator is not configured.")
        async for ev in self.kira.stream(
            organization_id, query, permissions=permissions, history=history,
        ):
            yield ev

    # --- Legacy backward-compatible paths --------------------------------
    def _resolve(self, query: str, agent_key: str | None) -> AgentSpec:
        from app.ai.agents.registry import Planner, get_agent

        if agent_key:
            spec = get_agent(agent_key)
            if spec is not None:
                return spec
        return Planner().plan(query)

    async def ask(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        agent_key: str | None = None,
        history: list[tuple[str, str]] | None = None,
    ) -> AgentAnswer:
        spec = self._resolve(query, agent_key)
        msgs = [Message(role=r, content=c) for r, c in (history or [])]  # type: ignore[arg-type]
        return await self.orchestrator.run(organization_id, spec, query, history=msgs)

    async def stream(
        self,
        organization_id: uuid.UUID,
        query: str,
        *,
        agent_key: str | None = None,
        history: list[tuple[str, str]] | None = None,
    ) -> AsyncIterator[str]:
        spec = self._resolve(query, agent_key)
        msgs = [Message(role=r, content=c) for r, c in (history or [])]  # type: ignore[arg-type]
        async for token in self.orchestrator.stream(organization_id, spec, query, history=msgs):
            yield token

    @staticmethod
    def list_agents() -> list[dict[str, str]]:
        """Deprecated: agents are now internal tools. Returns an empty list so
        the UI can drop the selector without a breaking API contract change."""
        return []
