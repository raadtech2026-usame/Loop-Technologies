"""Generic records and work items that can be configured for any industry."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import (
    Base,
    SoftDeleteMixin,
    TenantScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from app.core.types import JSONType, UTCDateTime, UUIDType


class WorkspaceRecord(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, SoftDeleteMixin):
    """A tenant-defined contact, service, asset, or other business record."""

    __tablename__ = "workspace_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_workspace_records_org_id_id"),
        Index("ix_workspace_records_org_type", "organization_id", "record_type"),
        Index("ix_workspace_records_org_name", "organization_id", "display_name"),
    )

    record_type: Mapped[str] = mapped_column(String(50), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    attributes: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class WorkspaceWorkItem(Base, UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, SoftDeleteMixin):
    """A schedulable or trackable unit of work with tenant-defined metadata."""

    __tablename__ = "workspace_work_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_workspace_work_items_org_id_id"),
        CheckConstraint("status IN ('open','in_progress','done','cancelled')", name="workspace_work_item_status_valid"),
        ForeignKeyConstraint(
            ["organization_id", "record_id"],
            ["workspace_records.organization_id", "workspace_records.id"],
            ondelete="CASCADE",
            name="fk_workspace_work_items_org_record",
        ),
        Index("ix_workspace_items_org_start", "organization_id", "starts_at"),
        Index("ix_workspace_items_org_status", "organization_id", "status"),
    )

    record_id: Mapped[UUID | None] = mapped_column(UUIDType, nullable=True, index=True)
    item_type: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    assigned_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    attributes: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
