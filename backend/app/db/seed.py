"""Idempotent RBAC permissions and system role seeder."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import PERMISSIONS, SYSTEM_ROLES
from app.models.rbac import Permission, Role, RolePermission


def seed_rbac(db: Session) -> None:
    """Ensure all canonical permissions and system roles exist and stay synchronized."""
    existing_perms = {
        perm.code: perm
        for perm in db.scalars(select(Permission)).all()
    }
    for spec in PERMISSIONS:
        perm = existing_perms.get(spec.code)
        if perm is None:
            perm = Permission(
                code=spec.code,
                name=spec.name,
                category=spec.category,
                description=spec.description,
            )
            db.add(perm)
            db.flush()
            existing_perms[spec.code] = perm
        else:
            perm.name = spec.name
            perm.category = spec.category
            perm.description = spec.description

    existing_roles = {
        role.slug: role
        for role in db.scalars(select(Role).where(Role.organization_id.is_(None))).all()
    }
    for role_spec in SYSTEM_ROLES:
        role = existing_roles.get(role_spec.slug)
        if role is None:
            role = Role(
                organization_id=None,
                slug=role_spec.slug,
                name=role_spec.name,
                description=role_spec.description,
                is_system=role_spec.is_system,
            )
            db.add(role)
            db.flush()
            existing_roles[role_spec.slug] = role
        else:
            role.name = role_spec.name
            role.description = role_spec.description
            role.is_system = role_spec.is_system

        current_perm_ids = {
            rp.permission_id
            for rp in db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()
        }
        desired_perm_ids = {existing_perms[code].id for code in role_spec.permissions}

        for missing_perm_id in desired_perm_ids - current_perm_ids:
            db.add(RolePermission(role_id=role.id, permission_id=missing_perm_id))

    db.commit()
