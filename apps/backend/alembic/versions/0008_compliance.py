"""compliance module: compliance_rules, violations, violation_events

Revision ID: 0008_compliance
Revises: 0007_maintenance
Create Date: 2026-07-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0008_compliance"
down_revision: str | None = "0007_maintenance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "compliance_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("standard", sa.String(length=64), nullable=False, server_default="Internal SOP"),
        sa.Column("condition", sa.String(length=48), nullable=False, server_default="equipment_status"),
        sa.Column("params", _JSON, nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="warning"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_compliance_rules_organization_id", "compliance_rules", ["organization_id"])
    op.create_index("ix_compliance_rules_code", "compliance_rules", ["code"])

    op.create_table(
        "violations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="warning"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="detected"),
        sa.Column("standard", sa.String(length=64), nullable=False, server_default="Internal SOP"),
        sa.Column("rule_id", UUID(as_uuid=True), nullable=True),
        sa.Column("equipment_id", UUID(as_uuid=True), nullable=True),
        sa.Column("subject_ref", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("assigned_to", UUID(as_uuid=True), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.Column("evidence", _JSON, nullable=False),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["compliance_rules.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["equipment_id"], ["equipment.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_violations_organization_id", "violations", ["organization_id"])
    op.create_index("ix_violations_code", "violations", ["code"])
    op.create_index("ix_violations_severity", "violations", ["severity"])
    op.create_index("ix_violations_status", "violations", ["status"])
    op.create_index("ix_violations_rule_id", "violations", ["rule_id"])
    op.create_index("ix_violations_equipment_id", "violations", ["equipment_id"])
    op.create_index("ix_violations_subject_ref", "violations", ["subject_ref"])
    op.create_index("ix_violations_assigned_to", "violations", ["assigned_to"])

    op.create_table(
        "violation_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("violation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("from_status", sa.String(length=16), nullable=True),
        sa.Column("to_status", sa.String(length=16), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("actor_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["violation_id"], ["violations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_violation_events_violation_id", "violation_events", ["violation_id"])
    op.create_index("ix_violation_events_created_at", "violation_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("violation_events")
    op.drop_table("violations")
    op.drop_table("compliance_rules")
