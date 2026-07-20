"""Multi-level memory for the AI OS.

- Short-term  : the current conversation (chat history), passed per request.
- Working     : per-task scratchpad (retrieved docs, tool outputs, reasoning).
- Long-term   : user preferences, frequent equipment, saved interactions.

`LongTermMemory` is a Protocol so the backing store is replaceable. The default
`InMemoryLongTermMemory` matches the codebase's InMemory* pattern (vector store,
graph) — swap for a Postgres/Redis-backed impl without touching callers.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.ai.llm.base import Message
from app.ai.tools import ToolResult


@dataclass
class WorkingMemory:
    """Scratchpad for a single query's execution. Modular and disposable."""

    query: str
    subtasks: list[str] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    reasoning: list[str] = field(default_factory=list)

    def record(self, result: ToolResult) -> None:
        self.tool_results.append(result)

    def note(self, line: str) -> None:
        self.reasoning.append(line)

    def fused_context(self) -> str:
        """Merge every tool's text into one citation-ordered context block."""
        blocks = [r.text for r in self.tool_results if r.ok and r.text]
        return "\n\n".join(blocks)

    def all_citations(self) -> list:
        cites: list = []
        for r in self.tool_results:
            cites.extend(r.citations)
        return cites


def to_history(turns: list[tuple[str, str]] | None) -> list[Message]:
    """Short-term memory: normalize (role, content) pairs into LLM messages."""
    return [Message(role=r, content=c) for r, c in (turns or [])]  # type: ignore[arg-type]


class LongTermMemory(Protocol):
    """Replaceable long-term store keyed by user."""

    async def get_preferences(self, user_id: uuid.UUID) -> dict[str, Any]: ...
    async def set_preference(self, user_id: uuid.UUID, key: str, value: Any) -> None: ...
    async def record_interaction(self, user_id: uuid.UUID, *, query: str, agent: str) -> None: ...
    async def frequent_equipment(self, user_id: uuid.UUID, top: int = 5) -> list[str]: ...


class InMemoryLongTermMemory:
    """Process-local long-term memory. Default impl for dev/tests.

    ponytail: per-process dict, lost on restart — fine for a single worker. Back
    it with Postgres (a `user_memory` table) when durability/multi-worker matters.
    """

    def __init__(self) -> None:
        self._prefs: dict[uuid.UUID, dict[str, Any]] = {}
        self._equipment: dict[uuid.UUID, Counter[str]] = {}
        self._interactions: dict[uuid.UUID, list[dict[str, str]]] = {}

    async def get_preferences(self, user_id: uuid.UUID) -> dict[str, Any]:
        return dict(self._prefs.get(user_id, {}))

    async def set_preference(self, user_id: uuid.UUID, key: str, value: Any) -> None:
        self._prefs.setdefault(user_id, {})[key] = value

    async def record_interaction(self, user_id: uuid.UUID, *, query: str, agent: str) -> None:
        self._interactions.setdefault(user_id, []).append({"query": query, "agent": agent})
        counter = self._equipment.setdefault(user_id, Counter())
        for token in query.split():
            # Cheap equipment-tag heuristic: TOKENS like P-101, M-45, C-203.
            if "-" in token and any(ch.isdigit() for ch in token):
                counter[token.strip(".,?").upper()] += 1

    async def frequent_equipment(self, user_id: uuid.UUID, top: int = 5) -> list[str]:
        counter = self._equipment.get(user_id)
        return [tag for tag, _ in counter.most_common(top)] if counter else []


_default_ltm: InMemoryLongTermMemory | None = None


def get_long_term_memory() -> LongTermMemory:
    """Singleton long-term memory (process-local default)."""
    global _default_ltm
    if _default_ltm is None:
        _default_ltm = InMemoryLongTermMemory()
    return _default_ltm
