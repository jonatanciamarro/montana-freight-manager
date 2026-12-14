from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def add_fuel(
    auth_client: TestClient,
    vehicle: dict,
    *,
    odometer: str,
    liters: str,
    full_tank: bool = True,
    price: str = "4.10",
    fueled_at: str = "2026-12-01T08:00:00Z",
):
    return auth_client.post(
        f"/api/vehicles/{vehicle['id']}/fuel",
        json={
            "odometer_km": odometer,
            "liters": liters,
            "price_per_liter": price,
            "fueled_at": fueled_at,
            "full_tank": full_tank,
        },
    )


class TestFuel:
    def test_fuel_record_computes_total(self, auth_client: TestClient, vehicle: dict) -> None:
        response = add_fuel(auth_client, vehicle, odometer="1000", liters="40")
        assert response.status_code == 201, response.text
        assert Decimal(response.json()["total_amount"]) == Decimal("164.00")

    def test_validation_rejects_negative_liters(
        self, auth_client: TestClient, vehicle: dict
    ) -> None:
        assert add_fuel(auth_client, vehicle, odometer="1000", liters="-1").status_code == 422

    def test_consumption_calibration_between_full_tanks(
        self, auth_client: TestClient, vehicle: dict
    ) -> None:
        add_fuel(auth_client, vehicle, odometer="1000", liters="40")
        add_fuel(auth_client, vehicle, odometer="1200", liters="10", full_tank=False)
        add_fuel(auth_client, vehicle, odometer="1400", liters="30")

        consumption = auth_client.get(f"/api/vehicles/{vehicle['id']}/consumption").json()
        assert Decimal(consumption["calibrated_km_per_l"]) == Decimal("10.00")
        assert consumption["samples"] == 1

    def test_consumption_without_full_tank(self, auth_client: TestClient, vehicle: dict) -> None:
        add_fuel(auth_client, vehicle, odometer="1000", liters="40", full_tank=False)
        consumption = auth_client.get(f"/api/vehicles/{vehicle['id']}/consumption").json()
        assert consumption["calibrated_km_per_l"] is None
        assert consumption["samples"] == 0


class TestMaintenance:
    def test_default_rules_are_seeded(self, auth_client: TestClient) -> None:
        rules = auth_client.get("/api/maintenance-rules").json()
        kinds = {rule["kind"] for rule in rules}
        assert {"OIL", "TIRES", "BRAKES", "INSPECTION"} <= kinds

    def test_maintenance_record_and_alert_progression(
        self, auth_client: TestClient, vehicle: dict
    ) -> None:
        add_fuel(auth_client, vehicle, odometer="15000", liters="30")
        record = auth_client.post(
            f"/api/vehicles/{vehicle['id']}/maintenance",
            json={
                "kind": "OIL",
                "odometer_km": "10000",
                "cost": "250.00",
                "performed_at": "2026-11-01T10:00:00Z",
                "workshop": "Oficina X",
            },
        )
        assert record.status_code == 201, record.text
        assert Decimal(record.json()["next_due_km"]) == Decimal("20000")

        def oil_alert() -> dict:
            alerts = auth_client.get(f"/api/vehicles/{vehicle['id']}/alerts").json()
            return next(alert for alert in alerts if alert["kind"] == "OIL")

        assert oil_alert()["status"] == "OK"
        add_fuel(auth_client, vehicle, odometer="19500", liters="30")
        assert oil_alert()["status"] == "DUE_SOON"
        add_fuel(auth_client, vehicle, odometer="20500", liters="30")
        assert oil_alert()["status"] == "OVERDUE"

    def test_validation_rejects_negative_cost(self, auth_client: TestClient, vehicle: dict) -> None:
        response = auth_client.post(
            f"/api/vehicles/{vehicle['id']}/maintenance",
            json={
                "kind": "OIL",
                "odometer_km": "10000",
                "cost": "-5",
                "performed_at": "2026-11-01T10:00:00Z",
            },
        )
        assert response.status_code == 422
