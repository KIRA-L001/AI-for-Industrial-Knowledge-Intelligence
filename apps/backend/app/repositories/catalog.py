"""Org-scoped repositories for plant/department/project/equipment/work-order entities."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.models.compliance import ComplianceRule, Violation
from app.models.equipment import Equipment
from app.models.maintenance import WorkOrder
from app.models.plant import Department, Plant
from app.models.project import Project
from app.repositories.base import OrgScopedRepository


class PlantRepository(OrgScopedRepository[Plant]):
    model = Plant


class DepartmentRepository(OrgScopedRepository[Department]):
    model = Department


class ProjectRepository(OrgScopedRepository[Project]):
    model = Project


class EquipmentRepository(OrgScopedRepository[Equipment]):
    model = Equipment


class WorkOrderRepository(OrgScopedRepository[WorkOrder]):
    model = WorkOrder

    async def next_sequence(self, organization_id: uuid.UUID) -> int:
        """1-based per-org counter for the human-friendly WO code."""
        result = await self.session.execute(
            select(func.count())
            .select_from(WorkOrder)
            .where(WorkOrder.organization_id == organization_id)
        )
        return int(result.scalar_one()) + 1


class ComplianceRuleRepository(OrgScopedRepository[ComplianceRule]):
    model = ComplianceRule


class ViolationRepository(OrgScopedRepository[Violation]):
    model = Violation

    async def next_sequence(self, organization_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Violation)
            .where(Violation.organization_id == organization_id)
        )
        return int(result.scalar_one()) + 1

    async def open_by_subject(self, organization_id: uuid.UUID) -> dict[str, Violation]:
        """Open violations keyed by (rule_id, subject_ref) for engine idempotency."""
        from app.models.enums import OPEN_VIOLATION_STATUSES

        rows = await self.list_for_org(organization_id, limit=10_000, offset=0)
        return {
            f"{v.rule_id}:{v.subject_ref}": v
            for v in rows
            if v.status in OPEN_VIOLATION_STATUSES
        }
