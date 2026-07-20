"""Compliance Pydantic schemas: rules, violations, evaluation, analytics."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RuleCondition, ViolationSeverity, ViolationStatus


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    standard: str = Field(default="Internal SOP", max_length=64)
    condition: RuleCondition
    params: dict = Field(default_factory=dict)
    severity: ViolationSeverity = ViolationSeverity.WARNING
    enabled: bool = True


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    standard: str | None = Field(default=None, max_length=64)
    params: dict | None = None
    severity: ViolationSeverity | None = None
    enabled: bool | None = None


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str
    standard: str
    condition: str
    params: dict
    severity: str
    enabled: bool
    created_at: datetime


class ViolationTransition(BaseModel):
    to_status: ViolationStatus
    note: str | None = None
    resolution: str | None = None


class ViolationAssign(BaseModel):
    assigned_to: uuid.UUID
    due_date: datetime | None = None
    note: str | None = None


class ViolationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    from_status: str | None
    to_status: str | None
    note: str | None
    actor_id: uuid.UUID | None
    created_at: datetime


class ViolationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    title: str
    severity: str
    status: str
    standard: str
    rule_id: uuid.UUID | None
    equipment_id: uuid.UUID | None
    subject_ref: str
    assigned_to: uuid.UUID | None
    due_date: datetime | None
    resolution: str | None
    evidence: dict
    ai_summary: str | None
    created_at: datetime
    events: list[ViolationEventOut] = []


class EvaluationResult(BaseModel):
    rules_evaluated: int
    violations_detected: int  # newly created this run
    auto_resolved: int = 0    # open violations whose condition cleared
    open_total: int


class HighRiskEquipment(BaseModel):
    equipment_id: str
    open_violations: int


class ComplianceAnalytics(BaseModel):
    score: int  # 0-100
    open_count: int
    by_severity: dict[str, int]
    by_status: dict[str, int]
    by_standard: dict[str, int]
    total_violations: int
    high_risk_equipment: list[HighRiskEquipment] = []
    trend: dict[str, int] = {}
    ai_summary: str = ""
