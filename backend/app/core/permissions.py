"""Role-based access control (RBAC) roles and granular permissions."""

from enum import StrEnum


class Role(StrEnum):
    """Supported platform and organization roles."""

    PLATFORM_SUPER_ADMIN = "platform_super_admin"
    ORG_OWNER = "org_owner"
    ORG_ADMIN = "org_admin"
    DOCTOR = "doctor"
    DENTIST = "dentist"
    RECEPTIONIST = "receptionist"
    NURSE = "nurse"
    STAFF = "staff"
    MANAGER = "manager"
    OPERATOR = "operator"
    MEMBER = "member"


class Permission(StrEnum):
    """Granular permissions enforced by backend dependencies and services."""

    # Platform Administration
    PLATFORM_ADMIN = "platform:admin"

    # Organization & Staff
    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    STAFF_READ = "staff:read"
    STAFF_INVITE = "staff:invite"
    STAFF_MANAGE = "staff:manage"

    # Patients
    PATIENT_READ = "patient:read"
    PATIENT_CREATE = "patient:create"
    PATIENT_UPDATE = "patient:update"
    PATIENT_ARCHIVE = "patient:archive"

    # Appointments & Follow-ups
    APPOINTMENT_READ = "appointment:read"
    APPOINTMENT_CREATE = "appointment:create"
    APPOINTMENT_UPDATE = "appointment:update"
    APPOINTMENT_CANCEL = "appointment:cancel"

    # Medication Schedules
    MEDICATION_READ = "medication:read"
    MEDICATION_CREATE = "medication:create"
    MEDICATION_UPDATE = "medication:update"

    # Notifications & Reminders
    NOTIFICATION_READ = "notification:read"
    NOTIFICATION_SEND = "notification:send"

    # Integrations (WhatsApp & SMS)
    INTEGRATION_READ = "integration:read"
    INTEGRATION_MANAGE = "integration:manage"

    # Reports & Subscriptions & Audit
    REPORT_READ = "report:read"
    SUBSCRIPTION_READ = "subscription:read"
    SUBSCRIPTION_MANAGE = "subscription:manage"
    AUDIT_READ = "audit:read"

    # Industry-neutral workspace records and work items
    WORKSPACE_READ = "workspace:read"
    WORKSPACE_CREATE = "workspace:create"
    WORKSPACE_UPDATE = "workspace:update"


_CLINICAL_PERMISSIONS = {
    Permission.ORG_READ,
    Permission.STAFF_READ,
    Permission.PATIENT_READ,
    Permission.PATIENT_CREATE,
    Permission.PATIENT_UPDATE,
    Permission.APPOINTMENT_READ,
    Permission.APPOINTMENT_CREATE,
    Permission.APPOINTMENT_UPDATE,
    Permission.APPOINTMENT_CANCEL,
    Permission.MEDICATION_READ,
    Permission.MEDICATION_CREATE,
    Permission.MEDICATION_UPDATE,
    Permission.NOTIFICATION_READ,
    Permission.NOTIFICATION_SEND,
    Permission.REPORT_READ,
    Permission.WORKSPACE_READ,
    Permission.WORKSPACE_CREATE,
    Permission.WORKSPACE_UPDATE,
}

_FRONT_DESK_PERMISSIONS = {
    Permission.ORG_READ,
    Permission.STAFF_READ,
    Permission.PATIENT_READ,
    Permission.PATIENT_CREATE,
    Permission.PATIENT_UPDATE,
    Permission.APPOINTMENT_READ,
    Permission.APPOINTMENT_CREATE,
    Permission.APPOINTMENT_UPDATE,
    Permission.APPOINTMENT_CANCEL,
    Permission.MEDICATION_READ,
    Permission.NOTIFICATION_READ,
    Permission.NOTIFICATION_SEND,
    Permission.WORKSPACE_READ,
    Permission.WORKSPACE_CREATE,
    Permission.WORKSPACE_UPDATE,
}

_ORG_ADMIN_PERMISSIONS = {
    *_CLINICAL_PERMISSIONS,
    Permission.ORG_UPDATE,
    Permission.STAFF_INVITE,
    Permission.STAFF_MANAGE,
    Permission.PATIENT_ARCHIVE,
    Permission.INTEGRATION_READ,
    Permission.INTEGRATION_MANAGE,
    Permission.SUBSCRIPTION_READ,
    Permission.AUDIT_READ,
}

ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.PLATFORM_SUPER_ADMIN: set(Permission),
    Role.ORG_OWNER: {
        *_ORG_ADMIN_PERMISSIONS,
        Permission.SUBSCRIPTION_MANAGE,
    },
    Role.ORG_ADMIN: _ORG_ADMIN_PERMISSIONS,
    Role.DOCTOR: _CLINICAL_PERMISSIONS,
    Role.DENTIST: _CLINICAL_PERMISSIONS,
    Role.NURSE: _CLINICAL_PERMISSIONS,
    Role.RECEPTIONIST: _FRONT_DESK_PERMISSIONS,
    Role.STAFF: {
        Permission.ORG_READ,
        Permission.WORKSPACE_READ,
        Permission.WORKSPACE_CREATE,
        Permission.WORKSPACE_UPDATE,
        Permission.PATIENT_READ,
        Permission.APPOINTMENT_READ,
        Permission.MEDICATION_READ,
        Permission.NOTIFICATION_READ,
    },
    Role.MANAGER: {
        Permission.ORG_READ,
        Permission.ORG_UPDATE,
        Permission.STAFF_READ,
        Permission.STAFF_INVITE,
        Permission.STAFF_MANAGE,
        Permission.WORKSPACE_READ,
        Permission.WORKSPACE_CREATE,
        Permission.WORKSPACE_UPDATE,
        Permission.NOTIFICATION_READ,
        Permission.NOTIFICATION_SEND,
        Permission.REPORT_READ,
        Permission.SUBSCRIPTION_READ,
        Permission.AUDIT_READ,
        Permission.SUBSCRIPTION_MANAGE,
    },
    Role.OPERATOR: {
        Permission.ORG_READ,
        Permission.STAFF_READ,
        Permission.WORKSPACE_READ,
        Permission.WORKSPACE_CREATE,
        Permission.WORKSPACE_UPDATE,
        Permission.NOTIFICATION_READ,
        Permission.REPORT_READ,
    },
    Role.MEMBER: {
        Permission.ORG_READ,
        Permission.WORKSPACE_READ,
    },
}


def has_permission(role: Role | str, permission: Permission, is_superadmin: bool = False) -> bool:
    """Check whether a role (or platform superadmin) grants a permission."""
    if is_superadmin:
        return True
    try:
        resolved_role = Role(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(resolved_role, set())
