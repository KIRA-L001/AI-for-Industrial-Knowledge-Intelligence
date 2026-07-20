"""Domain enumerations shared across models and schemas."""

from enum import StrEnum


class ProjectStatus(StrEnum):
    PLANNING = "planning"
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class EquipmentStatus(StrEnum):
    OPERATIONAL = "operational"
    MAINTENANCE = "maintenance"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    DECOMMISSIONED = "decommissioned"


class Criticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class WorkOrderStatus(StrEnum):
    """Work order lifecycle states (Maximo/ServiceNow-style)."""

    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    ASSIGNED = "assigned"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    WAITING_PARTS = "waiting_parts"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class MaintenanceType(StrEnum):
    PREVENTIVE = "preventive"
    CORRECTIVE = "corrective"
    PREDICTIVE = "predictive"
    EMERGENCY = "emergency"
    CONDITION_BASED = "condition_based"
    SHUTDOWN = "shutdown"
    INSPECTION = "inspection"
    CALIBRATION = "calibration"
    REPLACEMENT = "replacement"
    UPGRADE = "upgrade"


# Allowed lifecycle transitions. Any (from → to) not listed is rejected (409).
# Single source of truth for the work-order state machine.
WORK_ORDER_TRANSITIONS: dict[str, set[str]] = {
    WorkOrderStatus.DRAFT: {WorkOrderStatus.PENDING_APPROVAL, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.PENDING_APPROVAL: {WorkOrderStatus.APPROVED, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.APPROVED: {WorkOrderStatus.ASSIGNED, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.ASSIGNED: {
        WorkOrderStatus.SCHEDULED, WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.CANCELLED,
    },
    WorkOrderStatus.SCHEDULED: {WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.IN_PROGRESS: {
        WorkOrderStatus.WAITING_PARTS, WorkOrderStatus.WAITING_APPROVAL,
        WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED,
    },
    WorkOrderStatus.WAITING_PARTS: {WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.CANCELLED},
    WorkOrderStatus.WAITING_APPROVAL: {
        WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED,
    },
    WorkOrderStatus.COMPLETED: {WorkOrderStatus.CLOSED, WorkOrderStatus.IN_PROGRESS},
    WorkOrderStatus.CANCELLED: set(),
    WorkOrderStatus.CLOSED: set(),
}


def can_transition(current: str, target: str) -> bool:
    """Whether a work order may move from `current` to `target` status."""
    return target in WORK_ORDER_TRANSITIONS.get(current, set())


class ViolationSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    MAJOR = "major"
    CRITICAL = "critical"


# Score penalty per open violation, by severity.
# ponytail: weights sized so a busy plant (~10 open violations) scores ~50,
# not a flat 0 — old weights (8/20/40) zeroed the score with 3 open majors.
SEVERITY_WEIGHT: dict[str, int] = {
    ViolationSeverity.INFO: 1,
    ViolationSeverity.WARNING: 3,
    ViolationSeverity.MAJOR: 6,
    ViolationSeverity.CRITICAL: 12,
}


class ViolationStatus(StrEnum):
    DETECTED = "detected"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    VERIFIED = "verified"
    CLOSED = "closed"
    DISMISSED = "dismissed"


# Statuses that still count against the compliance score.
OPEN_VIOLATION_STATUSES: set[str] = {
    ViolationStatus.DETECTED, ViolationStatus.ASSIGNED,
    ViolationStatus.IN_PROGRESS, ViolationStatus.RESOLVED,
}

VIOLATION_TRANSITIONS: dict[str, set[str]] = {
    ViolationStatus.DETECTED: {ViolationStatus.ASSIGNED, ViolationStatus.DISMISSED},
    ViolationStatus.ASSIGNED: {ViolationStatus.IN_PROGRESS, ViolationStatus.DISMISSED},
    ViolationStatus.IN_PROGRESS: {ViolationStatus.RESOLVED, ViolationStatus.DISMISSED},
    ViolationStatus.RESOLVED: {ViolationStatus.VERIFIED, ViolationStatus.IN_PROGRESS},
    ViolationStatus.VERIFIED: {ViolationStatus.CLOSED, ViolationStatus.IN_PROGRESS},
    ViolationStatus.CLOSED: set(),
    ViolationStatus.DISMISSED: set(),
}


def can_transition_violation(current: str, target: str) -> bool:
    return target in VIOLATION_TRANSITIONS.get(current, set())


class RuleCondition(StrEnum):
    """Built-in rule condition types. New *rules* need no code (DB config);
    a new *condition type* adds one evaluator in services/compliance.py."""

    EQUIPMENT_STATUS = "equipment_status"          # equipment.status in params["statuses"]
    WORK_ORDER_OVERDUE = "work_order_overdue"      # open WOs past due_date
    MISSING_DOCUMENTATION = "missing_documentation"  # assets exist but no ready docs


class DocumentStatus(StrEnum):
    """Document processing pipeline state machine.

    uploaded → ocr → extracted → graphed → embedded → ready (or failed).
    """

    UPLOADED = "uploaded"
    OCR = "ocr"
    EXTRACTED = "extracted"
    GRAPHED = "graphed"
    EMBEDDED = "embedded"
    READY = "ready"
    FAILED = "failed"
