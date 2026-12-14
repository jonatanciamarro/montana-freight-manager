from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def delivered_order(auth_client: TestClient, customer: dict, vehicle: dict) -> dict:
    quotation = auth_client.post(
        "/api/quotations",
        json={
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"],
            "origin": "Rio Claro",
            "destination": "Araras",
            "distance_km": "40",
            "return_distance_km": "40",
        },
    ).json()
    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
    oid = order["id"]
    for action in ("schedule", "start", "pickup"):
        auth_client.post(f"/api/service-orders/{oid}/{action}")
    return auth_client.post(
        f"/api/service-orders/{oid}/deliver", json={"proof_of_delivery": "Canhoto"}
    ).json()


class TestFeedback:
    def test_feedback_and_customer_summary(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        order = delivered_order(auth_client, customer, vehicle)
        created = auth_client.post(
            f"/api/service-orders/{order['id']}/feedback",
            json={"rating": 5, "comment": "Entrega no prazo"},
        )
        assert created.status_code == 201, created.text

        summary = auth_client.get(f"/api/customers/{customer['id']}/feedback").json()
        assert summary["count"] == 1
        assert Decimal(str(summary["average"])) == Decimal("5")
        assert summary["items"][0]["comment"] == "Entrega no prazo"

    def test_duplicate_feedback_conflict(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        order = delivered_order(auth_client, customer, vehicle)
        url = f"/api/service-orders/{order['id']}/feedback"
        assert auth_client.post(url, json={"rating": 4}).status_code == 201
        assert auth_client.post(url, json={"rating": 2}).status_code == 409

    def test_rating_out_of_range(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        order = delivered_order(auth_client, customer, vehicle)
        response = auth_client.post(
            f"/api/service-orders/{order['id']}/feedback", json={"rating": 6}
        )
        assert response.status_code == 422

    def test_feedback_before_delivery_is_conflict(
        self, auth_client: TestClient, quotation: dict
    ) -> None:
        auth_client.post(f"/api/quotations/{quotation['id']}/send")
        order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
        response = auth_client.post(
            f"/api/service-orders/{order['id']}/feedback", json={"rating": 3}
        )
        assert response.status_code == 409
