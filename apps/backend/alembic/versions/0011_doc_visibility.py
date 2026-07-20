"""document visibility + uploaded_by

Revision ID: 0011_doc_visibility
Revises: 0010_project_members
Create Date: 2026-07-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0011_doc_visibility"
down_revision: str | None = "0010_project_members"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("visibility", sa.String(16), nullable=False, server_default="public"),
    )
    op.add_column("documents", sa.Column("uploaded_by", UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_documents_uploaded_by", "documents", "users", ["uploaded_by"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_documents_uploaded_by", "documents", ["uploaded_by"])


def downgrade() -> None:
    op.drop_index("ix_documents_uploaded_by", table_name="documents")
    op.drop_constraint("fk_documents_uploaded_by", "documents", type_="foreignkey")
    op.drop_column("documents", "uploaded_by")
    op.drop_column("documents", "visibility")
