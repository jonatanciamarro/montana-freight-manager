from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def order_awaiting_payment(auth_client: TestClient, quotation: dict) -> dict:
    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
    oid = order["id"]
    auth_client.post(f"/api/service-orders/{oid}/schedule")
    auth_client.post(f"/api/service-orders/{oid}/start")
    auth_client.post(f"/api/service-orders/{oid}/pickup")
    auth_client.post(
        f"/api/service-orders/{oid}/deliver",
        json={"proof_of_delivery": "Canhoto assinado"},
    )
    return auth_client.post(f"/api/service-orders/{oid}/awaiting-payment").json()


class TestFinance:
    def test_partial_then_full_payment(self, auth_client: TestClient, quotation: dict) -> None:
        order = order_awaiting_payment(auth_client, quotation)
        oid = order["id"]
        price = D(order["price"])

        partial = auth_client.post(
            f"/api/service-orders/{oid}/payments",
            json={
                "amount": str(price / 2),
                "method": "PIX",
                "received_at": "2026-12-14T12:00:00Z",
            },
        )
        assert partial.status_code == 201
        still = auth_client.get(f"/api/service-orders/{oid}")
        assert still.json()["status"] == "AWAITING_PAYMENT"

        remaining = price - D(partial.json()["amount"])
        final = auth_client.post(
            f"/api/service-orders/{oid}/payments",
            json={
                "amount": str(remaining),
                "method": "PIX",
                "received_at": "2026-12-14T13:00:00Z",
            },
        )
        assert final.status_code == 201
        paid = auth_client.get(f"/api/service-orders/{oid}")
        assert paid.json()["status"] == "PAID"

        closed = auth_client.post(f"/api/service-orders/{oid}/close")
        assert closed.json()["status"] == "CLOSED"

    def test_contribution_uses_real_revenue_minus_expenses(
        self, auth_client: TestClient, quotation: dict
    ) -> None:
        order = order_awaiting_payment(auth_client, quotation)
        oid = order["id"]
        price = D(order["price"])

        auth_client.post(
            f"/api/service-orders/{oid}/expenses",
            json={
                "category": "FUEL",
                "amount": "20.00",
                "paid_at": "2026-12-14T10:00:00Z",
            },
        )
        auth_client.post(
            f"/api/service-orders/{oid}/payments",
            json={
                "amount": str(price),
                "method": "CASH",
                "received_at": "2026-12-14T12:00:00Z",
            },
        )

        contribution = auth_client.get(f"/api/service-orders/{oid}/contribution")
        assert contribution.status_code == 200
        body = contribution.json()
        assert D(body["revenue"]) == price
        assert D(body["expenses"]) == D("20.00")
        assert D(body["contribution"]) == price - D("20.00")

    def test_invalid_payment_amount(self, auth_client: TestClient, quotation: dict) -> None:
        order = order_awaiting_payment(auth_client, quotation)
        response = auth_client.post(
            f"/api/service-orders/{order['id']}/payments",
            json={
                "amount": "0",
                "method": "PIX",
                "received_at": "2026-12-14T12:00:00Z",
            },
        )
        assert response.status_code == 422

    def test_dashboard_aggregates(self, auth_client: TestClient, quotation: dict) -> None:
        order = order_awaiting_payment(auth_client, quotation)
        oid = order["id"]
        price = D(order["price"])
        auth_client.post(
            f"/api/service-orders/{oid}/expenses",
            json={
                "category": "TOLL",
                "amount": "10.00",
                "paid_at": "2026-12-14T10:00:00Z",
            },
        )
        auth_client.post(
            f"/api/service-orders/{oid}/payments",
            json={
                "amount": str(price),
                "method": "TRANSFER",
                "received_at": "2026-12-14T12:00:00Z",
            },
        )

        dashboard = auth_client.get("/api/dashboard")
        assert dashboard.status_code == 200
        body = dashboard.json()
        assert D(body["revenue_total"]) == price
        assert D(body["expenses_total"]) == D("10.00")
        assert D(body["contribution_total"]) == price - D("10.00")
        assert body["services_by_status"]["PAID"] == 1
