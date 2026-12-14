from __future__ import annotations

from fastapi.testclient import TestClient


class TestHealth:
    def test_health_is_public_and_reports_database(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
        assert body["version"]
        assert body["timestamp"]

    def test_security_headers(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "SAMEORIGIN"
        assert response.headers["referrer-policy"] == "no-referrer"

    def test_request_id_is_echoed(self, client: TestClient) -> None:
        generated = client.get("/health")
        assert generated.headers.get("x-request-id")
        given = client.get("/health", headers={"X-Request-ID": "abc-123"})
        assert given.headers["x-request-id"] == "abc-123"


class TestLoginRateLimit:
    def test_blocks_after_five_failures(self, client: TestClient) -> None:
        for _ in range(5):
            response = client.post(
                "/api/auth/login", json={"username": "operator", "password": "wrong"}
            )
            assert response.status_code == 401
        blocked = client.post("/api/auth/login", json={"username": "operator", "password": "wrong"})
        assert blocked.status_code == 429
        # mesmo com senha correta, a janela permanece bloqueada
        still_blocked = client.post(
            "/api/auth/login", json={"username": "operator", "password": "test-pass"}
        )
        assert still_blocked.status_code == 429

    def test_success_resets_counter(self, client: TestClient) -> None:
        for _ in range(3):
            client.post("/api/auth/login", json={"username": "operator", "password": "wrong"})
        ok = client.post("/api/auth/login", json={"username": "operator", "password": "test-pass"})
        assert ok.status_code == 200
        for _ in range(4):
            response = client.post(
                "/api/auth/login", json={"username": "operator", "password": "wrong"}
            )
            assert response.status_code == 401
