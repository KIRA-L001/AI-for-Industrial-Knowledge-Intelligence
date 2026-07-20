"""Compliance endpoints: rules, engine evaluation, violations, analytics.

Read requires `compliance.view`; rule management, evaluation, assignment, and
lifecycle transitions require `compliance.manage` (Lead+). Auditors get
read-only access via the view permission.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_compliance_service, require_permission
from app.models.user import User
from app.schemas.common import Page
from app.schemas.compliance import (
    ComplianceAnalytics,
    EvaluationResult,
    RuleCreate,
    RuleOut,
    RuleUpdate,
    ViolationAssign,
    ViolationOut,
    ViolationTransition,
)
from app.services.compliance import ComplianceService

router = APIRouter(prefix="/compliance", tags=["compliance"])

Service = Annotated[ComplianceService, Depends(get_compliance_service)]
CanView = Annotated[User, Depends(require_permission("compliance.view"))]
CanManage = Annotated[User, Depends(require_permission("compliance.manage"))]


# --- rules -------------------------------------------------------------
@router.get("/rules", response_model=list[RuleOut])
async def list_rules(user: CanView, service: Service) -> list[RuleOut]:
    return [RuleOut.model_validate(r) for r in await service.list_rules(user.organization_id)]


@router.post("/rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
async def create_rule(payload: RuleCreate, user: CanManage, service: Service) -> RuleOut:
    rule = await service.create_rule(user.organization_id, payload.model_dump())
    return RuleOut.model_validate(rule)


@router.patch("/rules/{rule_id}", response_model=RuleOut)
async def update_rule(
    rule_id: uuid.UUID, payload: RuleUpdate, user: CanManage, service: Service
) -> RuleOut:
    rule = await service.update_rule(
        user.organization_id, rule_id, payload.model_dump(exclude_unset=True)
    )
    return RuleOut.model_validate(rule)


@router.delete(
    "/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def delete_rule(rule_id: uuid.UUID, user: CanManage, service: Service) -> Response:
    await service.delete_rule(user.organization_id, rule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- engine + analytics --------------------------------------------------
@router.post("/evaluate", response_model=EvaluationResult)
async def evaluate(user: CanManage, service: Service) -> EvaluationResult:
    """Run all enabled rules and detect new violations (idempotent)."""
    return EvaluationResult(**await service.evaluate(user.organization_id, actor_id=user.id))


@router.get("/analytics", response_model=ComplianceAnalytics)
async def compliance_analytics(user: CanView, service: Service) -> ComplianceAnalytics:
    return ComplianceAnalytics(**await service.analytics(user.organization_id))


# --- violations ----------------------------------------------------------
@router.get("/violations", response_model=Page[ViolationOut])
async def list_violations(
    user: CanView,
    service: Service,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    severity: str | None = None,
    equipment_id: uuid.UUID | None = None,
    assigned_to: uuid.UUID | None = None,
) -> Page[ViolationOut]:
    candidate = {
        "status": status_filter, "severity": severity,
        "equipment_id": equipment_id, "assigned_to": assigned_to,
    }
    filters = {k: v for k, v in candidate.items() if v is not None}
    items, total = await service.list_violations(
        user.organization_id, limit=limit, offset=offset, filters=filters or None
    )
    return Page(
        items=[ViolationOut.model_validate(i) for i in items],
        total=total, limit=limit, offset=offset,
    )


@router.get("/violations/{vid}", response_model=ViolationOut)
async def get_violation(vid: uuid.UUID, user: CanView, service: Service) -> ViolationOut:
    return ViolationOut.model_validate(await service.get_violation(user.organization_id, vid))


@router.delete(
    "/violations/{vid}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def delete_violation(vid: uuid.UUID, user: CanManage, service: Service) -> Response:
    if not await service.violations.delete_for_org(vid, user.organization_id):
        from app.core.errors import NotFoundError

        raise NotFoundError("Violation not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/violations/{vid}/assign", response_model=ViolationOut)
async def assign_violation(
    vid: uuid.UUID, payload: ViolationAssign, user: CanManage, service: Service
) -> ViolationOut:
    v = await service.assign(
        user.organization_id, vid, assigned_to=payload.assigned_to,
        actor_id=user.id, due_date=payload.due_date, note=payload.note,
    )
    return ViolationOut.model_validate(v)


@router.post("/violations/{vid}/transition", response_model=ViolationOut)
async def transition_violation(
    vid: uuid.UUID, payload: ViolationTransition, user: CanView, service: Service
) -> ViolationOut:
    """Advance a violation through its lifecycle (validated state machine).

    Engineers resolve their own assigned violations (view permission suffices);
    verify/close remain manage-only.
    """
    to = payload.to_status.value
    if to in ("verified", "closed", "dismissed"):
        # Escalated actions need compliance.manage.
        from app.core.errors import ForbiddenError
        from app.services.rbac import RbacService

        rbac = RbacService(service.violations.session)
        if "compliance.manage" not in await rbac.effective_permissions(user):
            raise ForbiddenError("Missing required permission 'compliance.manage'.")
    v = await service.transition(
        user.organization_id, vid, to_status=to, actor_id=user.id,
        note=payload.note, resolution=payload.resolution,
    )
    return ViolationOut.model_validate(v)
