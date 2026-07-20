"""Authentication business logic: registration, login, refresh, logout, reset.

Routes stay thin and delegate here. This service owns the rules and persistence
orchestration: organization + owner creation, RBAC seeding, session issuance,
account lockout, and audit logging.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, NoReturn

import jwt

from app.core.config import get_settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    Role,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.organization import Organization
from app.models.rbac import Session
from app.models.user import User
from app.repositories.organization import OrganizationRepository
from app.repositories.user import UserRepository
from app.schemas.auth import AuthResult, TokenPair
from app.schemas.user import UserOut
from app.services.audit import AuditService
from app.services.rbac import RbacService
from app.services.session import SessionService

# ponytail: lockout thresholds are constants; lift to Settings if ops wants them tunable.
_MAX_FAILED_LOGINS = 5
_LOCKOUT_MINUTES = 15


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "org"


class AuthService:
    """Coordinates users/orgs, RBAC seeding, sessions, audit, and token issuance."""

    def __init__(
        self,
        users: UserRepository,
        orgs: OrganizationRepository,
        sessions: SessionService,
        audit: AuditService,
        rbac: RbacService,
    ) -> None:
        self.users = users
        self.orgs = orgs
        self.sessions = sessions
        self.audit = audit
        self.rbac = rbac

    # --- token helpers -------------------------------------------------
    def _issue_tokens(self, user: User, session: Session, refresh_raw: str) -> TokenPair:
        claims: dict[str, Any] = {
            "org": str(user.organization_id),
            "role": user.role,
            "sid": str(session.id),
        }
        return TokenPair(
            access_token=create_access_token(str(user.id), claims),
            refresh_token=refresh_raw,
        )

    async def _result(self, user: User, *, ip: str, user_agent: str) -> AuthResult:
        session, refresh_raw = await self.sessions.create(
            user.id, ip=ip, user_agent=user_agent
        )
        return AuthResult(
            user=UserOut.model_validate(user),
            tokens=self._issue_tokens(user, session, refresh_raw),
        )

    async def _deny(self, message: str) -> NoReturn:
        """Persist any security-state writes (lockout counter, failed-login audit)
        then raise 401. Needed because the request DB dependency rolls back on any
        raised exception, which would otherwise discard those writes.
        """
        await self.users.session.commit()
        raise UnauthorizedError(message)

    async def _unique_slug(self, name: str) -> str:
        base = _slugify(name)
        slug = base
        suffix = 1
        while await self.orgs.get_by_slug(slug) is not None:
            suffix += 1
            slug = f"{base}-{suffix}"
        return slug

    # --- use cases -----------------------------------------------------
    async def register(
        self,
        *,
        organization_name: str,
        email: str,
        full_name: str,
        password: str,
        role: str = "lead",
        ip: str = "",
        user_agent: str = "",
    ) -> AuthResult:
        """Create a new organization and its first user (lead = owner perms,
        engineer = engineer perms), seeding RBAC roles.

        If an engineer names an organization that already exists, they join it
        as a pending member (inactive until the lead approves) — no session.
        """
        email = email.lower()
        if await self.users.get_by_email(email) is not None:
            raise ConflictError("A user with this email already exists.")

        existing_org = await self.orgs.get_by_slug(_slugify(organization_name))
        if role == "engineer" and existing_org is not None:
            user = User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(password),
                role=Role.ENGINEER.value,
                organization_id=existing_org.id,
                is_active=False,  # awaits lead approval
                is_verified=False,
            )
            user = await self.users.add(user)
            roles = await self.rbac.seed_org_roles(existing_org.id)  # idempotent
            await self.rbac.assign_role(existing_org.id, user.id, roles["engineer"].id)
            await self.audit.log(
                action="join_request", user_id=user.id, ip_address=ip,
                meta={"email": email, "organization": existing_org.name},
            )
            return AuthResult(user=UserOut.model_validate(user), pending=True)

        organization = Organization(
            name=organization_name,
            slug=await self._unique_slug(organization_name),
        )
        organization = await self.orgs.add(organization)

        legacy_role = Role.ENGINEER.value if role == "engineer" else Role.OWNER.value
        user = User(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=legacy_role,
            organization_id=organization.id,
            is_verified=True,  # org creator needs no approval
        )
        user = await self.users.add(user)

        roles = await self.rbac.seed_org_roles(organization.id)
        rbac_slug = "engineer" if role == "engineer" else "super_admin"
        await self.rbac.assign_role(organization.id, user.id, roles[rbac_slug].id)

        await self.audit.log(
            action="user_creation", user_id=user.id, ip_address=ip,
            meta={"email": email, "role": user.role},
        )
        await self.audit.log(action="login", user_id=user.id, ip_address=ip)
        return await self._result(user, ip=ip, user_agent=user_agent)

    async def login(
        self, *, email: str, password: str, ip: str = "", user_agent: str = ""
    ) -> AuthResult:
        user = await self.users.get_by_email(email.lower())
        if user is None:
            await self.audit.log(
                action="failed_login", status="failure", ip_address=ip,
                meta={"email": email.lower(), "reason": "unknown_user"},
            )
            await self._deny("Invalid email or password.")

        locked_until = user.locked_until
        if locked_until is not None and locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=UTC)  # SQLite returns naive
        if locked_until is not None and locked_until > datetime.now(UTC):
            await self.audit.log(
                action="failed_login", status="failure", user_id=user.id,
                ip_address=ip, meta={"reason": "locked"},
            )
            await self._deny("Account is temporarily locked. Try again later.")

        if not verify_password(password, user.hashed_password):
            user.failed_login_count += 1
            reason = "bad_password"
            if user.failed_login_count >= _MAX_FAILED_LOGINS:
                user.locked_until = datetime.now(UTC) + timedelta(minutes=_LOCKOUT_MINUTES)
                await self.audit.log(
                    action="account_lock", status="failure", user_id=user.id,
                    ip_address=ip, meta={"failed_count": user.failed_login_count},
                )
                reason = "locked_out"
            await self.users.add(user)
            await self.audit.log(
                action="failed_login", status="failure", user_id=user.id,
                ip_address=ip, meta={"reason": reason},
            )
            await self._deny("Invalid email or password.")

        if not user.is_active:
            raise UnauthorizedError(
                "Account is awaiting lead approval."
                if not user.is_verified
                else "Account is disabled."
            )

        # Success: clear lockout counters.
        if user.failed_login_count or user.locked_until:
            user.failed_login_count = 0
            user.locked_until = None
            await self.users.add(user)

        await self.audit.log(action="login", user_id=user.id, ip_address=ip)
        return await self._result(user, ip=ip, user_agent=user_agent)

    async def refresh(self, *, refresh_token: str) -> TokenPair:
        session, new_raw = await self.sessions.rotate(refresh_token)
        user = await self.users.get(session.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User no longer active.")
        return self._issue_tokens(user, session, new_raw)

    async def logout(self, *, user: User, session_id: uuid.UUID, ip: str = "") -> None:
        await self.sessions.revoke(session_id, user.id)
        await self.audit.log(action="logout", user_id=user.id, ip_address=ip)

    async def request_password_reset(self, *, email: str) -> str | None:
        """Return a signed reset token if the email exists, else None.

        Callers must not reveal which emails exist (enumeration protection).
        """
        user = await self.users.get_by_email(email.lower())
        if user is None:
            return None
        settings = get_settings()
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": str(user.id),
                "type": "reset",
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(hours=1)).timestamp()),
            },
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )

    async def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        from app.core.security import decode_token

        try:
            payload = decode_token(token, expected_type="reset")
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired reset token.") from exc

        user = await self.users.get(uuid.UUID(payload["sub"]))
        if user is None:
            raise UnauthorizedError("User not found.")
        user.hashed_password = hash_password(new_password)
        user.failed_login_count = 0
        user.locked_until = None
        await self.users.add(user)
        # A password change invalidates every existing session.
        await self.sessions.revoke_all(user.id)
        await self.audit.log(action="password_change", user_id=user.id)
