"""Tests for reports, dashboard metrics, subscriptions, audit logs, and platform superadmin."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User
from app.tests.test_auth_and_tenancy import _register_org


async def test_dashboard_metrics_reports_subscriptions_and_audit(client: AsyncClient) -> None:
    org = await _register_org(client, email="rep_owner@clinic.so", org_name="Report Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}

    # Public plans endpoint
    plans_resp = await client.get("/api/v1/subscriptions/plans")
    assert plans_resp.status_code == 200
    assert len(plans_resp.json()) == 3

    # Create patient & appointment
    patient = (
        await client.post(
            "/api/v1/patients",
            json={"first_name": "Nadia", "last_name": "Jama", "phone_number": "+252615222333"},
            headers=headers,
        )
    ).json()

    await client.post(
        "/api/v1/appointments",
        json={
            "patient_id": patient["id"],
            "scheduled_at": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
        },
        headers=headers,
    )

    # Dashboard metrics reflect real DB state
    dash = await client.get("/api/v1/reports/dashboard", headers=headers)
    assert dash.status_code == 200
    metrics = dash.json()
    assert metrics["total_patients"] == 1
    assert metrics["upcoming_appointments"] == 1

    overview = await client.get("/api/v1/reports/overview", headers=headers)
    assert overview.status_code == 200

    # Change subscription plan
    sub_resp = await client.post(
        "/api/v1/subscriptions/change-plan",
        json={"plan_code": "growth", "billing_period": "annual"},
        headers=headers,
    )
    assert sub_resp.status_code == 200
    assert sub_resp.json()["plan"]["code"] == "growth"
    assert sub_resp.json()["usage"]["patients_count"] == 1

    # Audit logs
    audit_resp = await client.get("/api/v1/audit-logs", headers=headers)
    assert audit_resp.status_code == 200
    assert audit_resp.json()["total"] >= 3


async def test_platform_superadmin_authorization_and_endpoints(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    org = await _register_org(client, email="regular@clinic.so", org_name="Regular Clinic")
    headers = {"Authorization": f"Bearer {org['access_token']}"}

    # Regular org owner must receive 403 on /admin endpoints
    denied = await client.get("/api/v1/admin/overview", headers=headers)
    assert denied.status_code == 403

    # Promote user to superadmin in DB and test /admin endpoints
    user_id = UUID(org["user"]["id"])
    user = (await db_session.execute(select(User).where(User.id == user_id))).scalar_one()
    user.is_superadmin = True
    await db_session.commit()

    overview = await client.get("/api/v1/admin/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total_organizations"] >= 1

    orgs = await client.get("/api/v1/admin/organizations", headers=headers)
    assert orgs.status_code == 200
    assert orgs.json()["total"] >= 1

    users = await client.get("/api/v1/admin/users", headers=headers)
    assert users.status_code == 200
    assert users.json()["total"] >= 1

    health = await client.get("/api/v1/admin/system-health", headers=headers)
    assert health.status_code == 200
    assert health.json()["database_ok"] is True
