from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def test_complete_business_lifecycle(
    auth_client: TestClient, vehicle: dict, customer: dict
) -> None:
    """Cotacao -> OS -> execucao -> despesas -> pagamento -> fechamento -> dashboard."""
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

    # Precificacao deterministica: 90 km / 6 km-L * R$4,10 + reservas 0,23/km
    assert D(quotation["cost_estimate"]) == D("82.20")
    assert D(quotation["price"]) == D("117.43")

    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
    oid = order["id"]
    price = D(order["price"])

    auth_client.post(f"/api/service-orders/{oid}/schedule")
    auth_client.post(f"/api/service-orders/{oid}/start")
    auth_client.patch(
        f"/api/service-orders/{oid}/execution",
        json={"odometer_start_km": "50000"},
    )
    auth_client.post(f"/api/service-orders/{oid}/pickup")
    delivered = auth_client.post(
        f"/api/service-orders/{oid}/deliver",
        json={"proof_of_delivery": "Canhoto assinado", "odometer_end_km": "50090"},
    )
    assert delivered.json()["status"] == "DELIVERED"
    assert D(delivered.json()["actual_distance_km"]) == D("90")
    auth_client.post(f"/api/service-orders/{oid}/awaiting-payment")

    auth_client.post(
        f"/api/service-orders/{oid}/expenses",
        json={
            "category": "FUEL",
            "amount": "61.50",
            "paid_at": "2026-12-14T10:00:00Z",
        },
    )
    auth_client.post(
        f"/api/service-orders/{oid}/expenses",
        json={
            "category": "TOLL",
            "amount": "10.00",
            "paid_at": "2026-12-14T10:30:00Z",
        },
    )
    payment = auth_client.post(
        f"/api/service-orders/{oid}/payments",
        json={
            "amount": str(price),
            "method": "PIX",
            "received_at": "2026-12-14T18:00:00Z",
        },
    )
    assert payment.status_code == 201

    contribution = auth_client.get(f"/api/service-orders/{oid}/contribution").json()
    assert D(contribution["revenue"]) == price
    assert D(contribution["expenses"]) == D("71.50")
    assert D(contribution["contribution"]) == price - D("71.50")

    assert auth_client.post(f"/api/service-orders/{oid}/close").json()["status"] == "CLOSED"

    dashboard = auth_client.get("/api/dashboard").json()
    assert D(dashboard["revenue_total"]) == price
    assert D(dashboard["expenses_total"]) == D("71.50")
    assert dashboard["services_by_status"]["CLOSED"] == 1
    assert dashboard["top_customers"][0]["name"] == "Honda Aversa"


def test_motorcycle_is_cheaper_than_car_for_same_distance(
    auth_client: TestClient, vehicle: dict, motorcycle: dict, customer: dict
) -> None:
    def quote(vehicle_id: str) -> dict:
        return auth_client.post(
            "/api/quotations",
            json={
                "customer_id": customer["id"],
                "vehicle_id": vehicle_id,
                "origin": "Rio Claro",
                "destination": "Limeira",
                "distance_km": "10",
                "return_distance_km": "10",
            },
        ).json()

    car = quote(vehicle["id"])
    moto = quote(motorcycle["id"])
    assert D(moto["cost_estimate"]) < D(car["cost_estimate"])
    assert D(moto["price"]) < D(car["price"])
