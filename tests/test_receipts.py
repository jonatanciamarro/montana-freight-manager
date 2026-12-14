from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

MISSING_ID = "00000000-0000-0000-0000-000000000000"


def order_with_payment(auth_client: TestClient, quotation: dict) -> tuple[dict, dict]:
    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    order = auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()
    oid = order["id"]
    for action in ("schedule", "start", "pickup"):
        auth_client.post(f"/api/service-orders/{oid}/{action}")
    auth_client.post(f"/api/service-orders/{oid}/deliver", json={"proof_of_delivery": "Canhoto"})
    auth_client.post(f"/api/service-orders/{oid}/awaiting-payment")
    payment = auth_client.post(
        f"/api/service-orders/{oid}/payments",
        json={
            "amount": order["price"],
            "method": "PIX",
            "received_at": datetime.now(UTC).isoformat(),
        },
    ).json()
    return order, payment


class TestReceipts:
    def test_receipt_pdf_generated(self, auth_client: TestClient, quotation: dict) -> None:
        _order, payment = order_with_payment(auth_client, quotation)
        response = auth_client.get(f"/api/payments/{payment['id']}/receipt.pdf")
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert len(response.content) > 500

    def test_unknown_payment_is_404(self, auth_client: TestClient) -> None:
        assert auth_client.get(f"/api/payments/{MISSING_ID}/receipt.pdf").status_code == 404

    def test_receipt_requires_auth(self, client: TestClient) -> None:
        assert client.get(f"/api/payments/{MISSING_ID}/receipt.pdf").status_code == 401
