"""Audit logging: append-only security event records."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rbac import AuditLog


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def log(
        self,
        *,
        action: str,
        status: str = "success",
        user_id: uuid.UUID | None = None,
        ip_address: str = "",
        device: str = "",
        meta: dict | None = None,
    ) -> None:
        self.session.add(
            AuditLog(
                created_at=datetime.now(UTC),
                action=action,
                status=status,
                user_id=user_id,
                ip_address=ip_address,
                device=device,
                meta=meta or {},
            )
        )

    async def list(
        self, *, limit: int = 50, offset: int = 0, action: str | None = None
    ) -> Sequence[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
        if action:
            stmt = stmt.where(AuditLog.action == action)
        stmt = stmt.limit(limit).offset(offset)
        return (await self.session.execute(stmt)).scalars().all()
