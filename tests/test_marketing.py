from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def contact(**overrides: object) -> dict:
    data: dict = {
        "name": "Auto Pecas Silva",
        "phone": "19 97777-6666",
        "city": "Rio Claro",
        "message": "Preciso de entregas semanais",
    }
    data.update(overrides)
    return data


class TestLanding:
    def test_public_landing_renders(self, client: TestClient) -> None:
        response = client.get("/site")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        html = response.text
        assert "Montana Freight" in html
        assert "WhatsApp" in html
        for city in ["Rio Claro", "Piracicaba", "Limeira", "Araras", "Americana"]:
            assert city in html

    def test_landing_views_counted(self, client: TestClient, auth_client: TestClient) -> None:
        client.get("/site")
        client.get("/site")
        analytics = auth_client.get("/api/marketing/analytics").json()
        assert analytics["landing_views"] >= 2


class TestLeadCapture:
    def test_contact_creates_landing_lead(self, auth_client: TestClient) -> None:
        response = auth_client.post("/site/contact", json=contact())
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "ok"
        assert body["lead_id"]

        leads = auth_client.get("/api/leads").json()
        assert len(leads) == 1
        assert leads[0]["source"] == "landing"
        assert leads[0]["company_name"] == "Auto Pecas Silva"
        assert leads[0]["referred_by_customer_id"] is None

    def test_contact_with_referral_links_customer(
        self, auth_client: TestClient, customer: dict
    ) -> None:
        code = customer["referral_code"]
        assert code
        response = auth_client.post("/site/contact", json=contact(ref=code))
        assert response.status_code == 201
        lead = auth_client.get("/api/leads").json()[0]
        assert lead["source"] == "indicacao"
        assert lead["referred_by_customer_id"] == customer["id"]

    def test_unknown_referral_falls_back_to_landing(self, auth_client: TestClient) -> None:
        auth_client.post("/site/contact", json=contact(ref="NAOEXISTE"))
        lead = auth_client.get("/api/leads").json()[0]
        assert lead["source"] == "landing"
        assert lead["referred_by_customer_id"] is None

    def test_honeypot_blocks_lead(self, auth_client: TestClient) -> None:
        response = auth_client.post("/site/contact", json=contact(website="http://spam.example"))
        assert response.status_code == 200
        assert response.json()["lead_id"] is None
        assert auth_client.get("/api/leads").json() == []

    def test_validation(self, auth_client: TestClient) -> None:
        assert auth_client.post("/site/contact", json=contact(name="")).status_code == 422


class TestMarketingMaterials:
    def test_message_template_fallback(self, auth_client: TestClient) -> None:
        response = auth_client.post(
            "/api/marketing/message",
            json={"segment": "Concessionaria", "company_name": "Honda Aversa"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["source"] == "template"
        assert "Honda Aversa" in body["message"]
        assert "frete" in body["message"].lower()

    def test_flyer_pdf(self, auth_client: TestClient) -> None:
        response = auth_client.get("/api/marketing/flyer.pdf")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert len(response.content) > 500

    def test_catalog(self, auth_client: TestClient) -> None:
        catalog = auth_client.get("/api/marketing/catalog").json()
        assert len(catalog["services"]) >= 3
        assert "Rio Claro" in catalog["cities"]

    def test_marketing_requires_auth(self, client: TestClient) -> None:
        assert client.get("/api/marketing/catalog").status_code == 401
        assert client.post("/api/marketing/message", json={"segment": "X"}).status_code == 401
        assert client.get("/api/marketing/flyer.pdf").status_code == 401
        assert client.get("/api/marketing/analytics").status_code == 401


class TestAnalytics:
    def test_conversion_by_source(self, auth_client: TestClient, customer: dict) -> None:
        auth_client.post("/site/contact", json=contact())
        auth_client.post("/site/contact", json=contact(ref=customer["referral_code"]))

        leads = auth_client.get("/api/leads").json()
        landing_lead = next(lead for lead in leads if lead["source"] == "landing")
        auth_client.post(f"/api/leads/{landing_lead['id']}/stage", json={"stage": "WON"})

        analytics = auth_client.get("/api/marketing/analytics").json()
        sources = {row["source"]: row for row in analytics["by_source"]}
        assert sources["landing"]["leads"] == 1
        assert sources["landing"]["won"] == 1
        assert Decimal(str(sources["landing"]["conversion_rate"])) == Decimal("1.0")
        assert sources["indicacao"]["leads"] == 1
        assert analytics["referrals"] == 1
        assert analytics["leads_total"] == 2
