"""Database seed utility for subscription plans and optional development demo clinic."""

import asyncio
import os
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.core.database import get_async_session_factory
from app.core.permissions import Role
from app.core.security import hash_password
from app.modules.appointments.models import Appointment
from app.modules.medications.models import MedicationSchedule
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.patients.models import Patient
from app.modules.subscriptions.models import OrganizationSubscription
from app.modules.subscriptions.service import ensure_default_plans
from app.modules.users.models import User


async def run_seed(*, include_demo_data: bool = False) -> None:
    session_factory = get_async_session_factory()
    async with session_factory() as db:
        plans = await ensure_default_plans(db)

        admin_email = os.getenv("SEED_SUPERADMIN_EMAIL", "superadmin@medirecall.local")
        admin_password = os.getenv("SEED_SUPERADMIN_PASSWORD", "ChangeMeSuperAdmin123!")
        existing_admin = (
            await db.execute(select(User).where(User.email == admin_email))
        ).scalar_one_or_none()
        if existing_admin is None:
            db.add(
                User(
                    email=admin_email,
                    full_name="Loop Platform Admin",
                    password_hash=hash_password(admin_password),
                    is_active=True,
                    is_email_verified=True,
                    is_superadmin=True,
                )
            )
            await db.commit()

        if not include_demo_data:
            return

        demo_slug = "demo-banadir-clinic"
        existing_org = (
            await db.execute(select(Organization).where(Organization.slug == demo_slug))
        ).scalar_one_or_none()
        if existing_org is not None:
            return

        demo_owner = User(
            email="demo@banadirclinic.local",
            full_name="Dr. Demo Hassan",
            phone="+252615000001",
            password_hash=hash_password("DemoClinic123!"),
            is_active=True,
            is_email_verified=True,
            is_superadmin=False,
        )
        demo_org = Organization(
            name="[DEMO] Banadir Family Medical Clinic",
            slug=demo_slug,
            facility_type="medical_clinic",
            timezone="Africa/Mogadishu",
            default_language="so",
            country="SO",
        )
        db.add_all([demo_owner, demo_org])
        await db.flush()

        db.add(
            OrganizationMembership(
                organization_id=demo_org.id,
                user_id=demo_owner.id,
                role=Role.ORG_OWNER.value,
                title="Medical Director",
                is_active=True,
                is_default=True,
            )
        )
        if plans:
            now = datetime.now(UTC)
            db.add(
                OrganizationSubscription(
                    organization_id=demo_org.id,
                    plan_id=plans[0].id,
                    status="trialing",
                    billing_period="monthly",
                    payment_status="pending",
                    trial_ends_at=now + timedelta(days=14),
                )
            )

        p1 = Patient(
            organization_id=demo_org.id,
            first_name="Amina",
            last_name="Warsame",
            phone_number="+252615111222",
            preferred_language="so",
            created_by_user_id=demo_owner.id,
        )
        p2 = Patient(
            organization_id=demo_org.id,
            first_name="Yusuf",
            last_name="Ibrahim",
            phone_number="+252615333444",
            preferred_language="ar",
            created_by_user_id=demo_owner.id,
        )
        db.add_all([p1, p2])
        await db.flush()

        now = datetime.now(UTC)
        db.add(
            Appointment(
                organization_id=demo_org.id,
                patient_id=p1.id,
                assigned_staff_user_id=demo_owner.id,
                created_by_user_id=demo_owner.id,
                appointment_type="Follow-up Consultation",
                status="confirmed",
                scheduled_at=now + timedelta(hours=3),
                timezone="Africa/Mogadishu",
                clinic_location="Room 2",
            )
        )
        db.add(
            MedicationSchedule(
                organization_id=demo_org.id,
                patient_id=p2.id,
                medication_name="Metformin 500mg",
                instructions="Take with meals",
                start_date=date.today(),
                end_date=date.today() + timedelta(days=14),
                reminder_times=["08:00", "20:00"],
                frequency="twice_daily",
                timezone="Africa/Mogadishu",
                status="active",
                created_by_user_id=demo_owner.id,
            )
        )
        await db.commit()


if __name__ == "__main__":
    include_demo = os.getenv("SEED_DEMO_DATA", "false").lower() == "true"
    asyncio.run(run_seed(include_demo_data=include_demo))
