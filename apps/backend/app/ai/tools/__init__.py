"""Tool-calling framework.

A `Tool` is a named, permission-guarded async capability (equipment lookup,
graph query, ...). Agents reference tools by name only, so new tools register
here without touching any agent — the single extension point the AI OS needs.

Permission-aware by construction: `ToolRegistry.run` denies a tool whose
`required_permission` is absent from the caller's permission set, so the AI can
never surface data the authenticated user is not authorized to see.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.services.retrieval import Citation

if TYPE_CHECKING:
    from app.repositories.catalog import EquipmentRepository
    from app.services.analytics import AnalyticsService
    from app.services.compliance import ComplianceService
    from app.services.graph import GraphService
    from app.services.reports import ReportService
    from app.services.retrieval import RetrievalService


@dataclass
class AgentServices:
    """Data-access handles the built-in tools draw on (injected once per request)."""

    retrieval: RetrievalService
    equipment: EquipmentRepository
    graph: GraphService
    analytics: AnalyticsService
    compliance: ComplianceService | None = None
    reports: ReportService | None = None


@dataclass
class ToolContext:
    """Per-request execution context passed to every tool call."""

    organization_id: uuid.UUID
    permissions: frozenset[str]
    services: AgentServices


@dataclass
class ToolResult:
    """A tool's output: human/LLM-readable text plus optional provenance + data."""

    tool: str
    text: str
    citations: list[Citation] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    ok: bool = True


ToolFn = Callable[..., Awaitable[ToolResult]]


@dataclass
class Tool:
    """A registered capability. `required_permission` gates access."""

    name: str
    description: str
    required_permission: str
    fn: ToolFn


class ToolRegistry:
    """Holds tools and runs them with permission enforcement."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def allowed(self, name: str, permissions: frozenset[str]) -> bool:
        tool = self._tools.get(name)
        return tool is not None and tool.required_permission in permissions

    async def run(self, name: str, ctx: ToolContext, /, **params: Any) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(tool=name, text=f"Unknown tool '{name}'.", ok=False)
        if tool.required_permission not in ctx.permissions:
            # Permission-aware retrieval: deny without leaking whether data exists.
            return ToolResult(
                tool=name,
                text=f"Access to '{name}' denied (missing '{tool.required_permission}').",
                ok=False,
            )
        return await tool.fn(ctx, **params)
