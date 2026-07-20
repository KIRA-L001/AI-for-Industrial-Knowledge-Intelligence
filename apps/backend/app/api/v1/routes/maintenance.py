"""Maintenance / work-order endpoints (org-scoped, RBAC-guarded).

Read requires `maintenance.view`; create/edit/transition require
`maintenance.create`; approvals/assignment require `maintenance.approve`.
The permission guards double as the current-user provider.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_maintenance_service, require_permission
from app.models.user import User
from app.schemas.common import Page
from app.schemas.maintenance import (
    AssignRequest,
    TransitionRequest,
    WorkOrderAnalytics,
    WorkOrderCreate,
    WorkOrderOut,
    WorkOrderUpdate,
)
from app.services.maintenance import MaintenanceService

router = APIRouter(prefix="/maintenance", tags=["maintenance"])

Service = Annotated[MaintenanceService, Depends(get_maintenance_service)]
CanView = Annotated[User, Depends(require_permission("maintenance.view"))]
CanEdit = Annotated[User, Depends(require_permission("maintenance.create"))]
CanApprove = Annotated[User, Depends(require_permission("maintenance.approve"))]


@router.get("/work-orders", response_model=Page[WorkOrderOut])
async def list_work_orders(
    user: CanView,
    service: Service,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    equipment_id: uuid.UUID | None = None,
    assigned_to: uuid.UUID | None = None,
) -> Page[WorkOrderOut]:
    candidate = {"status": status_filter, "equipment_id": equipment_id, "assigned_to": assigned_to}
    filters = {k: v for k, v in candidate.items() if v is not None}
    items, total = await service.list(
        user.organization_id, limit=limit, offset=offset, filters=filters or None
    )
    return Page(
        items=[WorkOrderOut.model_validate(i) for i in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/analytics", response_model=WorkOrderAnalytics)
async def work_order_analytics(user: CanView, service: Service) -> WorkOrderAnalytics:
    return WorkOrderAnalytics(**await service.analytics(user.organization_id))


@router.get("/timeline", response_model=list[WorkOrderOut])
async def maintenance_timeline(
    user: CanView, service: Service, equipment_id: uuid.UUID | None = None
) -> list[WorkOrderOut]:
    rows = await service.timeline(user.organization_id, equipment_id=equipment_id)
    return [WorkOrderOut.model_validate(r) for r in rows]


@router.post("/work-orders", response_model=WorkOrderOut, status_code=status.HTTP_201_CREATED)
async def create_work_order(
    payload: WorkOrderCreate, user: CanEdit, service: Service
) -> WorkOrderOut:
    wo = await service.create(
        user.organization_id, payload.model_dump(exclude_none=True), actor_id=user.id
    )
    return WorkOrderOut.model_validate(wo)


@router.get("/work-orders/{wo_id}", response_model=WorkOrderOut)
async def get_work_order(wo_id: uuid.UUID, user: CanView, service: Service) -> WorkOrderOut:
    return WorkOrderOut.model_validate(await service.get(user.organization_id, wo_id))


@router.patch("/work-orders/{wo_id}", response_model=WorkOrderOut)
async def update_work_order(
    wo_id: uuid.UUID, payload: WorkOrderUpdate, user: CanEdit, service: Service
) -> WorkOrderOut:
    wo = await service.update(user.organization_id, wo_id, payload.model_dump(exclude_unset=True))
    return WorkOrderOut.model_validate(wo)


@router.post("/work-orders/{wo_id}/transition", response_model=WorkOrderOut)
async def transition_work_order(
    wo_id: uuid.UUID, payload: TransitionRequest, user: CanEdit, service: Service
) -> WorkOrderOut:
    """Advance a work order through its lifecycle (validated state machine)."""
    wo = await service.transition(
        user.organization_id, wo_id, to_status=payload.to_status.value, actor_id=user.id,
        note=payload.note, actual_minutes=payload.actual_minutes, final_cost=payload.final_cost,
    )
    # Completing repair work restores the equipment and clears the compliance
    # findings it caused: restore the asset, then re-evaluate to auto-close
    # violations whose condition (offline/degraded/overdue) no longer holds.
    if payload.to_status.value == "completed":
        from sqlalchemy import select, update

        from app.api.deps import get_compliance_service
        from app.models.equipment import Equipment

        if wo.equipment_id and wo.maintenance_type in ("corrective", "emergency"):
            await service.repo.session.execute(
                update(Equipment)
                .where(Equipment.id == wo.equipment_id)
                .values(status="operational")
            )
        compliance = get_compliance_service(service.repo.session)
        await compliance.evaluate(user.organization_id, actor_id=user.id)
    return WorkOrderOut.model_validate(wo)


@router.delete(
    "/work-orders/{wo_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def delete_work_order(wo_id: uuid.UUID, user: CanEdit, service: Service) -> Response:
    await service.repo.delete_for_org(wo_id, user.organization_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/work-orders/{wo_id}/assign", response_model=WorkOrderOut)
async def assign_work_order(
    wo_id: uuid.UUID, payload: AssignRequest, user: CanApprove, service: Service
) -> WorkOrderOut:
    wo = await service.assign(
        user.organization_id, wo_id, assigned_to=payload.assigned_to,
        actor_id=user.id, note=payload.note,
    )
    return WorkOrderOut.model_validate(wo)


@router.post("/work-orders/{wo_id}/approve", response_model=WorkOrderOut)
async def approve_work_order(
    wo_id: uuid.UUID, user: CanApprove, service: Service, note: str | None = None
) -> WorkOrderOut:
    """Approve a pending work order (Lead/Manager)."""
    from app.models.enums import WorkOrderStatus

    wo = await service.transition(
        user.organization_id, wo_id, to_status=WorkOrderStatus.APPROVED.value,
        actor_id=user.id, note=note,
    )
    return WorkOrderOut.model_validate(wo)
