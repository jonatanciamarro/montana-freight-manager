from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


class TestAuth:
    def test_login_and_me(self, client: TestClient) -> None:
        response = client.post(
            "/api/auth/login", json={"username": "operator", "password": "test-pass"}
        )
        assert response.status_code == 200
        assert response.json()["username"] == "operator"
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["username"] == "operator"

    def test_wrong_password_is_401(self, client: TestClient) -> None:
        response = client.post(
            "/api/auth/login", json={"username": "operator", "password": "wrong"}
        )
        assert response.status_code == 401

    def test_protected_route_requires_auth(self, client: TestClient) -> None:
        assert client.get("/api/vehicles").status_code == 401
        assert client.get("/api/dashboard").status_code == 401

    def test_logout_clears_session(self, auth_client: TestClient) -> None:
        assert auth_client.post("/api/auth/logout").status_code == 204
        assert auth_client.get("/api/auth/me").status_code == 401


class TestFleetAndCustomers:
    def test_vehicle_crud(self, auth_client: TestClient, vehicle: dict) -> None:
        listed = auth_client.get("/api/vehicles")
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        got = auth_client.get(f"/api/vehicles/{vehicle['id']}")
        assert got.status_code == 200
        assert got.json()["model"] == "Montana"

        patched = auth_client.patch(
            f"/api/vehicles/{vehicle['id']}", json={"fuel_price_per_l": "4.50"}
        )
        assert patched.status_code == 200
        assert D(patched.json()["fuel_price_per_l"]) == D("4.50")

        assert auth_client.delete(f"/api/vehicles/{vehicle['id']}").status_code == 204
        assert auth_client.get("/api/vehicles").json() == []

    def test_vehicle_validation(self, auth_client: TestClient) -> None:
        response = auth_client.post(
            "/api/vehicles",
            json={
                "kind": "CAR",
                "make": "Chevrolet",
                "model": "Montana",
                "year": 2013,
                "fuel_type": "FLEX",
                "consumption_km_per_l_min": "-1",
                "consumption_km_per_l_max": "9",
                "fuel_price_per_l": "4.10",
            },
        )
        assert response.status_code == 422

    def test_vehicle_not_found(self, auth_client: TestClient) -> None:
        missing = "00000000-0000-0000-0000-000000000000"
        assert auth_client.get(f"/api/vehicles/{missing}").status_code == 404

    def test_customer_crud(self, auth_client: TestClient, customer: dict) -> None:
        listed = auth_client.get("/api/customers")
        assert len(listed.json()) == 1
        patched = auth_client.patch(
            f"/api/customers/{customer['id']}", json={"payment_terms_days": 30}
        )
        assert patched.status_code == 200
        assert patched.json()["payment_terms_days"] == 30
        assert auth_client.delete(f"/api/customers/{customer['id']}").status_code == 204
        assert auth_client.get("/api/customers").json() == []


class TestOrders:
    def test_quotation_exposes_pricing_breakdown(
        self, auth_client: TestClient, quotation: dict
    ) -> None:
        breakdown = quotation["breakdown"]
        assert breakdown is not None
        assert D(breakdown["fuel_cost"]) == D("61.50")
        assert D(breakdown["maintenance_reserve"]) == D("9.00")
        assert D(breakdown["tire_reserve"]) == D("4.50")
        assert D(breakdown["depreciation_reserve"]) == D("7.20")
        assert D(breakdown["total_operational_cost"]) == D("82.20")
        assert D(breakdown["minimum_price"]) == D("90.42")
        assert D(breakdown["recommended_price"]) == D("117.43")
        assert D(breakdown["expected_margin"]) == D("0.3000")

    def test_quotation_lifecycle(self, auth_client: TestClient, quotation: dict) -> None:
        assert quotation["status"] == "DRAFT"
        assert D(quotation["price"]) > 0
        assert D(quotation["cost_estimate"]) > 0

        sent = auth_client.post(f"/api/quotations/{quotation['id']}/send")
        assert sent.status_code == 200
        assert sent.json()["status"] == "SENT"

        accepted = auth_client.post(f"/api/quotations/{quotation['id']}/accept")
        assert accepted.status_code == 201
        order = accepted.json()
        assert order["status"] == "ACCEPTED"
        assert order["quotation_id"] == quotation["id"]

        listed = auth_client.get("/api/service-orders")
        assert len(listed.json()) == 1

    def test_accept_draft_is_conflict(self, auth_client: TestClient, quotation: dict) -> None:
        response = auth_client.post(f"/api/quotations/{quotation['id']}/accept")
        assert response.status_code == 409

    def test_reject_quotation(self, auth_client: TestClient, quotation: dict) -> None:
        auth_client.post(f"/api/quotations/{quotation['id']}/send")
        rejected = auth_client.post(f"/api/quotations/{quotation['id']}/reject")
        assert rejected.status_code == 200
        assert rejected.json()["status"] == "REJECTED"

    def _accepted_order(self, auth_client: TestClient, quotation: dict) -> dict:
        auth_client.post(f"/api/quotations/{quotation['id']}/send")
        response = auth_client.post(f"/api/quotations/{quotation['id']}/accept")
        assert response.status_code == 201
        return response.json()

    def test_full_execution_flow(self, auth_client: TestClient, quotation: dict) -> None:
        order = self._accepted_order(auth_client, quotation)
        oid = order["id"]

        assert auth_client.post(f"/api/service-orders/{oid}/start").status_code == 409

        assert (
            auth_client.post(f"/api/service-orders/{oid}/schedule").json()["status"] == "SCHEDULED"
        )
        assert (
            auth_client.post(f"/api/service-orders/{oid}/start").json()["status"] == "IN_PROGRESS"
        )
        patched = auth_client.patch(
            f"/api/service-orders/{oid}/execution",
            json={"odometer_start_km": "1000"},
        )
        assert patched.status_code == 200
        assert D(patched.json()["odometer_start_km"]) == D("1000")

        assert auth_client.post(f"/api/service-orders/{oid}/pickup").json()["status"] == "PICKED_UP"
        missing_proof = auth_client.post(f"/api/service-orders/{oid}/deliver", json={})
        assert missing_proof.status_code == 422

        delivered = auth_client.post(
            f"/api/service-orders/{oid}/deliver",
            json={"proof_of_delivery": "Canhoto assinado", "odometer_end_km": "1045"},
        )
        assert delivered.status_code == 200
        assert delivered.json()["status"] == "DELIVERED"
        assert D(delivered.json()["actual_distance_km"]) == D("45")

        awaiting = auth_client.post(f"/api/service-orders/{oid}/awaiting-payment")
        assert awaiting.json()["status"] == "AWAITING_PAYMENT"

        history = auth_client.get(f"/api/service-orders/{oid}/history")
        assert history.status_code == 200
        statuses = [h["to_status"] for h in history.json()]
        assert statuses == [
            "ACCEPTED",
            "SCHEDULED",
            "IN_PROGRESS",
            "PICKED_UP",
            "DELIVERED",
            "AWAITING_PAYMENT",
        ]

    def test_cancel_and_fail_paths(self, auth_client: TestClient, quotation: dict) -> None:
        order = self._accepted_order(auth_client, quotation)
        oid = order["id"]
        cancelled = auth_client.post(f"/api/service-orders/{oid}/cancel")
        assert cancelled.json()["status"] == "CANCELLED"
        assert auth_client.post(f"/api/service-orders/{oid}/schedule").status_code == 409

    def test_expenses_recorded(self, auth_client: TestClient, quotation: dict) -> None:
        order = self._accepted_order(auth_client, quotation)
        oid = order["id"]
        response = auth_client.post(
            f"/api/service-orders/{oid}/expenses",
            json={
                "category": "FUEL",
                "amount": "61.50",
                "paid_at": "2026-12-14T10:00:00Z",
                "note": "Abastecimento",
            },
        )
        assert response.status_code == 201
        listed = auth_client.get(f"/api/service-orders/{oid}/expenses")
        assert len(listed.json()) == 1

    def test_invalid_expense_amount(self, auth_client: TestClient, quotation: dict) -> None:
        order = self._accepted_order(auth_client, quotation)
        response = auth_client.post(
            f"/api/service-orders/{order['id']}/expenses",
            json={
                "category": "FUEL",
                "amount": "-10",
                "paid_at": "2026-12-14T10:00:00Z",
            },
        )
        assert response.status_code == 422
