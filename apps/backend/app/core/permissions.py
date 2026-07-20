"""Permission catalog and default role→permission mapping.

This module is the *source of truth* for the built-in permission strings and
default roles. The RBAC service seeds these into the database on startup, after
which roles/permissions are DB-backed and fully extensible at runtime (custom
roles need no code change). Kept free of DB/FastAPI imports so it is unit-testable.

Permission naming convention: "<resource>.<action>".
"""

from __future__ import annotations

from app.core.security import Role as LegacyRole

# --- Full permission catalog (grouped by resource) --------------------
PERMISSIONS: dict[str, str] = {
    # User management
    "users.create": "Create users",
    "users.read": "View users",
    "users.update": "Update users",
    "users.delete": "Delete users",
    # Equipment
    "equipment.view": "View equipment",
    "equipment.create": "Create equipment",
    "equipment.update": "Update equipment",
    "equipment.delete": "Delete equipment",
    # Maintenance
    "maintenance.view": "View maintenance",
    "maintenance.create": "Create maintenance",
    "maintenance.approve": "Approve maintenance",
    "maintenance.delete": "Delete maintenance",
    # Documents
    "documents.view": "View documents",
    "documents.upload": "Upload documents",
    "documents.edit": "Edit documents",
    "documents.delete": "Delete documents",
    # Knowledge graph
    "graph.view": "View knowledge graph",
    "graph.edit": "Edit knowledge graph",
    "graph.export": "Export knowledge graph",
    # Compliance
    "compliance.view": "View compliance",
    "compliance.manage": "Manage compliance",
    # Analytics
    "analytics.view": "View analytics",
    "analytics.export": "Export analytics",
    # AI
    "ai.use": "Use AI features",
    "ai.configure": "Configure AI",
    "ai.admin": "Administer AI",
    # RBAC / settings
    "roles.manage": "Manage roles & permissions",
    "audit.view": "View audit logs",
    "sessions.manage": "Manage user sessions",
    "settings.view": "View settings",
    "settings.edit": "Edit settings",
}

ALL_PERMISSIONS: frozenset[str] = frozenset(PERMISSIONS)

# Convenience bundles.
_VIEW_ALL = frozenset(p for p in ALL_PERMISSIONS if p.endswith((".view", ".read")))
_ENGINEER = _VIEW_ALL | {
    "equipment.create", "equipment.update",
    "maintenance.create", "documents.upload", "documents.edit",
    "graph.edit", "graph.export", "analytics.export", "ai.use",
}
_LEAD = _ENGINEER | {
    "equipment.delete", "maintenance.approve", "maintenance.delete",
    "documents.delete", "compliance.manage", "ai.configure", "settings.edit",
    "settings.view", "users.read", "users.update", "sessions.manage", "audit.view",
}
_MANAGER = _LEAD | {
    "users.create", "users.update", "sessions.manage", "audit.view",
}

# --- Default roles: slug → (display name, permission set) -------------
DEFAULT_ROLES: dict[str, tuple[str, frozenset[str]]] = {
    "super_admin": ("Super Admin", ALL_PERMISSIONS),
    "plant_manager": ("Plant Manager", _MANAGER),
    "lead_engineer": ("Lead Engineer", _LEAD),
    "engineer": ("Engineer", _ENGINEER),
    "auditor": ("Auditor", _VIEW_ALL | {"audit.view", "analytics.export"}),
    "guest": ("Guest", frozenset({"equipment.view", "documents.view", "analytics.view"})),
}

# --- Backward-compat bridge -------------------------------------------
# Existing users carry a legacy single-role string (viewer/engineer/admin/owner).
# Until they are assigned RBAC roles, resolve their permissions from this map so
# nothing breaks. New role slug is the closest default-role equivalent.
LEGACY_ROLE_TO_SLUG: dict[str, str] = {
    LegacyRole.VIEWER.value: "guest",
    LegacyRole.ENGINEER.value: "engineer",
    LegacyRole.ADMIN.value: "plant_manager",
    LegacyRole.OWNER.value: "super_admin",
}


def legacy_permissions(legacy_role: str) -> frozenset[str]:
    """Permissions granted by a legacy `users.role` value."""
    slug = LEGACY_ROLE_TO_SLUG.get(legacy_role, "guest")
    return DEFAULT_ROLES[slug][1]
