"""Dashboard metrics and operational report schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DashboardMetricsOut(BaseModel):
    total_patients: int
    todays_appointments: int
    upcoming_appointments: int
    followups_due: int
    missed_appointments: int
    active_medication_schedules: int
    messages_sent: int
    failed_notifications: int


class ChannelStatusCount(BaseModel):
    channel: str
    status: str
    count: int


class ReportsOverviewOut(BaseModel):
    dashboard: DashboardMetricsOut
    notification_breakdown: list[ChannelStatusCount]
    appointment_status_counts: dict[str, int]


class AuditLogOut(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    ip_address: str | None
    metadata_json: dict[str, object]
    created_at: datetime
