"""Work order + lifecycle-event ORM models (org-scoped maintenance module).

A WorkOrder is the operational unit of maintenance work; WorkOrderEvent is its
append-only lifecycle/approval/note history. Rich satellite data (parts, tools,
SOP refs, attachments, AI recommendations, costs) lives in JSON columns so the
schema stays lean until a dedicated table is warranted.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base, OrgScopedMixin, TimestampMixin, UUIDMixin
from app.db.types import GUID
from app.models.enums import Criticality, MaintenanceType, WorkOrderStatus

JsonType = JSON().with_variant(JSONB(), "postgresql")


class WorkOrder(UUIDMixin, OrgScopedMixin, TimestampMixin, Base):
    """A maintenance work order with a full lifecycle."""

    __tablename__ = "work_orders"

    # Human-friendly sequential code, e.g. "WO-1042" (assigned at creation).
    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=WorkOrderStatus.DRAFT.value, index=True
    )
    maintenance_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default=MaintenanceType.CORRECTIVE.value
    )
    priority: Mapped[str] = mapped_column(
        String(32), nullable=False, default=Criticality.MEDIUM.value
    )

    equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    cost_estimate: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    final_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)

    # Flexible bags: {"parts": [...], "tools": [...], "sop_refs": [...],
    # "ai_recommendations": [...], "attachments": [...]}.
    details: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    # AI-written summary produced on completion.
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    events: Mapped[list[WorkOrderEvent]] = relationship(
        back_populates="work_order",
        cascade="all, delete-orphan",
        order_by="WorkOrderEvent.created_at",
        lazy="selectin",
    )


class WorkOrderEvent(UUIDMixin, Base):
    """Append-only lifecycle/approval/note event on a work order."""

    __tablename__ = "work_order_events"

    work_order_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("work_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # e.g. "status_change", "approval", "note", "assignment", "ai_summary".
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    work_order: Mapped[WorkOrder] = relationship(back_populates="events")
