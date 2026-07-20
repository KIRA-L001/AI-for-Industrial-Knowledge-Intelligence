"""Project ORM model (organization-scoped)."""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base, OrgScopedMixin, TimestampMixin, UUIDMixin
from app.models.enums import ProjectStatus

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Project(UUIDMixin, OrgScopedMixin, TimestampMixin, Base):
    """A unit of work grouping documents and analysis."""

    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ProjectStatus.PLANNING.value
    )
    # Assigned engineer user-ids (strings). ponytail: JSON list, not a join
    # table — move to project_members when per-member roles/dates matter.
    member_ids: Mapped[list] = mapped_column(JsonType, nullable=False, default=list)
