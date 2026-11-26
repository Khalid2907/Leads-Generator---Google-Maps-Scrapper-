"""Role-Based Access Control (RBAC) roles, permissions and policy checks.

Matches the role matrix in ``docs/ARCHITECTURE.md`` §6:
* ``viewer``  — read
* ``member``  — read + edit assigned/own leads, notes, run exports
* ``manager`` — + run searches/enrichment, bulk ops, assign
* ``admin``   — + members, providers, templates, settings
* ``owner``   — + billing, delete workspace, transfer ownership
"""

from __future__ import annotations

from enum import StrEnum

from app.core.errors import ForbiddenError


class WorkspaceRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    MEMBER = "member"
    VIEWER = "viewer"


class Permission(StrEnum):
    # Read access
    WORKSPACE_READ = "workspace:read"
    LEADS_READ = "leads:read"
    ANALYTICS_READ = "analytics:read"

    # Member actions
    LEADS_EDIT_OWN = "leads:edit_own"
    NOTES_WRITE = "notes:write"
    EXPORTS_RUN = "exports:run"
    VIEWS_WRITE = "views:write"

    # Manager actions
    SEARCH_RUN = "search:run"
    ENRICHMENT_RUN = "enrichment:run"
    LEADS_BULK = "leads:bulk"
    LEADS_ASSIGN = "leads:assign"
    PROJECTS_WRITE = "projects:write"
    TAGS_WRITE = "tags:write"

    # Admin actions
    MEMBERS_MANAGE = "members:manage"
    PROVIDERS_MANAGE = "providers:manage"
    TEMPLATES_MANAGE = "templates:manage"
    SETTINGS_MANAGE = "settings:manage"
    AUDIT_READ = "audit:read"

    # Owner actions
    BILLING_MANAGE = "billing:manage"
    WORKSPACE_DELETE = "workspace:delete"
    OWNERSHIP_TRANSFER = "ownership:transfer"


_VIEWER_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.WORKSPACE_READ,
        Permission.LEADS_READ,
        Permission.ANALYTICS_READ,
    }
)

_MEMBER_PERMISSIONS: frozenset[Permission] = _VIEWER_PERMISSIONS | frozenset(
    {
        Permission.LEADS_EDIT_OWN,
        Permission.NOTES_WRITE,
        Permission.EXPORTS_RUN,
        Permission.VIEWS_WRITE,
    }
)

_MANAGER_PERMISSIONS: frozenset[Permission] = _MEMBER_PERMISSIONS | frozenset(
    {
        Permission.SEARCH_RUN,
        Permission.ENRICHMENT_RUN,
        Permission.LEADS_BULK,
        Permission.LEADS_ASSIGN,
        Permission.PROJECTS_WRITE,
        Permission.TAGS_WRITE,
    }
)

_ADMIN_PERMISSIONS: frozenset[Permission] = _MANAGER_PERMISSIONS | frozenset(
    {
        Permission.MEMBERS_MANAGE,
        Permission.PROVIDERS_MANAGE,
        Permission.TEMPLATES_MANAGE,
        Permission.SETTINGS_MANAGE,
        Permission.AUDIT_READ,
    }
)

_OWNER_PERMISSIONS: frozenset[Permission] = _ADMIN_PERMISSIONS | frozenset(
    {
        Permission.BILLING_MANAGE,
        Permission.WORKSPACE_DELETE,
        Permission.OWNERSHIP_TRANSFER,
    }
)

ROLE_PERMISSIONS: dict[WorkspaceRole, frozenset[Permission]] = {
    WorkspaceRole.VIEWER: _VIEWER_PERMISSIONS,
    WorkspaceRole.MEMBER: _MEMBER_PERMISSIONS,
    WorkspaceRole.MANAGER: _MANAGER_PERMISSIONS,
    WorkspaceRole.ADMIN: _ADMIN_PERMISSIONS,
    WorkspaceRole.OWNER: _OWNER_PERMISSIONS,
}

ROLE_RANK: dict[WorkspaceRole, int] = {
    WorkspaceRole.VIEWER: 10,
    WorkspaceRole.MEMBER: 20,
    WorkspaceRole.MANAGER: 30,
    WorkspaceRole.ADMIN: 40,
    WorkspaceRole.OWNER: 50,
}


def has_permission(role: WorkspaceRole | str, permission: Permission) -> bool:
    resolved = WorkspaceRole(role)
    return permission in ROLE_PERMISSIONS[resolved]


def has_minimum_role(role: WorkspaceRole | str, minimum: WorkspaceRole) -> bool:
    resolved = WorkspaceRole(role)
    return ROLE_RANK[resolved] >= ROLE_RANK[minimum]


def require_permission(role: WorkspaceRole | str, permission: Permission) -> None:
    if not has_permission(role, permission):
        raise ForbiddenError(
            f"Role '{role}' does not have required permission '{permission}'",
            details={"role": str(role), "required_permission": str(permission)},
        )


def require_minimum_role(role: WorkspaceRole | str, minimum: WorkspaceRole) -> None:
    if not has_minimum_role(role, minimum):
        raise ForbiddenError(
            f"Role '{role}' does not meet minimum required role '{minimum}'",
            details={"role": str(role), "minimum_role": str(minimum)},
        )
