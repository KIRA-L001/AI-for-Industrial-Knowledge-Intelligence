"""RBAC service: seeding, permission resolution, and role/permission admin.

Queries are join-heavy and single-purpose, so they live here directly on the
session rather than behind a generic repository.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import DEFAULT_ROLES, PERMISSIONS, legacy_permissions
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.models.user import User


class RbacService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- seeding -------------------------------------------------------
    async def ensure_permissions(self) -> dict[str, uuid.UUID]:
        """Insert any missing catalog permissions; return slug→id map (idempotent)."""
        existing = {
            p.slug: p.id
            for p in (await self.session.execute(select(Permission))).scalars()
        }
        for slug, desc in PERMISSIONS.items():
            if slug not in existing:
                perm = Permission(slug=slug, description=desc)
                self.session.add(perm)
                await self.session.flush()
                existing[slug] = perm.id
        return existing

    async def seed_org_roles(self, organization_id: uuid.UUID) -> dict[str, Role]:
        """Create the built-in roles for an org if absent (idempotent).

        For built-in roles that already exist, permissions are re-synced to the
        current ``DEFAULT_ROLES`` definition so catalog changes propagate to orgs
        that were seeded earlier.
        """
        perm_ids = await self.ensure_permissions()
        existing = {
            r.slug: r
            for r in (
                await self.session.execute(
                    select(Role).where(Role.organization_id == organization_id)
                )
            ).scalars()
        }
        for slug, (name, perms) in DEFAULT_ROLES.items():
            if slug not in existing:
                role = Role(
                    slug=slug,
                    name=name,
                    description=f"Built-in {name} role",
                    is_system=True,
                    organization_id=organization_id,
                )
                self.session.add(role)
                await self.session.flush()
                existing[slug] = role
            else:
                role = existing[slug]
            if role.is_system:
                await self.session.execute(
                    delete(RolePermission).where(RolePermission.role_id == role.id)
                )
                for p in perms:
                    self.session.add(
                        RolePermission(role_id=role.id, permission_id=perm_ids[p])
                    )
        return existing

    # --- resolution ----------------------------------------------------
    async def effective_permissions(self, user: User) -> set[str]:
        """All permission slugs a user holds via assigned roles.

        Falls back to the legacy `users.role` bridge when the user has no RBAC
        role assignments yet (backward compatibility).
        """
        rows = (
            await self.session.execute(
                select(Permission.slug)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .join(UserRole, UserRole.role_id == RolePermission.role_id)
                .where(UserRole.user_id == user.id)
            )
        ).scalars()
        perms = set(rows)
        if not perms:
            return set(legacy_permissions(user.role))
        return perms

    # --- admin CRUD ----------------------------------------------------
    async def list_roles(self, organization_id: uuid.UUID) -> Sequence[Role]:
        return (
            await self.session.execute(
                select(Role).where(Role.organization_id == organization_id)
            )
        ).scalars().all()

    async def list_permissions(self) -> Sequence[Permission]:
        return (await self.session.execute(select(Permission))).scalars().all()

    async def _permissions_by_slug(self, slugs: list[str]) -> list[Permission]:
        found = (
            await self.session.execute(
                select(Permission).where(Permission.slug.in_(slugs))
            )
        ).scalars().all()
        missing = set(slugs) - {p.slug for p in found}
        if missing:
            raise NotFoundError(f"Unknown permissions: {sorted(missing)}")
        return list(found)

    async def create_role(
        self,
        organization_id: uuid.UUID,
        *,
        slug: str,
        name: str,
        description: str,
        permission_slugs: list[str],
    ) -> Role:
        dup = (
            await self.session.execute(
                select(Role).where(
                    Role.organization_id == organization_id, Role.slug == slug
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise ConflictError(f"Role '{slug}' already exists.")
        role = Role(
            slug=slug,
            name=name,
            description=description,
            is_system=False,
            organization_id=organization_id,
        )
        self.session.add(role)
        await self.session.flush()
        for perm in await self._permissions_by_slug(permission_slugs):
            self.session.add(RolePermission(role_id=role.id, permission_id=perm.id))
        await self.session.refresh(role)
        return role

    async def _get_role(self, organization_id: uuid.UUID, role_id: uuid.UUID) -> Role:
        role = (
            await self.session.execute(
                select(Role).where(
                    Role.id == role_id, Role.organization_id == organization_id
                )
            )
        ).scalar_one_or_none()
        if role is None:
            raise NotFoundError("Role not found.")
        return role

    async def set_role_permissions(
        self, organization_id: uuid.UUID, role_id: uuid.UUID, permission_slugs: list[str]
    ) -> Role:
        role = await self._get_role(organization_id, role_id)
        perms = await self._permissions_by_slug(permission_slugs)
        await self.session.execute(
            delete(RolePermission).where(RolePermission.role_id == role_id)
        )
        for perm in perms:
            self.session.add(RolePermission(role_id=role_id, permission_id=perm.id))
        await self.session.refresh(role)
        return role

    async def delete_role(self, organization_id: uuid.UUID, role_id: uuid.UUID) -> None:
        role = await self._get_role(organization_id, role_id)
        if role.is_system:
            raise ForbiddenError("Built-in roles cannot be deleted.")
        await self.session.delete(role)

    async def assign_role(
        self, organization_id: uuid.UUID, user_id: uuid.UUID, role_id: uuid.UUID
    ) -> None:
        await self._get_role(organization_id, role_id)  # validate ownership
        exists = (
            await self.session.execute(
                select(UserRole).where(
                    UserRole.user_id == user_id, UserRole.role_id == role_id
                )
            )
        ).scalar_one_or_none()
        if exists is None:
            self.session.add(UserRole(user_id=user_id, role_id=role_id))

    async def revoke_role(self, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(UserRole).where(
                UserRole.user_id == user_id, UserRole.role_id == role_id
            )
        )
