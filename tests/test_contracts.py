from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def contract_payload(customer: dict, vehicle: dict, **overrides: object) -> dict:
    data: dict = {
        "customer_id": customer["id"],
        "vehicle_id": vehicle["id"],
        "title": "Contrato mensal Honda Aversa",
        "monthly_value": "800.00",
        "frequency": "MONTHLY",
        "start_date": "2026-12-01",
        "origin": "Rio Claro",
        "destination": "Piracicaba",
        "distance_km": "45",
        "return_distance_km": "45",
    }
    data.update(overrides)
    return data


def make_order(auth_client: TestClient, customer: dict, vehicle: dict) -> dict:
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
    return auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()


class TestContracts:
    def test_create_and_list(self, auth_client: TestClient, customer: dict, vehicle: dict) -> None:
        response = auth_client.post("/api/contracts", json=contract_payload(customer, vehicle))
        assert response.status_code == 201, response.text
        contract = response.json()
        assert contract["active"] is True
        assert D(contract["monthly_value"]) == D("800.00")
        assert len(auth_client.get("/api/contracts").json()) == 1

    def test_update_and_deactivate(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        contract = auth_client.post(
            "/api/contracts", json=contract_payload(customer, vehicle)
        ).json()
        patched = auth_client.patch(
            f"/api/contracts/{contract['id']}",
            json={"monthly_value": "950.00", "active": False},
        )
        assert patched.status_code == 200
        assert D(patched.json()["monthly_value"]) == D("950.00")
        assert patched.json()["active"] is False
        assert auth_client.get("/api/contracts").json() == []

    def test_validation(self, auth_client: TestClient, customer: dict, vehicle: dict) -> None:
        response = auth_client.post(
            "/api/contracts", json=contract_payload(customer, vehicle, monthly_value="-1")
        )
        assert response.status_code == 422

    def test_unknown_customer(self, auth_client: TestClient, vehicle: dict) -> None:
        missing = "00000000-0000-0000-0000-000000000000"
        response = auth_client.post(
            "/api/contracts",
            json=contract_payload({"id": missing}, vehicle),
        )
        assert response.status_code == 404

    def test_generate_order_once_per_month(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        contract = auth_client.post(
            "/api/contracts", json=contract_payload(customer, vehicle)
        ).json()
        response = auth_client.post(f"/api/contracts/{contract['id']}/generate-order")
        assert response.status_code == 201, response.text
        order = response.json()
        assert order["status"] == "ACCEPTED"
        assert D(order["price"]) > 0
        # Idempotencia: nao duplica a OS no mesmo mes.
        again = auth_client.post(f"/api/contracts/{contract['id']}/generate-order")
        assert again.status_code == 409
        assert len(auth_client.get("/api/service-orders").json()) == 1

    def test_radar_flags_repeat_customer_without_contract(
        self, auth_client: TestClient, customer: dict, vehicle: dict
    ) -> None:
        make_order(auth_client, customer, vehicle)
        make_order(auth_client, customer, vehicle)
        radar = auth_client.get("/api/contracts/radar").json()
        assert [item["customer_id"] for item in radar["candidates"]] == [customer["id"]]
        assert radar["candidates"][0]["orders_count"] == 2

        contract = auth_client.post(
            "/api/contracts", json=contract_payload(customer, vehicle)
        ).json()
        radar_after = auth_client.get("/api/contracts/radar").json()
        assert radar_after["candidates"] == []
        assert contract["active"] is True
