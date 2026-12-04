"""Phase 5 tests: medication schedules, multiple daily times, DST timezone handling, and pause/cancel."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.medications.service import compute_utc_reminder_slots
from app.modules.reminders.models import Reminder
from app.tests.test_auth_and_tenancy import _register_org


def test_timezone_and_dst_medication_slots() -> None:
    sched_id = uuid4()
    # America/New_York springs forward on 2026-03-08 (UTC-5 -> UTC-4)
    slots = compute_utc_reminder_slots(
        schedule_id=sched_id,
        start_date=date(2026, 3, 7),
        end_date=date(2026, 3, 9),
        reminder_times=["08:00", "14:00", "20:00"],
        tz_name="America/New_York",
        window_start_utc=datetime(2026, 3, 7, 0, 0, tzinfo=UTC),
        window_end_utc=datetime(2026, 3, 10, 5, 0, tzinfo=UTC),
    )
    assert len(slots) == 9
    # On March 7 (EST, UTC-5), 08:00 local == 13:00 UTC
    assert slots[0][0] == datetime(2026, 3, 7, 13, 0, tzinfo=UTC)
    # On March 8 (EDT, UTC-4), 08:00 local == 12:00 UTC
    assert slots[3][0] == datetime(2026, 3, 8, 12, 0, tzinfo=UTC)


async def test_medication_schedule_crud_and_reminder_cancellation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org_a = await _register_org(client, email="med_a@clinic.so", org_name="Med Clinic A")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}

    patient = (
        await client.post(
            "/api/v1/patients",
            json={"first_name": "Khadija", "last_name": "Abdi", "phone_number": "+252615334455"},
            headers=headers_a,
        )
    ).json()

    today = datetime.now(UTC).date()
    sched_resp = await client.post(
        "/api/v1/medications/schedules",
        json={
            "patient_id": patient["id"],
            "medication_name": "Amoxicillin 500mg",
            "instructions": "Take after meals",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=5)).isoformat(),
            "reminder_times": ["08:00", "14:00", "20:00"],
            "frequency": "three_times_daily",
            "timezone": "Africa/Mogadishu",
        },
        headers=headers_a,
    )
    assert sched_resp.status_code == 201, sched_resp.text
    sched = sched_resp.json()
    assert sched["reminder_times"] == ["08:00", "14:00", "20:00"]

    rems = (
        (
            await db_session.execute(
                select(Reminder).where(Reminder.medication_schedule_id == UUID(sched["id"]))
            )
        )
        .scalars()
        .all()
    )
    assert len(rems) >= 3

    # Pausing schedule cancels pending reminders
    pause_resp = await client.patch(
        f"/api/v1/medications/schedules/{sched['id']}",
        json={"status": "paused"},
        headers=headers_a,
    )
    assert pause_resp.status_code == 200
    assert pause_resp.json()["status"] == "paused"

    rems_after = (
        (
            await db_session.execute(
                select(Reminder).where(Reminder.medication_schedule_id == UUID(sched["id"]))
            )
        )
        .scalars()
        .all()
    )
    assert all(r.status == "cancelled" for r in rems_after)
