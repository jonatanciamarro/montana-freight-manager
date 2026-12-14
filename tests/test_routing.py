from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient


def D(value: object) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def route_payload(vehicle: dict, **overrides: object) -> dict:
    data = {
        "origin": "Rio Claro - SP",
        "destination": "Piracicaba - SP",
        "vehicle_id": vehicle["id"],
        "round_trip": True,
    }
    data.update(overrides)
    return data


SAMPLE_QUALP = {
    "distancia": {"texto": "100 km", "valor": 100},
    "duracao": {"texto": "02:00:00", "valor": 7200},
    "pedagios": [
        {"nome": "P1", "tarifa": {"2": 10.0}},
        {"nome": "P2", "tarifa": {"2": 5.5}},
    ],
}


class TestRouteQuote:
    def test_without_qualp_key_is_unavailable(self, auth_client: TestClient, vehicle: dict) -> None:
        response = auth_client.post("/api/routes/quote", json=route_payload(vehicle))
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["source"] == "unavailable"
        assert body["distance_km"] is None
        assert "Qualp" in body["message"]

    def test_parses_qualp_payload(
        self, app, auth_client: TestClient, vehicle: dict, monkeypatch
    ) -> None:
        import app.routing as routing

        app.state.settings.qualp_api_key = "test-key"
        captured: dict = {}

        def fake_post(payload: dict, settings) -> dict:
            captured["payload"] = payload
            return SAMPLE_QUALP

        monkeypatch.setattr(routing, "_post_qualp", fake_post)
        response = auth_client.post("/api/routes/quote", json=route_payload(vehicle))
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["source"] == "qualp"
        assert D(body["distance_km"]) == D("50")
        assert D(body["return_distance_km"]) == D("50")
        assert D(body["tolls"]) == D("15.50")
        assert body["duration_min"] == 120
        assert captured["payload"]["locations"] == ["Rio Claro - SP", "Piracicaba - SP"]

    def test_provider_error_degrades_without_crash(
        self, app, auth_client: TestClient, vehicle: dict, monkeypatch
    ) -> None:
        import app.routing as routing

        app.state.settings.qualp_api_key = "test-key"

        def boom(payload: dict, settings) -> dict:
            raise routing.QualpError("timeout")

        monkeypatch.setattr(routing, "_post_qualp", boom)
        response = auth_client.post("/api/routes/quote", json=route_payload(vehicle))
        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "unavailable"
        assert "timeout" in body["message"]

    def test_validation(self, auth_client: TestClient, vehicle: dict) -> None:
        response = auth_client.post("/api/routes/quote", json=route_payload(vehicle, origin=""))
        assert response.status_code == 422
