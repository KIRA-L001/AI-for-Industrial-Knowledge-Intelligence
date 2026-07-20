"""Maintenance service: work-order lifecycle, approvals, and analytics.

Owns the work-order state machine (single source of truth: WORK_ORDER_TRANSITIONS),
records an append-only event history, and — on completion — writes an AI summary
and a knowledge-graph link event so every maintenance activity stays connected to
equipment, engineers, and the graph.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ConflictError, NotFoundError
from app.models.enums import WorkOrderStatus, can_transition
from app.models.maintenance import WorkOrder, WorkOrderEvent
from app.repositories.catalog import WorkOrderRepository

# A summarizer turns a completed work order into a short human summary. Default is
# deterministic/offline; inject the AI manager's summarizer to make it intelligent.
Summarizer = Callable[[WorkOrder], str]

_OPEN_STATES = {
    WorkOrderStatus.DRAFT, WorkOrderStatus.PENDING_APPROVAL, WorkOrderStatus.APPROVED,
    WorkOrderStatus.ASSIGNED, WorkOrderStatus.SCHEDULED, WorkOrderStatus.IN_PROGRESS,
    WorkOrderStatus.WAITING_PARTS, WorkOrderStatus.WAITING_APPROVAL,
}
_DONE_STATES = {WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED}


def _default_summary(wo: WorkOrder) -> str:
    dur = f"{wo.actual_minutes} min" if wo.actual_minutes else "unrecorded duration"
    cost = f"${wo.final_cost}" if wo.final_cost is not None else "no recorded cost"
    return (
        f"{wo.maintenance_type.replace('_', ' ').title()} work order '{wo.title}' "
        f"completed in {dur} at {cost}."
    )


class MaintenanceService:
    """Work-order use cases with a validated lifecycle + KG/AI hooks."""

    def __init__(self, repo: WorkOrderRepository, summarizer: Summarizer | None = None) -> None:
        self.repo = repo
        self.summarize = summarizer or _default_summary

    def _now(self) -> datetime:
        return datetime.now(UTC)

    def _event(
        self, wo: WorkOrder, *, kind: str, actor_id: uuid.UUID | None,
        from_status: str | None = None, to_status: str | None = None, note: str | None = None,
    ) -> None:
        wo.events.append(
            WorkOrderEvent(
                kind=kind, from_status=from_status, to_status=to_status,
                note=note, actor_id=actor_id, created_at=self._now(),
            )
        )

    async def create(
        self, organization_id: uuid.UUID, data: dict[str, Any], *, actor_id: uuid.UUID
    ) -> WorkOrder:
        seq = await self.repo.next_sequence(organization_id)
        wo = WorkOrder(organization_id=organization_id, code=f"WO-{seq:04d}", **data)
        wo = await self.repo.add(wo)
        self._event(wo, kind="created", actor_id=actor_id, to_status=wo.status)
        return await self.repo.add(wo)

    async def get(self, organization_id: uuid.UUID, wo_id: uuid.UUID) -> WorkOrder:
        wo = await self.repo.get_for_org(wo_id, organization_id)
        if wo is None:
            raise NotFoundError("Work order not found.")
        return wo

    async def list(
        self, organization_id: uuid.UUID, *, limit: int, offset: int,
        filters: dict[str, Any] | None = None,
    ) -> tuple[list[WorkOrder], int]:
        items = await self.repo.list_for_org(
            organization_id, limit=limit, offset=offset, filters=filters
        )
        total = await self.repo.count_for_org(organization_id, filters=filters)
        return list(items), total

    async def update(
        self, organization_id: uuid.UUID, wo_id: uuid.UUID, data: dict[str, Any]
    ) -> WorkOrder:
        wo = await self.get(organization_id, wo_id)
        for key, value in data.items():
            setattr(wo, key, value)
        return await self.repo.add(wo)

    async def assign(
        self, organization_id: uuid.UUID, wo_id: uuid.UUID, *,
        assigned_to: uuid.UUID, actor_id: uuid.UUID, note: str | None = None,
    ) -> WorkOrder:
        wo = await self.get(organization_id, wo_id)
        wo.assigned_to = assigned_to
        # Approved → Assigned convenience.
        if wo.status == WorkOrderStatus.APPROVED:
            wo.status = WorkOrderStatus.ASSIGNED
        self._event(
            wo, kind="assignment", actor_id=actor_id,
            note=note or f"Assigned to {assigned_to}",
        )
        return await self.repo.add(wo)

    async def transition(
        self, organization_id: uuid.UUID, wo_id: uuid.UUID, *,
        to_status: str, actor_id: uuid.UUID, note: str | None = None,
        actual_minutes: int | None = None, final_cost: float | None = None,
    ) -> WorkOrder:
        wo = await self.get(organization_id, wo_id)
        if wo.status == to_status:
            return wo
        if not can_transition(wo.status, to_status):
            raise ConflictError(f"Cannot move work order from '{wo.status}' to '{to_status}'.")

        from_status = wo.status
        wo.status = to_status
        if actual_minutes is not None:
            wo.actual_minutes = actual_minutes
        if final_cost is not None:
            wo.final_cost = final_cost

        kind = "approval" if to_status == WorkOrderStatus.APPROVED else "status_change"
        self._event(
            wo, kind=kind, actor_id=actor_id,
            from_status=from_status, to_status=to_status, note=note,
        )

        # Completion hooks: AI summary + knowledge-graph link event.
        if to_status == WorkOrderStatus.COMPLETED:
            wo.ai_summary = self.summarize(wo)
            self._event(wo, kind="ai_summary", actor_id=None, note=wo.ai_summary)
            # ponytail: KG link recorded as an event; project WOs as real Neo4j
            # nodes when the graph backend gains a work-order projection.
            if wo.equipment_id:
                self._event(
                    wo, kind="kg_link", actor_id=None,
                    note=f"maintained_by:{wo.assigned_to} performed_on:{wo.equipment_id}",
                )
        return await self.repo.add(wo)

    async def analytics(self, organization_id: uuid.UUID) -> dict[str, Any]:
        items, total = await self.list(organization_id, limit=10_000, offset=0)
        by_status: dict[str, int] = {}
        by_type: dict[str, int] = {}
        completed_durations: list[int] = []
        total_cost = 0.0
        overdue = 0
        now = self._now()
        for wo in items:
            by_status[wo.status] = by_status.get(wo.status, 0) + 1
            by_type[wo.maintenance_type] = by_type.get(wo.maintenance_type, 0) + 1
            if wo.final_cost is not None:
                total_cost += float(wo.final_cost)
            if wo.status in _DONE_STATES and wo.actual_minutes:
                completed_durations.append(wo.actual_minutes)
            if wo.status in _OPEN_STATES and wo.due_date and _aware(wo.due_date) < now:
                overdue += 1
        done = sum(by_status.get(s, 0) for s in _DONE_STATES)
        return {
            "total": total,
            "by_status": by_status,
            "by_type": by_type,
            "open_count": sum(by_status.get(s, 0) for s in _OPEN_STATES),
            "overdue_count": overdue,
            "completion_rate": round(done / total, 3) if total else 0.0,
            "mttr_minutes": (
                round(sum(completed_durations) / len(completed_durations), 1)
                if completed_durations else None
            ),
            # Downtime = user-recorded repair minutes on completed work orders.
            "downtime_minutes": sum(completed_durations),
            "total_cost": round(total_cost, 2),
        }

    async def timeline(
        self, organization_id: uuid.UUID, *, equipment_id: uuid.UUID | None = None
    ) -> Sequence[WorkOrder]:
        filters = {"equipment_id": equipment_id} if equipment_id else None
        return await self.repo.list_for_org(organization_id, limit=500, offset=0, filters=filters)


def _aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat stored times as UTC for comparison."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
