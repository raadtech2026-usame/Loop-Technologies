"""Public contact and data deletion requests awaiting human review."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.types import UTCDateTime


class PublicPrivacyRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A minimally scoped public contact or data deletion request."""

    __tablename__ = "public_privacy_requests"
    __table_args__ = (
        CheckConstraint(
            "request_type IN ('contact','data_deletion')",
            name="public_privacy_request_type_valid",
        ),
        CheckConstraint(
            "status IN ('pending','verifying','in_progress','completed','unable_to_complete')",
            name="public_privacy_request_status_valid",
        ),
        UniqueConstraint("confirmation_code", name="uq_public_privacy_confirmation_code"),
        UniqueConstraint("meta_subject_hash", name="uq_public_privacy_meta_subject_hash"),
        Index("ix_public_privacy_requests_status_created", "status", "created_at"),
    )

    request_type: Mapped[str] = mapped_column(String(24), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    organization_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    confirmation_code: Mapped[str] = mapped_column(String(48), nullable=False)
    tracking_key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    meta_subject_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    public_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    internal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
