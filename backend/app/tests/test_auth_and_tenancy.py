"""Phase 2 tests: authentication, sessions, invitations, RBAC, and tenant isolation."""

from typing import Any

from httpx import AsyncClient


async def _register_org(
    client: AsyncClient,
    *,
    email: str,
    org_name: str,
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Dr. Amina Hassan",
            "email": email,
            "password": password,
            "phone": "+252615000111",
            "organization_name": org_name,
            "facility_type": "medical_clinic",
            "timezone": "Africa/Mogadishu",
            "default_language": "so",
            "country": "SO",
        },
    )
    assert resp.status_code == 201, resp.text
    data: dict[str, Any] = resp.json()
    return data


async def test_register_verify_login_refresh_and_logout(client: AsyncClient) -> None:
    reg = await _register_org(
        client, email="owner@banadirclinic.so", org_name="Banadir Medical Clinic"
    )
    assert reg["active_organization_id"] is not None
    assert reg["user"]["is_email_verified"] is False
    verify_token = reg["verification_token_debug"]
    assert verify_token

    # Verify email
    verify_resp = await client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert verify_resp.status_code == 200

    # Check /me permissions
    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["is_email_verified"] is True
    assert me_resp.json()["active_role"] == "org_owner"

    # Refresh token rotation
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": reg["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    rotated = refresh_resp.json()
    assert rotated["refresh_token"] != reg["refresh_token"]

    # Reusing old refresh token fails
    replay_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": reg["refresh_token"]},
    )
    assert replay_resp.status_code == 401

    # Logout revokes current session and invalidates access token
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"revoke_all": False},
        headers={"Authorization": f"Bearer {rotated['access_token']}"},
    )
    assert logout_resp.status_code == 200

    revoked_me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {rotated['access_token']}"},
    )
    assert revoked_me.status_code == 401


async def test_password_reset_revokes_sessions(client: AsyncClient) -> None:
    reg = await _register_org(client, email="reset@clinic.so", org_name="Reset Clinic")
    forgot = await client.post("/api/v1/auth/forgot-password", json={"email": "reset@clinic.so"})
    assert forgot.status_code == 200
    reset_token = forgot.json()["debug_token"]
    assert reset_token

    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewStrongPassword99!"},
    )
    assert reset.status_code == 200

    # Old access token must be rejected after password reset
    old_me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg['access_token']}"},
    )
    assert old_me.status_code == 401

    # Login with new password succeeds
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "reset@clinic.so", "password": "NewStrongPassword99!"},
    )
    assert login_resp.status_code == 200


async def test_staff_invitation_rbac_and_tenant_isolation(client: AsyncClient) -> None:
    org_a = await _register_org(client, email="owner_a@clinic.so", org_name="Clinic A")
    org_b = await _register_org(client, email="owner_b@clinic.so", org_name="Clinic B")

    # Owner A cannot spoof X-Organization-ID of Org B
    spoof_resp = await client.get(
        "/api/v1/organizations/current",
        headers={
            "Authorization": f"Bearer {org_a['access_token']}",
            "X-Organization-ID": org_b["active_organization_id"],
        },
    )
    assert spoof_resp.status_code == 403

    # Owner A invites a receptionist
    inv_resp = await client.post(
        "/api/v1/organizations/invitations",
        json={"email": "reception@clinic-a.so", "role": "receptionist"},
        headers={"Authorization": f"Bearer {org_a['access_token']}"},
    )
    assert inv_resp.status_code == 201
    inv_token = inv_resp.json()["debug_token"]

    accept_resp = await client.post(
        "/api/v1/organizations/invitations/accept",
        json={
            "token": inv_token,
            "full_name": "Halima Reception",
            "password": "ReceptionPass123!",
        },
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["role"] == "receptionist"

    # Login as receptionist
    rec_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "reception@clinic-a.so", "password": "ReceptionPass123!"},
    )
    assert rec_login.status_code == 200
    rec_token = rec_login.json()["access_token"]

    # Receptionist CAN read organization profile
    org_read = await client.get(
        "/api/v1/organizations/current",
        headers={"Authorization": f"Bearer {rec_token}"},
    )
    assert org_read.status_code == 200
    assert org_read.json()["name"] == "Clinic A"

    # Receptionist CANNOT update organization settings or invite staff
    org_patch = await client.patch(
        "/api/v1/organizations/current",
        json={"name": "Hacked Clinic"},
        headers={"Authorization": f"Bearer {rec_token}"},
    )
    assert org_patch.status_code == 403

    rec_invite = await client.post(
        "/api/v1/organizations/invitations",
        json={"email": "other@clinic-a.so", "role": "doctor"},
        headers={"Authorization": f"Bearer {rec_token}"},
    )
    assert rec_invite.status_code == 403
