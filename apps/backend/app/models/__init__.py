"""ORM models package.

Importing this package imports every model module so that `Base.metadata`
is fully populated for Alembic autogenerate. Add new models here as phases land.
"""

from app.db.base import Base
from app.models.compliance import ComplianceRule, Violation, ViolationEvent
from app.models.document import Document
from app.models.document_page import DocumentPage
from app.models.equipment import Equipment
from app.models.knowledge import Chunk, Entity, Relationship
from app.models.maintenance import WorkOrder, WorkOrderEvent
from app.models.organization import Organization
from app.models.plant import Department, Plant
from app.models.project import Project
from app.models.rbac import (
    AuditLog,
    EmailVerificationToken,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    Session,
    UserRole,
)
from app.models.user import User

__all__ = [
    "AuditLog",
    "Base",
    "Chunk",
    "ComplianceRule",
    "Department",
    "Document",
    "DocumentPage",
    "EmailVerificationToken",
    "Entity",
    "Equipment",
    "Organization",
    "PasswordResetToken",
    "Permission",
    "Plant",
    "Project",
    "Relationship",
    "Role",
    "RolePermission",
    "Session",
    "User",
    "UserRole",
    "Violation",
    "ViolationEvent",
    "WorkOrder",
    "WorkOrderEvent",
]
