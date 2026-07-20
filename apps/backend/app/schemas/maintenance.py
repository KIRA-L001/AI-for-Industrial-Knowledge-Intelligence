"""Work order / maintenance Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Criticality, MaintenanceType, WorkOrderStatus


class WorkOrderCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    maintenance_type: MaintenanceType = MaintenanceType.CORRECTIVE
    priority: Criticality = Criticality.MEDIUM
    equipment_id: uuid.UUID | None = None
    assigned_to: uuid.UUID | None = None
    due_date: datetime | None = None
    scheduled_for: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=0)
    cost_estimate: float | None = Field(default=None, ge=0)
    details: dict = Field(default_factory=dict)


class WorkOrderUpdate(BaseModel):
    """Field edits (not lifecycle). Status changes go through /transition."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    maintenance_type: MaintenanceType | None = None
    priority: Criticality | None = None
    equipment_id: uuid.UUID | None = None
    due_date: datetime | None = None
    scheduled_for: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=0)
    cost_estimate: float | None = Field(default=None, ge=0)
    final_cost: float | None = Field(default=None, ge=0)
    details: dict | None = None


class TransitionRequest(BaseModel):
    to_status: WorkOrderStatus
    note: str | None = None
    actual_minutes: int | None = Field(default=None, ge=0)
    final_cost: float | None = Field(default=None, ge=0)


class AssignRequest(BaseModel):
    assigned_to: uuid.UUID
    note: str | None = None


class WorkOrderEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    from_status: str | None
    to_status: str | None
    note: str | None
    actor_id: uuid.UUID | None
    created_at: datetime


class WorkOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    title: str
    description: str | None
    status: str
    maintenance_type: str
    priority: str
    equipment_id: uuid.UUID | None
    assigned_to: uuid.UUID | None
    due_date: datetime | None
    scheduled_for: datetime | None
    estimated_minutes: int | None
    actual_minutes: int | None
    cost_estimate: float | None
    final_cost: float | None
    details: dict
    ai_summary: str | None
    created_at: datetime
    events: list[WorkOrderEventOut] = []


class WorkOrderAnalytics(BaseModel):
    total: int
    by_status: dict[str, int]
    by_type: dict[str, int]
    open_count: int
    overdue_count: int
    completion_rate: float  # completed+closed / total
    mttr_minutes: float | None  # mean actual_minutes of completed WOs
    downtime_minutes: int = 0  # summed actual_minutes of completed WOs
    total_cost: float
