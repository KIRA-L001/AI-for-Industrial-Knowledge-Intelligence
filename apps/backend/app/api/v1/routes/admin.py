"""Admin RBAC & audit endpoints (permission-guarded).

Roles/permissions CRUD, role assignment, and audit log access. Every route is
protected by a fine-grained permission via `require_permission`.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import delete

from app.api.deps import DbSession, get_audit_service, get_rbac_service, require_permission
from app.models.user import User
from app.schemas.rbac import (
    AssignRoleRequest,
    AuditLogOut,
    PermissionOut,
    RoleCreate,
    RoleOut,
    RolePermissionsUpdate,
)
from app.schemas.user import UserOut
from app.services.audit import AuditService
from app.services.rbac import RbacService


class UserActiveUpdate(BaseModel):
    is_active: bool

router = APIRouter(prefix="/admin", tags=["admin"])

RbacDep = Annotated[RbacService, Depends(get_rbac_service)]
AuditDep = Annotated[AuditService, Depends(get_audit_service)]

# Permission guards double as the current-user provider.
ManageRoles = Annotated[User, Depends(require_permission("roles.manage"))]
ViewAudit = Annotated[User, Depends(require_permission("audit.view"))]


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(_: ManageRoles, rbac: RbacDep) -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in await rbac.list_permissions()]


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(user: ManageRoles, rbac: RbacDep) -> list[RoleOut]:
    roles = await rbac.list_roles(user.organization_id)
    return [RoleOut.model_validate(r) for r in roles]


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
async def create_role(payload: RoleCreate, user: ManageRoles, rbac: RbacDep) -> RoleOut:
    role = await rbac.create_role(
        user.organization_id,
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        permission_slugs=payload.permissions,
    )
    return RoleOut.model_validate(role)


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
async def set_role_permissions(
    role_id: uuid.UUID, payload: RolePermissionsUpdate, user: ManageRoles, rbac: RbacDep
) -> RoleOut:
    role = await rbac.set_role_permissions(user.organization_id, role_id, payload.permissions)
    return RoleOut.model_validate(role)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_role(role_id: uuid.UUID, user: ManageRoles, rbac: RbacDep) -> Response:
    await rbac.delete_role(user.organization_id, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/roles/assign", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def assign_role(
    payload: AssignRoleRequest, user: ManageRoles, rbac: RbacDep, audit: AuditDep
) -> Response:
    await rbac.assign_role(user.organization_id, payload.user_id, payload.role_id)
    await audit.log(
        action="role_change", user_id=user.id,
        meta={"target_user": str(payload.user_id), "role": str(payload.role_id), "op": "assign"},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/roles/revoke", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def revoke_role(
    payload: AssignRoleRequest, user: ManageRoles, rbac: RbacDep, audit: AuditDep
) -> Response:
    await rbac.revoke_role(payload.user_id, payload.role_id)
    await audit.log(
        action="role_change", user_id=user.id,
        meta={"target_user": str(payload.user_id), "role": str(payload.role_id), "op": "revoke"},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/audit", response_model=list[AuditLogOut])
async def list_audit_logs(
    _: ViewAudit,
    audit: AuditDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    action: str | None = None,
) -> list[AuditLogOut]:
    rows = await audit.list(limit=limit, offset=offset, action=action)
    return [AuditLogOut.model_validate(r) for r in rows]


# --- user management ---------------------------------------------------
ManageUsers = Annotated[User, Depends(require_permission("users.update"))]
ViewUsers = Annotated[User, Depends(require_permission("users.read"))]


@router.get("/users")
async def list_users(user: ViewUsers, db: DbSession) -> list[UserOut]:
    from sqlalchemy import select

    rows = await db.execute(
        select(User).where(User.organization_id == user.organization_id).limit(500)
    )
    return [UserOut.model_validate(u) for u in rows.scalars().all()]


@router.post("/users/{user_id}/activate", response_model=UserOut)
async def set_user_active(
    user_id: uuid.UUID, payload: UserActiveUpdate, user: ManageUsers,
    db: DbSession, audit: AuditDep,
) -> UserOut:
    from sqlalchemy import select

    row = await db.execute(
        select(User).where(User.id == user_id, User.organization_id == user.organization_id)
    )
    target = row.scalar_one_or_none()
    if target is None:
        from app.core.errors import NotFoundError

        raise NotFoundError("User not found.")
    if target.id == user.id:
        from app.core.errors import ConflictError

        raise ConflictError("You cannot deactivate your own account.")
    target.is_active = payload.is_active
    if payload.is_active:
        target.is_verified = True  # activation doubles as join-request approval
    await db.flush()
    await audit.log(
        action="account_status", user_id=user.id,
        meta={"target_user": str(user_id), "is_active": payload.is_active},
    )
    return UserOut.model_validate(target)


@router.delete(
    "/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def delete_user(
    user_id: uuid.UUID,
    user: Annotated[User, Depends(require_permission("users.delete"))],
    db: DbSession, audit: AuditDep,
) -> Response:
    """Remove a user from the org (e.g. reject a pending join request)."""
    from sqlalchemy import select

    from app.core.errors import ConflictError, NotFoundError

    row = await db.execute(
        select(User).where(User.id == user_id, User.organization_id == user.organization_id)
    )
    target = row.scalar_one_or_none()
    if target is None:
        raise NotFoundError("User not found.")
    if target.id == user.id:
        raise ConflictError("You cannot delete your own account.")
    await db.delete(target)
    await audit.log(
        action="user_deleted", user_id=user.id, meta={"target_user": str(user_id)}
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class CreateMemberRequest(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: Literal["lead", "engineer"] = "engineer"


CreateUsers = Annotated[User, Depends(require_permission("users.create"))]


@router.post("/users/create", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_member(
    payload: CreateMemberRequest, user: CreateUsers,
    db: DbSession, audit: AuditDep, rbac: RbacDep,
) -> UserOut:
    """Create a user under the current organization (no new org created)."""
    from app.core.security import Role, hash_password
    from app.models.user import User as UserModel

    legacy_role = Role.ENGINEER.value if payload.role == "engineer" else Role.OWNER.value
    new_user = UserModel(
        organization_id=user.organization_id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=legacy_role,
        is_active=True,
        is_verified=True,  # created by an admin — no approval needed
    )
    db.add(new_user)
    await db.flush()
    await db.refresh(new_user)

    roles = await rbac.list_roles(user.organization_id)
    slug = "engineer" if payload.role == "engineer" else "super_admin"
    role_obj = next((r for r in roles if r.slug == slug), None)
    if role_obj:
        await rbac.assign_role(user.organization_id, new_user.id, role_obj.id)

    await audit.log(
        action="user_created", user_id=user.id,
        meta={"new_user": str(new_user.id), "role": payload.role},
    )
    return UserOut.model_validate(new_user)


# --- simulation control -------------------------------------------------
ManageSettings = Annotated[User, Depends(require_permission("settings.edit"))]


@router.delete(
    "/organizations/{org_id}/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def reset_organization(
    org_id: uuid.UUID, user: ManageSettings, db: DbSession
) -> Response:
    """Delete all maintenance + compliance data for the caller's own org.

    Equipment (restored to operational), documents, and team are preserved;
    analytics recompute to zero.
    """
    from sqlalchemy import update

    from app.core.errors import ForbiddenError
    from app.models.compliance import Violation
    from app.models.equipment import Equipment
    from app.models.maintenance import WorkOrder

    if org_id != user.organization_id:
        raise ForbiddenError("You can only reset your own organization.")
    # ponytail: hard DELETE (events cascade via FK); add archive export when rollback matters.
    await db.execute(delete(WorkOrder).where(WorkOrder.organization_id == org_id))
    await db.execute(delete(Violation).where(Violation.organization_id == org_id))
    await db.execute(
        update(Equipment)
        .where(Equipment.organization_id == org_id)
        .values(status="operational")
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
