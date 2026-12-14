from __future__ import annotations

from fastapi.testclient import TestClient

CUSTOMERS_CSV = (
    "nome,telefone,email,cidade,segmento\n"
    "Auto Pecas Silva,19 97777-6666,contato@silva.example,Rio Claro,Autopecas\n"
    "Oficina Central,19 96666-5555,,Limeira,Oficina\n"
)

LEADS_CSV = (
    "empresa,contato,telefone,cidade,segmento,receita_mensal,frequencia\n"
    "Moto Center,Maria,19 95555-4444,Rio Claro,Concessionaria,3000,SEMANAL\n"
)


def import_csv(client: TestClient, entity: str, text: str, **overrides: object) -> object:
    payload: dict = {"entity": entity, "csv_text": text}
    payload.update(overrides)
    return client.post("/api/import", json=payload)


class TestCustomerImport:
    def test_happy_path(self, auth_client: TestClient) -> None:
        response = import_csv(auth_client, "customers", CUSTOMERS_CSV)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["created"] == 2
        assert report["failed"] == 0
        assert report["skipped"] == 0
        customers = auth_client.get("/api/customers").json()
        assert len(customers) == 2
        assert all(customer["referral_code"] for customer in customers)

    def test_duplicates_skipped(self, auth_client: TestClient) -> None:
        import_csv(auth_client, "customers", CUSTOMERS_CSV)
        report = import_csv(auth_client, "customers", CUSTOMERS_CSV).json()
        assert report["created"] == 0
        assert report["skipped"] == 2
        assert len(auth_client.get("/api/customers").json()) == 2

    def test_invalid_rows_reported(self, auth_client: TestClient) -> None:
        csv_text = "nome,email\n,nao-e-email\nValido Cliente,ok@example.com\n"
        report = import_csv(auth_client, "customers", csv_text).json()
        assert report["failed"] == 1
        assert report["created"] == 1
        error = report["errors"][0]
        assert error["line"] == 2
        assert error["field"] in {"name", "email"}

    def test_english_headers(self, auth_client: TestClient) -> None:
        csv_text = "name,phone,city,segment\nEnglish Co,19 94444-3333,Rio Claro,Distribuidora\n"
        report = import_csv(auth_client, "customers", csv_text).json()
        assert report["created"] == 1

    def test_empty_csv_fails_validation(self, auth_client: TestClient) -> None:
        assert import_csv(auth_client, "customers", "").status_code == 422


class TestLeadImport:
    def test_leads_imported_with_score(self, auth_client: TestClient) -> None:
        report = import_csv(auth_client, "leads", LEADS_CSV).json()
        assert report["created"] == 1
        lead = auth_client.get("/api/leads").json()[0]
        assert lead["company_name"] == "Moto Center"
        assert lead["score"] > 0


class TestImportGuardrails:
    def test_requires_auth(self, client: TestClient) -> None:
        response = client.post("/api/import", json={"entity": "customers", "csv_text": "nome\nX"})
        assert response.status_code == 401

    def test_invalid_entity(self, auth_client: TestClient) -> None:
        assert import_csv(auth_client, "vehicles", "nome\nX").status_code == 422

    def test_template_download(self, auth_client: TestClient) -> None:
        response = auth_client.get("/api/import/template.csv?entity=customers")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "nome" in response.content.decode("utf-8-sig")
