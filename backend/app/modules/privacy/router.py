"""Public contact, deletion request, and Meta deletion callback endpoints."""

import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime
from urllib.parse import parse_qs
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import require_superadmin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError, UnauthorizedError, ValidationAppError
from app.core.rate_limit import limiter
from app.modules.privacy.models import PublicPrivacyRequest
from app.modules.privacy.schemas import (
    AdminPrivacyRequestOut,
    AdminPrivacyRequestUpdate,
    PrivacyRequestStatus,
    PrivacyRequestType,
    PublicPrivacyRequestCreate,
    PublicPrivacyRequestCreated,
    PublicPrivacyRequestStatusOut,
    PublicPrivacyRequestStatusQuery,
)
from app.modules.users.models import User

router = APIRouter(prefix="/privacy", tags=["Privacy and Data Requests"])
admin_router = APIRouter(prefix="/admin/privacy-requests", tags=["Platform Privacy Requests"])


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _decode_meta_signed_request(value: str, app_secret: str) -> dict[str, object]:
    try:
        encoded_signature, encoded_payload = value.split(".", 1)
        signature = base64.urlsafe_b64decode(encoded_signature + "=" * (-len(encoded_signature) % 4))
        payload_bytes = base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4))
        payload = json.loads(payload_bytes)
    except (ValueError, TypeError, json.JSONDecodeError):
        raise UnauthorizedError("Invalid Meta deletion request", code="invalid_meta_signed_request") from None

    expected = hmac.new(app_secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise UnauthorizedError("Invalid Meta deletion request", code="invalid_meta_signed_request")
    if not isinstance(payload, dict) or payload.get("algorithm") != "HMAC-SHA256":
        raise UnauthorizedError("Invalid Meta deletion request", code="invalid_meta_signed_request")
    if not isinstance(payload.get("user_id"), (str, int)):
        raise UnauthorizedError("Invalid Meta deletion request", code="invalid_meta_signed_request")
    return payload


def _public_status_url(request_id: UUID, confirmation_code: str, tracking_key: str) -> str:
    base = get_settings().frontend_url.rstrip("/")
    return (
        f"{base}/data-deletion#request_id={request_id}"
        f"&confirmation_code={confirmation_code}&tracking_key={tracking_key}"
    )


@router.post(
    "/requests",
    response_model=PublicPrivacyRequestCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a public contact or data deletion request",
)
@limiter.limit("5/hour")
async def create_public_request(
    request: Request,
    payload: PublicPrivacyRequestCreate,
    db: AsyncSession = Depends(get_db),
) -> PublicPrivacyRequestCreated:
    # One high-entropy code serves as the reference and status credential. Only its
    # SHA-256 digest is used to authorize status checks.
    tracking_key = secrets.token_urlsafe(32)
    confirmation_code = secrets.token_urlsafe(18)
    record = PublicPrivacyRequest(
        request_type=payload.request_type.value,
        full_name=payload.full_name.strip(),
        email=str(payload.email).strip().lower(),
        organization_name=payload.organization_name,
        message=payload.message if payload.request_type == PrivacyRequestType.CONTACT else None,
        confirmation_code=confirmation_code,
        tracking_key_hash=_hash_key(tracking_key),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return PublicPrivacyRequestCreated(
        request_id=record.id,
        confirmation_code=confirmation_code,
        tracking_key=tracking_key,
        status=PrivacyRequestStatus.PENDING,
        message=(
            "Your request was received for review. This confirmation does not mean data has been deleted."
        ),
    )


@router.post(
    "/requests/status",
    response_model=PublicPrivacyRequestStatusOut,
    summary="Check a request using its private tracking code",
)
@limiter.limit("20/hour")
async def read_public_request_status(
    request: Request,
    payload: PublicPrivacyRequestStatusQuery,
    db: AsyncSession = Depends(get_db),
) -> PublicPrivacyRequestStatusOut:
    row = (
        await db.execute(
            select(PublicPrivacyRequest).where(
                PublicPrivacyRequest.id == payload.request_id,
                PublicPrivacyRequest.confirmation_code == payload.confirmation_code,
            )
        )
    ).scalar_one_or_none()
    if row is None or not hmac.compare_digest(row.tracking_key_hash, _hash_key(payload.tracking_key)):
        raise NotFoundError("Request status not found")
    return PublicPrivacyRequestStatusOut(
        request_id=row.id,
        confirmation_code=row.confirmation_code,
        request_type=PrivacyRequestType(row.request_type),
        status=PrivacyRequestStatus(row.status),
        public_note=row.public_note,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post(
    "/meta-data-deletion",
    summary="Meta Facebook Login data deletion request callback",
)
@limiter.limit("60/minute")
async def meta_data_deletion_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    settings = get_settings()
    if not settings.meta_app_secret:
        raise ValidationAppError("Meta data deletion callback is not configured")
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
        raise ValidationAppError("Invalid Meta deletion request")
    raw_body = await request.body()
    if len(raw_body) > 16_384:
        raise ValidationAppError("Invalid Meta deletion request")
    try:
        encoded_form = raw_body.decode("utf-8")
    except UnicodeDecodeError:
        raise ValidationAppError("Invalid Meta deletion request") from None
    form = parse_qs(encoded_form, strict_parsing=False)
    signed_request = form.get("signed_request", [""])[0]
    if not signed_request:
        raise UnauthorizedError("Invalid Meta deletion request", code="invalid_meta_signed_request")
    signed_payload = _decode_meta_signed_request(signed_request, settings.meta_app_secret)
    subject_hash = _hash_key(f"{settings.meta_app_id}:{signed_payload['user_id']}")
    tracking_key = base64.urlsafe_b64encode(
        hmac.new(
            settings.meta_app_secret.encode("utf-8"),
            subject_hash.encode("ascii"),
            hashlib.sha256,
        ).digest()
    ).decode("ascii").rstrip("=")
    row = (
        await db.execute(
            select(PublicPrivacyRequest).where(PublicPrivacyRequest.meta_subject_hash == subject_hash)
        )
    ).scalar_one_or_none()
    if row is None:
        row = PublicPrivacyRequest(
            request_type=PrivacyRequestType.DATA_DELETION.value,
            status=PrivacyRequestStatus.PENDING.value,
            confirmation_code=secrets.token_urlsafe(18),
            tracking_key_hash=_hash_key(tracking_key),
            meta_subject_hash=subject_hash,
            public_note="Meta sent a deletion request. The request is queued for identity and data review.",
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
    return {
        "url": _public_status_url(row.id, row.confirmation_code, tracking_key),
        "confirmation_code": row.confirmation_code,
    }


@admin_router.get("", response_model=list[AdminPrivacyRequestOut], summary="List public privacy requests")
async def list_privacy_requests(
    status_filter: PrivacyRequestStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> list[AdminPrivacyRequestOut]:
    statement = select(PublicPrivacyRequest).order_by(PublicPrivacyRequest.created_at.asc()).limit(limit)
    if status_filter:
        statement = statement.where(PublicPrivacyRequest.status == status_filter.value)
    rows = (await db.execute(statement)).scalars().all()
    return [AdminPrivacyRequestOut(
        request_id=row.id,
        request_type=PrivacyRequestType(row.request_type),
        full_name=row.full_name,
        email=row.email,
        organization_name=row.organization_name,
        message=row.message,
        status=PrivacyRequestStatus(row.status),
        public_note=row.public_note,
        internal_note=row.internal_note,
        created_at=row.created_at,
        updated_at=row.updated_at,
        verified_at=row.verified_at,
        completed_at=row.completed_at,
    ) for row in rows]


@admin_router.patch("/{request_id}", response_model=AdminPrivacyRequestOut, summary="Update a privacy request")
async def update_privacy_request(
    request_id: UUID,
    payload: AdminPrivacyRequestUpdate,
    _admin: User = Depends(require_superadmin),
    db: AsyncSession = Depends(get_db),
) -> AdminPrivacyRequestOut:
    row = (await db.execute(
        select(PublicPrivacyRequest).where(PublicPrivacyRequest.id == request_id)
    )).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Privacy request not found")
    row.status = payload.status.value
    row.public_note = payload.public_note
    row.internal_note = payload.internal_note
    now = datetime.now(UTC)
    if payload.status in {PrivacyRequestStatus.IN_PROGRESS, PrivacyRequestStatus.COMPLETED} and row.verified_at is None:
        row.verified_at = now
    if payload.status in {PrivacyRequestStatus.COMPLETED, PrivacyRequestStatus.UNABLE_TO_COMPLETE}:
        row.completed_at = now
    else:
        row.completed_at = None
    await db.commit()
    await db.refresh(row)
    return AdminPrivacyRequestOut(
        request_id=row.id,
        request_type=PrivacyRequestType(row.request_type),
        full_name=row.full_name,
        email=row.email,
        organization_name=row.organization_name,
        message=row.message,
        status=PrivacyRequestStatus(row.status),
        public_note=row.public_note,
        internal_note=row.internal_note,
        created_at=row.created_at,
        updated_at=row.updated_at,
        verified_at=row.verified_at,
        completed_at=row.completed_at,
    )
