"""Org settings endpoints: sectioned view/update/reset + system info.

Viewing requires `settings.view`; editing a section requires that section's
mapped permission (`EDIT_PERMISSION` — e.g. AI/knowledge need `ai.configure`).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, get_org_repository, get_rbac_service, require_permission
from app.core.errors import ForbiddenError
from app.models.user import User
from app.repositories.organization import OrganizationRepository
from app.services.rbac import RbacService
from app.services.settings import DEFAULTS, EDIT_PERMISSION, SettingsService

router = APIRouter(prefix="/settings", tags=["settings"])

CanView = Annotated[User, Depends(require_permission("settings.view"))]
OrgRepo = Annotated[OrganizationRepository, Depends(get_org_repository)]
Rbac = Annotated[RbacService, Depends(get_rbac_service)]


def _service(orgs: OrganizationRepository) -> SettingsService:
    return SettingsService(orgs)


@router.get("")
async def get_settings(user: CanView, orgs: OrgRepo) -> dict[str, Any]:
    """All sections (defaults merged with stored overrides) + edit permissions map."""
    data = await _service(orgs).get_all(user.organization_id)
    return {**data, "edit_permissions": EDIT_PERMISSION}


@router.put("/{section}")
async def update_settings_section(
    section: str, values: dict[str, Any], user: CanView, orgs: OrgRepo, rbac: Rbac
) -> dict[str, Any]:
    await _require_section_edit(section, user, rbac)
    return await _service(orgs).update_section(user.organization_id, section, values)


@router.delete("/{section}")
async def reset_settings_section(
    section: str, user: CanView, orgs: OrgRepo, rbac: Rbac
) -> dict[str, Any]:
    await _require_section_edit(section, user, rbac)
    return await _service(orgs).reset_section(user.organization_id, section)


async def _require_section_edit(section: str, user: User, rbac: RbacService) -> None:
    needed = EDIT_PERMISSION.get(section, "settings.edit")
    if needed not in await rbac.effective_permissions(user):
        raise ForbiddenError(f"Missing required permission '{needed}'.")


@router.get("/system")
async def system_info(user: CanView, db: DbSession) -> dict[str, Any]:
    """Version, environment, DB status, and coarse usage counts."""
    from sqlalchemy import func, select

    from app import __version__
    from app.ai.evaluators import recent_metrics
    from app.core.config import get_settings as app_settings
    from app.models.document import Document
    from app.models.equipment import Equipment
    from app.models.knowledge import Chunk, Entity
    from app.models.maintenance import WorkOrder

    cfg = app_settings()

    async def _count(model: type) -> int:
        r = await db.execute(
            select(func.count()).select_from(model).where(
                model.organization_id == user.organization_id  # type: ignore[attr-defined]
            )
        )
        return int(r.scalar_one())

    storage = await db.execute(
        select(func.coalesce(func.sum(Document.size_bytes), 0)).where(
            Document.organization_id == user.organization_id
        )
    )
    try:
        await db.execute(select(1))
        db_status = "healthy"
    except Exception:  # pragma: no cover
        db_status = "unreachable"

    return {
        "version": __version__,
        "environment": cfg.kira_env,
        "database": db_status,
        "storage_bytes": int(storage.scalar_one()),
        "ai_queries_since_restart": len(recent_metrics(limit=1000)),
        "counts": {
            "documents": await _count(Document),
            "equipment": await _count(Equipment),
            "work_orders": await _count(WorkOrder),
            "entities": await _count(Entity),
            "chunks": await _count(Chunk),
        },
        "sections_available": list(DEFAULTS),
    }
