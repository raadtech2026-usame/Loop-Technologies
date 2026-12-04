"""Phase 3 tests: patient CRUD, search, consent, archival, and strict tenant isolation."""

from httpx import AsyncClient

from app.tests.test_auth_and_tenancy import _register_org


async def test_patient_crud_search_consent_and_history(client: AsyncClient) -> None:
    org_a = await _register_org(client, email="p_owner_a@clinic.so", org_name="Hargeisa Dental")
    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}

    # Create patient
    create_resp = await client.post(
        "/api/v1/patients",
        json={
            "first_name": "Fadumo",
            "last_name": "Warsame",
            "gender": "female",
            "date_of_birth": "1992-04-12",
            "phone_number": "+252 63 444 5566",
            "preferred_language": "so",
            "whatsapp_opt_in": True,
            "sms_opt_in": True,
            "notes": "Prefers morning reminders",
        },
        headers=headers_a,
    )
    assert create_resp.status_code == 201, create_resp.text
    patient = create_resp.json()
    assert patient["phone_number"] == "+252634445566"
    patient_id = patient["id"]

    # Search patients
    search_resp = await client.get(
        "/api/v1/patients",
        params={"search": "Fadumo", "preferred_language": "so"},
        headers=headers_a,
    )
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1

    # Record opt-out consent for SMS
    consent_resp = await client.post(
        f"/api/v1/patients/{patient_id}/consents",
        json={"channel": "sms", "status": "opted_out", "notes": "Requested WhatsApp only"},
        headers=headers_a,
    )
    assert consent_resp.status_code == 201

    detail_resp = await client.get(f"/api/v1/patients/{patient_id}", headers=headers_a)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["sms_opt_in"] is False
    assert detail_resp.json()["whatsapp_opt_in"] is True

    # History endpoint
    hist_resp = await client.get(f"/api/v1/patients/{patient_id}/history", headers=headers_a)
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()["consents"]) == 2

    # Archive & restore
    arch_resp = await client.post(f"/api/v1/patients/{patient_id}/archive", headers=headers_a)
    assert arch_resp.status_code == 200
    assert arch_resp.json()["archived_at"] is not None

    list_active = await client.get("/api/v1/patients", headers=headers_a)
    assert list_active.json()["total"] == 0

    restore_resp = await client.post(f"/api/v1/patients/{patient_id}/restore", headers=headers_a)
    assert restore_resp.status_code == 200
    assert restore_resp.json()["archived_at"] is None


async def test_patient_cross_tenant_isolation(client: AsyncClient) -> None:
    org_a = await _register_org(client, email="iso_a@clinic.so", org_name="Org A")
    org_b = await _register_org(client, email="iso_b@clinic.so", org_name="Org B")

    create_resp = await client.post(
        "/api/v1/patients",
        json={
            "first_name": "Ali",
            "last_name": "Nur",
            "phone_number": "+252615112233",
            "preferred_language": "en",
        },
        headers={"Authorization": f"Bearer {org_a['access_token']}"},
    )
    assert create_resp.status_code == 201
    patient_id = create_resp.json()["id"]

    # Org B tries to read, update, archive, or view history of Org A's patient by ID
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}
    assert (
        await client.get(f"/api/v1/patients/{patient_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/patients/{patient_id}",
            json={"first_name": "Tampered"},
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/patients/{patient_id}/history", headers=headers_b)
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/patients/{patient_id}/archive", headers=headers_b)
    ).status_code == 404
