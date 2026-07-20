"""RBAC, session, and audit request/response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    description: str


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str
    is_system: bool
    permissions: list[PermissionOut] = []


class RoleCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=2, max_length=128)
    description: str = Field(default="", max_length=255)
    permissions: list[str] = []


class RolePermissionsUpdate(BaseModel):
    permissions: list[str]


class AssignRoleRequest(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID


class MyPermissions(BaseModel):
    """What the frontend consumes to drive route guards and nav visibility."""

    role: str
    permissions: list[str]


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device: str
    browser: str
    os: str
    ip_address: str
    created_at: datetime
    last_activity: datetime
    expires_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    user_id: uuid.UUID | None
    action: str
    status: str
    ip_address: str
    device: str
    meta: dict
