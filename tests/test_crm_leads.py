from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def lead_payload(**overrides: object) -> dict:
    data: dict = {
        "company_name": "Auto Pecas Central",
        "contact_name": "Maria",
        "phone": "19 98888-7777",
        "email": "contato@autopecas.example",
        "city": "Rio Claro",
        "segment": "Concessionaria",
        "estimated_monthly_revenue": "2000",
        "service_frequency": "WEEKLY",
        "source": "indicacao",
        "notes": "Entrega urgente de pecas",
    }
    data.update(overrides)
    return data


class TestLeadScore:
    def test_score_components(self) -> None:
        from app.crm import score_lead

        assert (
            score_lead(
                segment="Concessionaria",
                estimated_monthly_revenue=Decimal("2000"),
                service_frequency="WEEKLY",
                has_contact=True,
            )
            == 80
        )
        assert (
            score_lead(
                segment=None,
                estimated_monthly_revenue=Decimal("0"),
                service_frequency=None,
                has_contact=False,
            )
            == 15
        )

    def test_score_is_capped(self) -> None:
        from app.crm import score_lead

        assert (
            score_lead(
                segment="Concessionaria",
                estimated_monthly_revenue=Decimal("999999"),
                service_frequency="DAILY",
                has_contact=True,
            )
            == 90
        )


class TestLeadsApi:
    def test_create_and_get_lead(self, auth_client: TestClient) -> None:
        response = auth_client.post("/api/leads", json=lead_payload())
        assert response.status_code == 201, response.text
        lead = response.json()
        assert lead["stage"] == "DISCOVERED"
        assert lead["score"] == 80
        assert Decimal(lead["conversion_probability"]) == Decimal("0.80")

        got = auth_client.get(f"/api/leads/{lead['id']}")
        assert got.status_code == 200
        assert got.json()["company_name"] == "Auto Pecas Central"

    def test_lead_validation(self, auth_client: TestClient) -> None:
        response = auth_client.post("/api/leads", json=lead_payload(company_name=""))
        assert response.status_code == 422

    def test_stage_flow_and_terminal_state(self, auth_client: TestClient) -> None:
        lead = auth_client.post("/api/leads", json=lead_payload()).json()
        qualified = auth_client.post(f"/api/leads/{lead['id']}/stage", json={"stage": "QUALIFIED"})
        assert qualified.status_code == 200
        assert qualified.json()["stage"] == "QUALIFIED"

        won = auth_client.post(f"/api/leads/{lead['id']}/stage", json={"stage": "WON"})
        assert won.json()["stage"] == "WON"

        blocked = auth_client.post(f"/api/leads/{lead['id']}/stage", json={"stage": "CONTACTED"})
        assert blocked.status_code == 409

    def test_filter_by_stage(self, auth_client: TestClient) -> None:
        auth_client.post("/api/leads", json=lead_payload())
        assert len(auth_client.get("/api/leads").json()) == 1
        assert auth_client.get("/api/leads?stage=WON").json() == []

    def test_activity_registered(self, auth_client: TestClient) -> None:
        lead = auth_client.post("/api/leads", json=lead_payload()).json()
        response = auth_client.post(
            f"/api/leads/{lead['id']}/activities",
            json={
                "kind": "WHATSAPP",
                "summary": "Primeiro contato",
                "happened_at": "2026-12-14T10:00:00Z",
            },
        )
        assert response.status_code == 201
        listed = auth_client.get(f"/api/leads/{lead['id']}/activities").json()
        assert len(listed) == 1
        assert listed[0]["summary"] == "Primeiro contato"

    def test_convert_lead_to_customer(self, auth_client: TestClient) -> None:
        lead = auth_client.post("/api/leads", json=lead_payload()).json()
        converted = auth_client.post(f"/api/leads/{lead['id']}/convert")
        assert converted.status_code == 201, converted.text
        customer = converted.json()
        assert customer["name"] == "Auto Pecas Central"
        assert auth_client.get("/api/customers").json()[0]["id"] == customer["id"]
        assert auth_client.get(f"/api/leads/{lead['id']}").json()["stage"] == "WON"

        again = auth_client.post(f"/api/leads/{lead['id']}/convert")
        assert again.status_code == 409

    def test_outreach_template_fallback(self, auth_client: TestClient) -> None:
        lead = auth_client.post("/api/leads", json=lead_payload()).json()
        response = auth_client.post(f"/api/leads/{lead['id']}/outreach")
        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "template"
        assert "Auto Pecas Central" in body["message"]
