from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import update

from app.models import ServiceOrder


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def paid_order(
    auth_client: TestClient, customer: dict, vehicle: dict, *, expense: str = "10.00"
) -> dict:
    quotation = auth_client.post(
        "/api/quotations",
        json={
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"],
            "origin": "Rio Claro",
            "destination": "Piracicaba",
            "distance_km": "45",
            "return_distance_km": "45",
        },
    ).json()
    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
    oid = order["id"]
    auth_client.post(f"/api/service-orders/{oid}/schedule")
    auth_client.post(f"/api/service-orders/{oid}/start")
    auth_client.post(f"/api/service-orders/{oid}/pickup")
    auth_client.post(
        f"/api/service-orders/{oid}/deliver",
        json={"proof_of_delivery": "Canhoto"},
    )
    auth_client.post(f"/api/service-orders/{oid}/awaiting-payment")
    auth_client.post(
        f"/api/service-orders/{oid}/expenses",
        json={
            "category": "FUEL",
            "amount": expense,
            "paid_at": datetime.now(UTC).isoformat(),
        },
    )
    auth_client.post(
        f"/api/service-orders/{oid}/payments",
        json={
            "amount": order["price"],
            "method": "PIX",
            "received_at": datetime.now(UTC).isoformat(),
        },
    )
    return order


def backdate_orders(app, days: int) -> None:
    with app.state.session_factory() as session:
        session.execute(
            update(ServiceOrder).values(
                created_at=datetime.now(UTC) - timedelta(days=days),
                delivered_at=datetime.now(UTC) - timedelta(days=days),
            )
        )
        session.commit()


class TestIntelligenceOverview:
    def test_profitability_aggregates(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        order = paid_order(auth_client, customer, vehicle)
        price = D(order["price"])

        overview = auth_client.get("/api/intelligence/overview").json()
        top = overview["by_customer"][0]
        assert top["label"] == "Honda Aversa"
        assert D(top["revenue"]) == price
        assert D(top["expenses"]) == D("10.00")
        assert D(top["contribution"]) == price - D("10.00")

        assert "Montana" in overview["by_vehicle"][0]["label"]
        assert overview["by_route"][0]["key"] == "Rio Claro->Piracicaba"
        assert D(overview["average_ticket"]) == price
        assert sum(D(row["revenue"]) for row in overview["revenue_evolution"]) == price
        codes = {insight["code"] for insight in overview["insights"]}
        assert "concentracao-cliente" in codes
        for insight in overview["insights"]:
            assert insight["samples"] >= 0
            assert insight["severity"] in {"INFO", "WARNING", "OPPORTUNITY"}
        assert overview["narrative"] is None

    def test_empty_workspace_is_honest(self, auth_client: TestClient) -> None:
        overview = auth_client.get("/api/intelligence/overview").json()
        assert overview["by_customer"] == []
        assert D(overview["average_ticket"]) == D("0.00")
        assert {i["code"] for i in overview["insights"]} == {"sem-dados"}

    def test_lead_conversion_rate(self, auth_client: TestClient) -> None:
        def lead(name: str) -> dict:
            return auth_client.post("/api/leads", json={"company_name": name}).json()

        won = lead("Ganha")
        lost = lead("Perdida")
        auth_client.post(f"/api/leads/{won['id']}/stage", json={"stage": "WON"})
        auth_client.post(f"/api/leads/{lost['id']}/stage", json={"stage": "LOST"})

        overview = auth_client.get("/api/intelligence/overview").json()
        assert Decimal(str(overview["lead_conversion_rate"])) == Decimal("0.5")

    def test_narrative_fallback_without_llm(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        paid_order(auth_client, customer, vehicle)
        with_narrative = auth_client.get("/api/intelligence/overview?narrative=true").json()
        assert isinstance(with_narrative["narrative"], str)
        assert with_narrative["narrative"]


class TestRetention:
    def test_inactive_customer_detected(
        self, app, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        paid_order(auth_client, customer, vehicle)
        backdate_orders(app, 60)
        report = auth_client.get("/api/intelligence/retention").json()
        inactive = report["inactive_customers"]
        assert [item["customer_id"] for item in inactive] == [customer["id"]]
        assert inactive[0]["days_inactive"] >= 45

    def test_overdue_receivable_and_pending_feedback(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        quotation = auth_client.post(
            "/api/quotations",
            json={
                "customer_id": customer["id"],
                "vehicle_id": vehicle["id"],
                "origin": "Rio Claro",
                "destination": "Limeira",
                "distance_km": "30",
                "return_distance_km": "30",
            },
        ).json()
        auth_client.post(f"/api/quotations/{quotation['id']}/send")
        order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
        oid = order["id"]
        for action in ("schedule", "start", "pickup"):
            auth_client.post(f"/api/service-orders/{oid}/{action}")
        auth_client.post(
            f"/api/service-orders/{oid}/deliver", json={"proof_of_delivery": "Canhoto"}
        )
        auth_client.post(f"/api/service-orders/{oid}/awaiting-payment")

        report = auth_client.get("/api/intelligence/retention").json()
        assert [item["service_order_id"] for item in report["overdue_receivables"]] == [oid]
        assert D(report["overdue_receivables"][0]["outstanding"]) == D(order["price"])
        assert oid in [item["service_order_id"] for item in report["pending_feedback"]]
