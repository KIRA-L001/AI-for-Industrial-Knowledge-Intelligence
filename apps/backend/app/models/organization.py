"""Organization (tenant root) ORM model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.user import User

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Organization(UUIDMixin, TimestampMixin, Base):
    """Top-level tenant. All other entities are scoped under an organization."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    # Sectioned settings bag ({"ai": {...}, "notifications": {...}, ...}).
    # Defaults live in services/settings.py; only overrides are stored here.
    settings: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)

    users: Mapped[list[User]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )
