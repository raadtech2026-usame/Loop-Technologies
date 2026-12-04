"""Tenant execution context resolved strictly from authenticated user memberships."""

from dataclasses import dataclass
from uuid import UUID

from app.core.permissions import Permission, Role, has_permission


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Immutable tenant context carried across API requests and service calls."""

    user_id: UUID
    organization_id: UUID
    membership_id: UUID
    role: Role
    is_superadmin: bool = False
    request_id: str | None = None

    def can(self, permission: Permission) -> bool:
        """Check whether the current tenant actor holds the requested permission."""
        return has_permission(self.role, permission, is_superadmin=self.is_superadmin)
