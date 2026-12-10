"""Central import registry of all SQLAlchemy models for Alembic discovery."""

from app.core.database import Base
from app.modules.appointments.models import Appointment
from app.modules.audit.models import AuditLog
from app.modules.followups.models import FollowUp
from app.modules.medications.models import Medication, MedicationSchedule
from app.modules.notifications.models import (
    Notification,
    NotificationAttempt,
    NotificationTemplate,
    OutboxEvent,
)
from app.modules.organizations.models import (
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)
from app.modules.patients.models import Patient, PatientConsent
from app.modules.privacy.models import PublicPrivacyRequest
from app.modules.reminders.models import Reminder
from app.modules.sms.models import SMSIntegration
from app.modules.subscriptions.models import OrganizationSubscription, SubscriptionPlan
from app.modules.users.models import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserSession,
)
from app.modules.whatsapp.models import WhatsAppIntegration, WhatsAppWebhookEvent
from app.modules.workspace.models import WorkspaceRecord, WorkspaceWorkItem

__all__ = [
    "Base",
    "Organization",
    "OrganizationMembership",
    "OrganizationInvitation",
    "User",
    "UserSession",
    "PasswordResetToken",
    "EmailVerificationToken",
    "Patient",
    "PatientConsent",
    "PublicPrivacyRequest",
    "Appointment",
    "FollowUp",
    "Medication",
    "MedicationSchedule",
    "Reminder",
    "NotificationTemplate",
    "Notification",
    "NotificationAttempt",
    "OutboxEvent",
    "WhatsAppIntegration",
    "WhatsAppWebhookEvent",
    "WorkspaceRecord",
    "WorkspaceWorkItem",
    "SMSIntegration",
    "SubscriptionPlan",
    "OrganizationSubscription",
    "AuditLog",
]
