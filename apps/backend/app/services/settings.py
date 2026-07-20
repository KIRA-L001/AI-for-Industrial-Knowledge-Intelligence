"""Org settings service: sectioned defaults + JSON overrides on Organization.

Settings are a per-section dict merged over DEFAULTS — only overrides are
stored. Unknown sections/keys are rejected (trust boundary), so the UI can
render any section generically while the backend stays authoritative.
Section edit rights map to existing RBAC permissions — no new permission
strings needed.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import AppError, NotFoundError
from app.models.organization import Organization
from app.repositories.organization import OrganizationRepository

# Section → default values. Adding a setting = adding a key here.
DEFAULTS: dict[str, dict[str, Any]] = {
    "organization": {
        "company_name": "",           # display override (org.name is canonical)
        "industry": "",
        "timezone": "UTC",
        "locale": "en",
        "date_format": "YYYY-MM-DD",
    },
    "ai": {
        "llm_provider": "stub",       # stub | openai | anthropic | ollama
        "llm_model": "",
        "embedding_model": "hashing",
        "temperature": 0.2,
        "rag_top_k": 6,
        "rag_min_score": 0.0,
        "memory_enabled": True,
        "confidence_warning_threshold": 0.5,
    },
    "knowledge": {
        "chunk_size": 800,
        "chunk_overlap": 120,
        "auto_process_uploads": True,
        "graph_sync_on_extract": True,
        "retention_days": 0,          # 0 = keep forever
    },
    "security": {
        "session_timeout_minutes": 30,
        "refresh_token_days": 7,
        "password_min_length": 10,
        "mfa_required": False,
        "single_session_per_user": False,
    },
    "notifications": {
        "email_enabled": False,
        "in_app_enabled": True,
        "digest_frequency": "daily",  # off | daily | weekly
        "notify_on_violation": True,
        "notify_on_wo_overdue": True,
    },
    "integrations": {
        # Each connector: {"enabled": bool, "url": str}. New connectors are
        # config keys, not code.
        "webhook": {"enabled": False, "url": ""},
        "slack": {"enabled": False, "url": ""},
        "teams": {"enabled": False, "url": ""},
        "email_smtp": {"enabled": False, "url": ""},
    },
    "appearance": {
        "theme": "dark",              # dark | light | system
        "accent_color": "#1d4ed8",
        "logo_url": "",
        "brand_name": "KIRA",
    },
}

# Section → permission required to EDIT it (view is settings.view for all).
EDIT_PERMISSION: dict[str, str] = {
    "organization": "settings.edit",
    "ai": "ai.configure",
    "knowledge": "ai.configure",
    "security": "settings.edit",
    "notifications": "settings.edit",
    "integrations": "settings.edit",
    "appearance": "settings.edit",
}


class SettingsService:
    """Read/merge/update the org settings bag."""

    def __init__(self, orgs: OrganizationRepository) -> None:
        self.orgs = orgs

    async def _org(self, organization_id: uuid.UUID) -> Organization:
        org = await self.orgs.get(organization_id)
        if org is None:
            raise NotFoundError("Organization not found.")
        return org

    async def get_all(self, organization_id: uuid.UUID) -> dict[str, Any]:
        org = await self._org(organization_id)
        stored = org.settings or {}
        return {
            "organization_name": org.name,
            "sections": {
                section: {**defaults, **stored.get(section, {})}
                for section, defaults in DEFAULTS.items()
            },
        }

    async def update_section(
        self, organization_id: uuid.UUID, section: str, values: dict[str, Any]
    ) -> dict[str, Any]:
        defaults = DEFAULTS.get(section)
        if defaults is None:
            raise AppError(f"Unknown settings section '{section}'.")
        unknown = set(values) - set(defaults)
        if unknown:
            raise AppError(f"Unknown settings keys: {sorted(unknown)}")

        org = await self._org(organization_id)
        stored = dict(org.settings or {})
        stored[section] = {**stored.get(section, {}), **values}
        org.settings = stored
        await self.orgs.add(org)
        return {**defaults, **stored[section]}

    async def reset_section(self, organization_id: uuid.UUID, section: str) -> dict[str, Any]:
        if section not in DEFAULTS:
            raise AppError(f"Unknown settings section '{section}'.")
        org = await self._org(organization_id)
        stored = dict(org.settings or {})
        stored.pop(section, None)
        org.settings = stored
        await self.orgs.add(org)
        return dict(DEFAULTS[section])
