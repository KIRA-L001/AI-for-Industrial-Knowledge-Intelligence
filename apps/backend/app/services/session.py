"""Session management: refresh-token families with rotation and revocation.

Refresh tokens are opaque random strings; only their SHA-256 hash is stored, so
a DB leak does not expose usable tokens. Access tokens (JWT) carry the session
id (`sid`) so the auth dependency can reject tokens whose session was revoked.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import UnauthorizedError
from app.core.security import generate_token, hash_token
from app.models.rbac import Session


def parse_user_agent(ua: str) -> tuple[str, str, str]:
    """Best-effort (device, browser, os) from a User-Agent string.

    ponytail: regex heuristic, not a full UA database. Swap for `ua-parser` if
    accurate device analytics are ever needed.
    """
    browser = next(
        (b for b in ("Edg", "OPR", "Chrome", "Firefox", "Safari") if b in ua), ""
    )
    browser = {"Edg": "Edge", "OPR": "Opera"}.get(browser, browser) or "Unknown"
    os_name = next(
        (
            name
            for token, name in (
                ("Windows", "Windows"), ("Mac OS", "macOS"), ("Android", "Android"),
                ("iPhone", "iOS"), ("iPad", "iPadOS"), ("Linux", "Linux"),
            )
            if token in ua
        ),
        "Unknown",
    )
    device = "Mobile" if re.search(r"Mobi|Android|iPhone", ua) else "Desktop"
    return device, browser, os_name


class SessionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _ttl(self) -> timedelta:
        return timedelta(days=get_settings().refresh_token_expire_days)

    async def create(
        self, user_id: uuid.UUID, *, ip: str, user_agent: str
    ) -> tuple[Session, str]:
        raw = generate_token()
        device, browser, os_name = parse_user_agent(user_agent)
        now = datetime.now(UTC)
        row = Session(
            user_id=user_id,
            refresh_token_hash=hash_token(raw),
            device=device,
            browser=browser,
            os=os_name,
            ip_address=ip,
            last_activity=now,
            expires_at=now + self._ttl(),
        )
        self.session.add(row)
        await self.session.flush()
        return row, raw

    async def _get_by_raw(self, raw: str) -> Session | None:
        return (
            await self.session.execute(
                select(Session).where(Session.refresh_token_hash == hash_token(raw))
            )
        ).scalar_one_or_none()

    async def rotate(self, raw_refresh: str) -> tuple[Session, str]:
        row = await self._get_by_raw(raw_refresh)
        if row is None or not row.is_active:
            raise UnauthorizedError("Invalid or expired refresh token.")
        new_raw = generate_token()
        row.refresh_token_hash = hash_token(new_raw)
        row.last_activity = datetime.now(UTC)
        return row, new_raw

    async def get_active(self, session_id: uuid.UUID) -> Session | None:
        row = await self.session.get(Session, session_id)
        return row if row is not None and row.is_active else None

    async def list_active(self, user_id: uuid.UUID) -> Sequence[Session]:
        rows = (
            await self.session.execute(
                select(Session)
                .where(Session.user_id == user_id, Session.revoked_at.is_(None))
                .order_by(Session.last_activity.desc())
            )
        ).scalars().all()
        return [r for r in rows if r.is_active]

    async def revoke(self, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        row = await self.session.get(Session, session_id)
        if row is None or row.user_id != user_id or row.revoked_at is not None:
            return False
        row.revoked_at = datetime.now(UTC)
        return True

    async def revoke_all(
        self, user_id: uuid.UUID, *, except_id: uuid.UUID | None = None
    ) -> int:
        rows = (
            await self.session.execute(
                select(Session).where(
                    Session.user_id == user_id, Session.revoked_at.is_(None)
                )
            )
        ).scalars().all()
        now = datetime.now(UTC)
        count = 0
        for row in rows:
            if except_id is not None and row.id == except_id:
                continue
            row.revoked_at = now
            count += 1
        return count
