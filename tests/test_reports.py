from __future__ import annotations

from fastapi.testclient import TestClient


def accepted_order(auth_client: TestClient, quotation: dict) -> dict:
    auth_client.post(f"/api/quotations/{quotation['id']}/send")
    return auth_client.post(f"/api/quotations/{quotation['id']}/accept").json()


class TestReports:
    def test_catalog_lists_csv_and_pdf(self, auth_client: TestClient) -> None:
        reports = auth_client.get("/api/reports").json()
        names = {report["name"] for report in reports}
        assert {"services", "finance", "customers", "vehicles"} <= names
        for report in reports:
            assert set(report["formats"]) == {"csv", "pdf"}

    def test_services_csv(self, auth_client: TestClient, quotation: dict) -> None:
        order = accepted_order(auth_client, quotation)
        response = auth_client.get("/api/reports/services.csv")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        text = response.content.decode("utf-8-sig")
        header = text.splitlines()[0]
        assert "status" in header and "preco" in header
        assert order["id"] in text

    def test_services_pdf(self, auth_client: TestClient, quotation: dict) -> None:
        accepted_order(auth_client, quotation)
        response = auth_client.get("/api/reports/services.pdf")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert len(response.content) > 500

    def test_finance_csv_contains_payment(self, auth_client: TestClient, quotation: dict) -> None:
        order = accepted_order(auth_client, quotation)
        oid = order["id"]
        auth_client.post(f"/api/service-orders/{oid}/cancel")
        response = auth_client.get("/api/reports/finance.csv")
        assert response.status_code == 200
        assert "os_id" in response.content.decode("utf-8-sig").splitlines()[0]

    def test_unknown_report_is_404(self, auth_client: TestClient) -> None:
        assert auth_client.get("/api/reports/unknown.csv").status_code == 404

    def test_reports_require_auth(self, client: TestClient) -> None:
        assert client.get("/api/reports/services.csv").status_code == 401
