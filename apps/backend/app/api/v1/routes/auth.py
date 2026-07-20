"""Authentication & session endpoints.

register, login, refresh, logout, me, my-permissions, sessions, password reset.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import (
    CurrentSessionId,
    CurrentUser,
    get_auth_service,
    get_rbac_service,
    get_session_service,
)
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.schemas.auth import (
    AuthResult,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetIssued,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)
from app.schemas.rbac import MyPermissions, SessionOut
from app.schemas.user import UserOut
from app.services.auth import AuthService
from app.services.rbac import RbacService
from app.services.session import SessionService

router = APIRouter(prefix="/auth", tags=["auth"])

AuthDep = Annotated[AuthService, Depends(get_auth_service)]
RbacDep = Annotated[RbacService, Depends(get_rbac_service)]
SessionDep = Annotated[SessionService, Depends(get_session_service)]


def _ctx(request: Request) -> tuple[str, str]:
    ip = request.client.host if request.client else ""
    return ip, request.headers.get("user-agent", "")


@router.post("/register", response_model=AuthResult, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, service: AuthDep) -> AuthResult:
    """Create a new organization and its owner user, returning tokens."""
    ip, ua = _ctx(request)
    return await service.register(
        organization_name=payload.organization_name,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        role=payload.role,
        ip=ip,
        user_agent=ua,
    )


@router.post("/login", response_model=AuthResult)
async def login(payload: LoginRequest, request: Request, service: AuthDep) -> AuthResult:
    ip, ua = _ctx(request)
    return await service.login(
        email=payload.email, password=payload.password, ip=ip, user_agent=ua
    )


@router.post("/refresh", response_model=TokenPair)
async def refresh(payload: RefreshRequest, service: AuthDep) -> TokenPair:
    """Rotate the refresh token (old token is invalidated)."""
    return await service.refresh(refresh_token=payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def logout(
    request: Request,
    user: CurrentUser,
    session_id: CurrentSessionId,
    service: AuthDep,
) -> Response:
    """Revoke the current session."""
    if session_id is not None:
        ip, _ = _ctx(request)
        await service.logout(user=user, session_id=session_id, ip=ip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
async def me(current_user: CurrentUser) -> UserOut:
    return UserOut.model_validate(current_user)


@router.get("/me/permissions", response_model=MyPermissions)
async def my_permissions(current_user: CurrentUser, rbac: RbacDep) -> MyPermissions:
    """Effective permissions for the current user (frontend authorization source)."""
    perms = await rbac.effective_permissions(current_user)
    return MyPermissions(role=current_user.role, permissions=sorted(perms))


@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(current_user: CurrentUser, sessions: SessionDep) -> list[SessionOut]:
    rows = await sessions.list_active(current_user.id)
    return [SessionOut.model_validate(r) for r in rows]


@router.delete(
    "/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def revoke_session(
    session_id: uuid.UUID, current_user: CurrentUser, sessions: SessionDep
) -> Response:
    if not await sessions.revoke(session_id, current_user.id):
        raise NotFoundError("Session not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/sessions/revoke-all", response_model=dict)
async def revoke_all_sessions(
    current_user: CurrentUser,
    session_id: CurrentSessionId,
    sessions: SessionDep,
    keep_current: bool = True,
) -> dict[str, int]:
    """Log out from all devices. By default keeps the current session alive."""
    revoked = await sessions.revoke_all(
        current_user.id, except_id=session_id if keep_current else None
    )
    return {"revoked": revoked}


@router.post("/password-reset/request", response_model=PasswordResetIssued)
async def request_password_reset(
    payload: PasswordResetRequest, service: AuthDep
) -> PasswordResetIssued:
    """Issue a reset token. Always returns 200 to avoid email enumeration."""
    token = await service.request_password_reset(email=payload.email)
    settings = get_settings()
    return PasswordResetIssued(
        message="If the email exists, a reset link has been sent.",
        reset_token=None if settings.is_production else token,
    )


@router.post(
    "/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT, response_class=Response
)
async def confirm_password_reset(
    payload: PasswordResetConfirm, service: AuthDep
) -> Response:
    await service.confirm_password_reset(
        token=payload.token, new_password=payload.new_password
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
