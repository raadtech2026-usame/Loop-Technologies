"""Phase 4 tests: appointments, follow-ups, reminder lifecycle, and tenant isolation."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reminders.models import Reminder
from app.tests.test_auth_and_tenancy import _register_org


async def test_appointment_create_reschedule_cancel_and_reminders(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org_a = await _register_org(client, email="appt_a@clinic.so", org_name="Appt Clinic A")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}

    p_resp = await client.post(
        "/api/v1/patients",
        json={"first_name": "Hassan", "last_name": "Omar", "phone_number": "+252615223344"},
        headers=headers_a,
    )
    patient_id = p_resp.json()["id"]

    future_dt = (datetime.now(UTC) + timedelta(days=3)).replace(microsecond=0)
    appt_resp = await client.post(
        "/api/v1/appointments",
        json={
            "patient_id": patient_id,
            "appointment_type": "dental_checkup",
            "scheduled_at": future_dt.isoformat(),
            "duration_minutes": 45,
            "clinic_location": "Room 3",
            "reminder_intervals_hours": [24, 2],
        },
        headers=headers_a,
    )
    assert appt_resp.status_code == 201, appt_resp.text
    appt = appt_resp.json()
    appt_id = appt["id"]

    # Confirm 3 durable reminders created (confirmation + 24h + 2h)
    rems = (
        (await db_session.execute(select(Reminder).where(Reminder.appointment_id == UUID(appt_id))))
        .scalars()
        .all()
    )
    assert len(rems) == 3
    assert all(r.status == "pending" for r in rems)

    # Calendar endpoint
    cal_resp = await client.get(
        "/api/v1/appointments/calendar",
        params={
            "start_at": (future_dt - timedelta(days=1)).isoformat(),
            "end_at": (future_dt + timedelta(days=1)).isoformat(),
        },
        headers=headers_a,
    )
    assert cal_resp.status_code == 200
    assert len(cal_resp.json()) == 1

    # Reschedule appointment -> old reminders cancelled, new appointment & reminders created
    new_dt = future_dt + timedelta(days=2)
    resched_resp = await client.post(
        f"/api/v1/appointments/{appt_id}/reschedule",
        json={"new_scheduled_at": new_dt.isoformat(), "notes": "Moved to Thursday"},
        headers=headers_a,
    )
    assert resched_resp.status_code == 200
    new_appt = resched_resp.json()
    assert new_appt["rescheduled_from_id"] == appt_id

    old_rems = (
        (await db_session.execute(select(Reminder).where(Reminder.appointment_id == UUID(appt_id))))
        .scalars()
        .all()
    )
    assert all(r.status == "cancelled" for r in old_rems)

    new_rems = (
        (
            await db_session.execute(
                select(Reminder).where(Reminder.appointment_id == UUID(new_appt["id"]))
            )
        )
        .scalars()
        .all()
    )
    assert len(new_rems) == 3  # rescheduling notice + 24h + 2h

    # Cancel new appointment -> future reminders cancelled, cancellation notice queued
    cancel_resp = await client.post(
        f"/api/v1/appointments/{new_appt['id']}/cancel",
        json={"reason": "Patient requested cancellation"},
        headers=headers_a,
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    post_cancel_rems = (
        (
            await db_session.execute(
                select(Reminder).where(Reminder.appointment_id == UUID(new_appt["id"]))
            )
        )
        .scalars()
        .all()
    )
    pending_types = [r.reminder_type for r in post_cancel_rems if r.status == "pending"]
    assert pending_types == ["appointment_cancellation"]


async def test_followups_and_cross_tenant_appointment_isolation(client: AsyncClient) -> None:
    org_a = await _register_org(client, email="fu_a@clinic.so", org_name="FU Clinic A")
    org_b = await _register_org(client, email="fu_b@clinic.so", org_name="FU Clinic B")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}

    p_a = (
        await client.post(
            "/api/v1/patients",
            json={"first_name": "Maryan", "last_name": "Ali", "phone_number": "+252615889900"},
            headers=headers_a,
        )
    ).json()

    # Org B cannot schedule an appointment or follow-up for Org A's patient
    bad_appt = await client.post(
        "/api/v1/appointments",
        json={
            "patient_id": p_a["id"],
            "scheduled_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        },
        headers=headers_b,
    )
    assert bad_appt.status_code == 404

    fu_resp = await client.post(
        "/api/v1/follow-ups",
        json={
            "patient_id": p_a["id"],
            "reason": "Post-extraction check",
            "due_at": (datetime.now(UTC) + timedelta(days=5)).isoformat(),
        },
        headers=headers_a,
    )
    assert fu_resp.status_code == 201
    fu_id = fu_resp.json()["id"]

    # Org B cannot view or update Org A's follow-up
    assert (
        await client.patch(
            f"/api/v1/follow-ups/{fu_id}",
            json={"status": "completed"},
            headers=headers_b,
        )
    ).status_code == 404

    # Org A completes follow-up
    done_resp = await client.patch(
        f"/api/v1/follow-ups/{fu_id}",
        json={"status": "completed"},
        headers=headers_a,
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["status"] == "completed"
    assert done_resp.json()["completed_at"] is not None
