"""Compliance ORM models: configurable rules, violations, and violation events.

A ComplianceRule is DB-stored configuration evaluated by the rules engine; a
Violation is a detected breach with a full lifecycle; ViolationEvent is its
append-only history (mirrors the maintenance work-order pattern).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base, OrgScopedMixin, TimestampMixin, UUIDMixin
from app.db.types import GUID
from app.models.enums import RuleCondition, ViolationSeverity, ViolationStatus

JsonType = JSON().with_variant(JSONB(), "postgresql")


class ComplianceRule(UUIDMixin, OrgScopedMixin, TimestampMixin, Base):
    """A configurable compliance rule (evaluated by the rules engine)."""

    __tablename__ = "compliance_rules"

    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    standard: Mapped[str] = mapped_column(String(64), nullable=False, default="Internal SOP")
    condition: Mapped[str] = mapped_column(
        String(48), nullable=False, default=RuleCondition.EQUIPMENT_STATUS.value
    )
    params: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    severity: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ViolationSeverity.WARNING.value
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Violation(UUIDMixin, OrgScopedMixin, TimestampMixin, Base):
    """A detected compliance breach with a lifecycle + corrective action fields."""

    __tablename__ = "violations"

    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ViolationSeverity.WARNING.value, index=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ViolationStatus.DETECTED.value, index=True
    )
    standard: Mapped[str] = mapped_column(String(64), nullable=False, default="Internal SOP")

    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("compliance_rules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Stable key for engine idempotency (e.g. "equipment:<id>" or "org").
    subject_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="", index=True)

    # Corrective action fields (folded into the violation).
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)

    evidence: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    events: Mapped[list[ViolationEvent]] = relationship(
        back_populates="violation",
        cascade="all, delete-orphan",
        order_by="ViolationEvent.created_at",
        lazy="selectin",
    )


class ViolationEvent(UUIDMixin, Base):
    """Append-only lifecycle/note event on a violation."""

    __tablename__ = "violation_events"

    violation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("violations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    violation: Mapped[Violation] = relationship(back_populates="events")
