"""grant lead settings/user/session/audit permissions

Revision ID: 0012_lead_settings_perms
Revises: 0011_doc_visibility
Create Date: 2026-07-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_lead_settings_perms"
down_revision: str | None = "0011_doc_visibility"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Permissions newly granted to the built-in Lead Engineer role.
NEW_PERMISSIONS = [
    "settings.view",
    "users.read",
    "users.update",
    "sessions.manage",
    "audit.view",
]


def upgrade() -> None:
    bind = op.get_bind()
    # Resolve permission slugs → ids.
    perm_rows = bind.execute(
        sa.text("SELECT id, slug FROM permissions WHERE slug = ANY(:slugs)"),
        {"slugs": NEW_PERMISSIONS},
    ).fetchall()
    if not perm_rows:
        return
    perm_ids = {slug: pid for pid, slug in perm_rows}

    # Find existing lead_engineer system roles.
    role_rows = bind.execute(
        sa.text("SELECT id FROM roles WHERE slug = 'lead_engineer' AND is_system = TRUE")
    ).fetchall()
    if not role_rows:
        return

    role_ids = [r[0] for r in role_rows]
    placeholders = ", ".join(f"'{rid}'" for rid in role_ids)
    existing = {
        row[0]
        for row in bind.execute(
            sa.text(
                f"SELECT permission_id FROM role_permissions "
                f"WHERE role_id IN ({placeholders})"
            )
        ).fetchall()
    }

    to_insert = [
        (pid, rid)
        for slug, pid in perm_ids.items()
        if pid not in existing
        for rid in role_ids
    ]
    if to_insert:
        bind.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_id) "
                "VALUES (:role_id, :permission_id)"
            ),
            [{"role_id": rid, "permission_id": pid} for pid, rid in to_insert],
        )


def downgrade() -> None:
    bind = op.get_bind()
    perm_rows = bind.execute(
        sa.text("SELECT id, slug FROM permissions WHERE slug = ANY(:slugs)"),
        {"slugs": NEW_PERMISSIONS},
    ).fetchall()
    if not perm_rows:
        return
    perm_ids = [pid for pid, _ in perm_rows]
    placeholders = ", ".join(f"'{pid}'" for pid in perm_ids)
    bind.execute(
        sa.text(
            f"DELETE FROM role_permissions "
            f"WHERE role_id IN (SELECT id FROM roles WHERE slug = 'lead_engineer') "
            f"AND permission_id IN ({placeholders})"
        )
    )
